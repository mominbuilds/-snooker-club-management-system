import math

from django.db import transaction
from django.utils import timezone

from apps.tables.models import PlayTable, Price

from .models import Frame, FramePlayer, TableDay
from .services import (
    PlayError, _whole_minutes, get_open_day, get_running_frame,
)


def _clean_entry(entry):
    customer = entry.get('customer')
    name = (entry.get('name') or '').strip()
    if customer is not None:
        name = customer.name
    if not name:
        raise PlayError('Every player needs a name.')
    return customer, name


def _open_day(table, user, now):
    day = get_open_day(table)
    if day is None:
        day = TableDay.objects.create(
            table=table, opened_at=now, opened_by=user
        )
    return day


@transaction.atomic
def start_century(table, entries, user=None, now=None):
    now = now or timezone.now()
    if get_running_frame(table):
        raise PlayError('Something is already running on this table.')
    if len(entries) < 2:
        raise PlayError('Century needs at least 2 players.')
    people = [_clean_entry(e) for e in entries]
    if table.current_price(Price.PriceType.CENTURY_PER_MINUTE) is None:
        raise PlayError(
            f'No Century price is set for {table.name}. '
            'Ask the Admin to set it first.'
        )
    day = _open_day(table, user, now)
    frame = Frame.objects.create(
        table_day=day, mode=Frame.Mode.CENTURY, started_at=now,
        created_by=user,
    )
    for customer, name in people:
        FramePlayer.objects.create(
            frame=frame, side='A', customer=customer, name=name
        )
    return frame


@transaction.atomic
def end_century(frame, player_id, user=None, now=None):
    now = now or timezone.now()
    if frame.mode != Frame.Mode.CENTURY:
        raise PlayError('This is not a Century.')
    if frame.status != Frame.Status.RUNNING:
        raise PlayError('This Century has already ended.')
    try:
        loser = frame.players.filter(pk=int(player_id)).first()
    except (TypeError, ValueError):
        loser = None
    if loser is None:
        raise PlayError('Select who lost.')
    table = frame.table_day.table
    rate = table.current_price(Price.PriceType.CENTURY_PER_MINUTE)
    if rate is None:
        raise PlayError(
            f'No Century price is set for {table.name}. '
            'Ask the Admin to set it first.'
        )
    minutes = _whole_minutes(frame.started_at, now)
    total = minutes * rate
    frame.ended_at = now
    frame.minutes = minutes
    frame.rate_charged = rate
    frame.price_charged = total
    frame.status = Frame.Status.COMPLETED
    frame.save()
    loser.amount_charged = total
    loser.is_payer = True
    loser.save()


    return frame


def _hourly_rate(table):
    if table.kind != PlayTable.Kind.PRIVATE_ROOM:
        raise PlayError('Per hour is only for the Private Room.')
    rate = table.current_price(Price.PriceType.PER_HOUR)
    if rate is None:
        raise PlayError(
            f'No per-hour rate is set for {table.name}. '
            'Ask the Admin to set it first.'
        )
    if rate % 2 != 0:
        raise PlayError(
            'The per-hour rate must be an even number. '
            'Ask the Admin to fix it.'
        )
    return rate


@transaction.atomic
def start_hourly(table, entry, user=None, now=None):
    now = now or timezone.now()
    if get_running_frame(table):
        raise PlayError('Something is already running on this table.')
    customer, name = _clean_entry(entry)
    _hourly_rate(table)
    day = _open_day(table, user, now)
    frame = Frame.objects.create(
        table_day=day, mode=Frame.Mode.HOURLY, started_at=now,
        created_by=user,
    )
    FramePlayer.objects.create(
        frame=frame, side='A', customer=customer, name=name
    )
    return frame


@transaction.atomic
def end_hourly(frame, user=None, now=None):
    now = now or timezone.now()
    if frame.mode != Frame.Mode.HOURLY:
        raise PlayError('This is not a per-hour session.')
    if frame.status != Frame.Status.RUNNING:
        raise PlayError('This session has already ended.')
    rate = _hourly_rate(frame.table_day.table)
    seconds = (now - frame.started_at).total_seconds()
    half_hours = max(1, math.ceil(seconds / 1800))
    amount = half_hours * rate // 2
    frame.ended_at = now
    frame.minutes = _whole_minutes(frame.started_at, now)
    frame.rate_charged = rate
    frame.price_charged = amount
    frame.status = Frame.Status.COMPLETED
    frame.save()
    payer = frame.players.get()
    payer.amount_charged = amount
    payer.is_payer = True
    payer.save()


    return frame
