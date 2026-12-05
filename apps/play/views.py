from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.roles import operations_required
from apps.customers.models import Customer
from apps.tables.models import PlayTable

from .models import Frame
from .services import (
    PlayError, close_table, end_frame, get_open_day, get_running_frame,
    quit_frame, start_frame,
)
from .special import (
    end_century, end_hourly, start_century, start_hourly,
)

SLOTS = [
    ('a1', 'Player 1 (Team A)', False),
    ('a2', 'Team A - second player', True),
    ('b1', 'Player 2 (Team B)', False),
    ('b2', 'Team B - second player', True),
]


def _names(frame, side):
    return [p.name for p in frame.players.all() if p.side == side]


def _empty_slots():
    return [
        {'key': k, 'label': label, 'double_only': d,
         'customer_id': '', 'name': ''}
        for k, label, d in SLOTS
    ]


def _slots_from_post(post):
    return [
        {'key': k, 'label': label, 'double_only': d,
         'customer_id': post.get(k + '_customer', ''),
         'name': post.get(k + '_name', '')}
        for k, label, d in SLOTS
    ]


def _slots_from_frame(frame):
    slots = _empty_slots()
    by_key = {s['key']: s for s in slots}
    for side, keys in (('A', ['a1', 'a2']), ('B', ['b1', 'b2'])):
        players = [p for p in frame.players.all() if p.side == side]
        for key, p in zip(keys, players):
            if p.customer_id:
                by_key[key]['customer_id'] = str(p.customer_id)
            else:
                by_key[key]['name'] = p.name
    return slots


@operations_required
def board(request):
    rows = []
    for table in PlayTable.objects.all():
        running = get_running_frame(table)
        day = get_open_day(table)
        row = {'table': table, 'running': running, 'day': day}
        if running:
            row['side_a'] = _names(running, 'A')
            row['side_b'] = _names(running, 'B')
            row['all_players'] = list(running.players.all())
        rows.append(row)
    return render(request, 'play/board.html', {'rows': rows})


@operations_required
def start(request, pk):
    table = get_object_or_404(PlayTable, pk=pk)
    if get_running_frame(table):
        messages.error(request, f'{table.name}: a frame is already running.')
        return redirect('play:board')

    mode = ''
    if request.method == 'POST':
        mode = request.POST.get('mode', '')
        slots = _slots_from_post(request.POST)
        keys = ['a1', 'a2', 'b1', 'b2'] if mode == 'double' else ['a1', 'b1']
        entries = {}
        error = None
        for key in keys:
            cid = request.POST.get(key + '_customer', '').strip()
            customer = None
            if cid:
                customer = Customer.objects.filter(pk=cid).first() \
                    if cid.isdigit() else None
                if customer is None:
                    error = 'That customer was not found.'
            entries[key] = {
                'customer': customer,
                'name': request.POST.get(key + '_name', ''),
            }
        if error is None:
            players = {
                'A': [entries[k] for k in keys if k.startswith('a')],
                'B': [entries[k] for k in keys if k.startswith('b')],
            }
            try:
                start_frame(table, mode, players, user=request.user)
            except PlayError as e:
                error = str(e)
        if error is None:
            messages.success(request, f'{table.name}: frame started.')
            return redirect('play:board')
        messages.error(request, error)
    else:
        slots = _empty_slots()
        if request.GET.get('same') == '1':
            day = get_open_day(table)
            last = day.frames.first() if day else None
            if last:
                slots = _slots_from_frame(last)

    return render(request, 'play/start.html', {
        'table': table,
        'slots': slots,
        'mode': mode,
        'customers': Customer.objects.all(),
    })


@operations_required
@require_POST
def end(request, pk):
    frame = get_object_or_404(Frame, pk=pk)
    try:
        end_frame(frame, request.POST.get('losing_side', ''), user=request.user)
    except PlayError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, 'Frame saved.')
    return redirect('play:board')


@operations_required
@require_POST
def quit_view(request, pk):
    frame = get_object_or_404(Frame, pk=pk)
    try:
        quit_frame(frame, request.POST.get('reason', ''), user=request.user)
    except PlayError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, 'Frame marked as quit. No charge.')
    return redirect('play:board')


@operations_required
@require_POST
def close(request, pk):
    table = get_object_or_404(PlayTable, pk=pk)
    try:
        close_table(table, user=request.user)
    except PlayError as e:
        messages.error(request, f'{table.name}: {e}')
    else:
        messages.success(request, f'{table.name}: closed.')
    return redirect('play:board')


def _entries_from_post(post, count):
    entries = []
    for i in range(1, count + 1):
        cid = post.get('p%d_customer' % i, '').strip()
        name = post.get('p%d_name' % i, '')
        customer = None
        if cid:
            customer = Customer.objects.filter(pk=cid).first() \
                if cid.isdigit() else None
            if customer is None:
                raise PlayError('That customer was not found.')
        if customer is None and not name.strip():
            continue
        entries.append({'customer': customer, 'name': name})
    return entries


def _count_from_post(post, default):
    raw = post.get('count', '')
    if raw.isdigit():
        return max(default, min(int(raw), 12))
    return default


@operations_required
def century_start(request, pk):
    table = get_object_or_404(PlayTable, pk=pk)
    if get_running_frame(table):
        messages.error(request, f'{table.name}: something is already running.')
        return redirect('play:board')
    count = 2
    posted = request.POST if request.method == 'POST' else {}
    if request.method == 'POST':
        count = _count_from_post(request.POST, 2)
        if 'add_slot' in request.POST:
            count = min(count + 1, 12)
        else:
            try:
                entries = _entries_from_post(request.POST, count)
                start_century(table, entries, user=request.user)
            except PlayError as e:
                messages.error(request, str(e))
            else:
                messages.success(request, f'{table.name}: Century started.')
                return redirect('play:board')
    slots = [
        {
            'n': i,
            'customer_id': posted.get('p%d_customer' % i, ''),
            'name': posted.get('p%d_name' % i, ''),
        }
        for i in range(1, count + 1)
    ]
    return render(request, 'play/century_start.html', {
        'table': table,
        'count': count,
        'slots': slots,
        'customers': Customer.objects.all(),
    })


@operations_required
def hourly_start(request, pk):
    table = get_object_or_404(PlayTable, pk=pk)
    if get_running_frame(table):
        messages.error(request, f'{table.name}: something is already running.')
        return redirect('play:board')
    if request.method == 'POST':
        try:
            entries = _entries_from_post(request.POST, 1)
            if not entries:
                raise PlayError('Every player needs a name.')
            start_hourly(table, entries[0], user=request.user)
        except PlayError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, f'{table.name}: per-hour session started.')
            return redirect('play:board')
    return render(request, 'play/hourly_start.html', {
        'table': table,
        'customers': Customer.objects.all(),
        'posted': request.POST if request.method == 'POST' else {},
    })


@operations_required
@require_POST
def century_end(request, pk):
    frame = get_object_or_404(Frame, pk=pk)
    try:
        end_century(frame, request.POST.get('player_id', ''), user=request.user)
    except PlayError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, 'Century saved.')
    return redirect('play:board')


@operations_required
@require_POST
def hourly_end(request, pk):
    frame = get_object_or_404(Frame, pk=pk)
    try:
        end_hourly(frame, user=request.user)
    except PlayError as e:
        messages.error(request, str(e))
    else:
        messages.success(request, 'Per-hour session saved.')
    return redirect('play:board')


@operations_required
def quit_history(request):
    quit_games = Frame.objects.filter(
        status=Frame.Status.QUIT
    ).select_related(
        'table_day__table', 'created_by', 'quit_by'
    ).prefetch_related(
        'players'
    ).order_by('-ended_at', '-id')

    return render(request, 'play/quit_history.html', {
        'quit_games': quit_games,
        'total_quit_games': quit_games.count(),
        'total_quit_minutes': sum(game.minutes or 0 for game in quit_games),
    })
