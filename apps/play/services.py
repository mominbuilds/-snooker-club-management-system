from django.db import transaction
from django.utils import timezone

from apps.tables.models import Price

from .models import Frame, FramePlayer, TableDay


class PlayError(Exception):
    """A rule was broken. The message is safe to show to staff."""


def get_open_day(table):
    return TableDay.objects.filter(table=table, closed_at__isnull=True).first()


def get_running_frame(table):
    return Frame.objects.filter(
        table_day__table=table, status=Frame.Status.RUNNING
    ).first()


def _expected_players_per_side(mode):
    return 1 if mode == Frame.Mode.SINGLE else 2


@transaction.atomic
def start_frame(table, mode, players, user=None, now=None):
    """players = {'A': [entry, ...], 'B': [entry, ...]}
    entry = {'customer': Customer or None, 'name': 'typed name or ""'}"""
    now = now or timezone.now()
    if mode not in (Frame.Mode.SINGLE, Frame.Mode.DOUBLE):
        raise PlayError('Choose Single or Double.')
    if get_running_frame(table):
        raise PlayError('A frame is already running on this table.')

    need = _expected_players_per_side(mode)
    rows = []
    for side in ('A', 'B'):
        entries = players.get(side, [])
        if len(entries) != need:
            raise PlayError(
                f'{mode.title()} needs {need} player(s) on each side.'
            )
        for entry in entries:
            customer = entry.get('customer')
            name = (entry.get('name') or '').strip()
            if customer is not None:
                name = customer.name
            if not name:
                raise PlayError('Every player needs a name.')
            rows.append((side, customer, name))

    day = get_open_day(table)
    if day is None:
        day = TableDay.objects.create(
            table=table, opened_at=now, opened_by=user
        )
    frame = Frame.objects.create(
        table_day=day, mode=mode, started_at=now, created_by=user
    )
    for side, customer, name in rows:
        FramePlayer.objects.create(
            frame=frame, side=side, customer=customer, name=name
        )
    return frame


def _whole_minutes(start, end):
    seconds = (end - start).total_seconds()
    return max(0, int(seconds // 60))


@transaction.atomic
def end_frame(frame, losing_side, user=None, now=None):
    now = now or timezone.now()
    if frame.status != Frame.Status.RUNNING:
        raise PlayError('This frame has already ended.')
    if losing_side not in ('A', 'B'):
        raise PlayError('Select who lost.')

    table = frame.table_day.table
    if frame.mode == Frame.Mode.SINGLE:
        price = table.current_price(Price.PriceType.SINGLE_FRAME)
    else:
        price = table.current_price(Price.PriceType.DOUBLE_FRAME)
    if price is None:
        raise PlayError(
            f'No {frame.get_mode_display()} price is set for {table.name}. '
            'Ask the Admin to set it first.'
        )
    losers = list(frame.players.filter(side=losing_side))
    if price % len(losers) != 0:
        raise PlayError(
            'The price cannot be split equally. Ask the Admin to fix it.'
        )
    share = price // len(losers)

    frame.ended_at = now
    frame.minutes = _whole_minutes(frame.started_at, now)
    frame.price_charged = price
    frame.losing_side = losing_side
    frame.status = Frame.Status.COMPLETED
    frame.save()
    for p in losers:
        p.amount_charged = share
        p.save()


    return frame


@transaction.atomic
def quit_frame(frame, reason, user=None, now=None):
    now = now or timezone.now()
    if frame.status != Frame.Status.RUNNING:
        raise PlayError('This frame has already ended.')
    reason = (reason or '').strip()
    if not reason:
        raise PlayError('Type the reason for quitting this frame.')
    frame.ended_at = now
    frame.minutes = _whole_minutes(frame.started_at, now)
    frame.quit_reason = reason[:200]
    frame.quit_by = user
    frame.status = Frame.Status.QUIT
    frame.save()
    return frame


@transaction.atomic
def close_table(table, user=None, now=None):
    now = now or timezone.now()
    day = get_open_day(table)
    if day is None:
        raise PlayError('This table is not open.')
    if get_running_frame(table):
        raise PlayError('A frame is still running. End it first.')
    day.closed_at = now
    day.closed_by = user
    day.save()
    return day


def table_day_times(day):
    """Open, working and free minutes for one table day."""
    end = day.closed_at or timezone.now()
    open_minutes = _whole_minutes(day.opened_at, end)
    working = 0
    for f in day.frames.exclude(status=Frame.Status.RUNNING):
        working += f.minutes or 0
    return {
        'open_minutes': open_minutes,
        'working_minutes': working,
        'free_minutes': max(0, open_minutes - working),
    }

