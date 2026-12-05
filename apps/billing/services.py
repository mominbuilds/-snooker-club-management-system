from django.db import transaction

from apps.play.models import Frame, FramePlayer
from apps.play.services import PlayError

from django.utils import timezone

from .models import Bill, BillLine, Discount, Payment


def make_key(customer=None, name=""):
    if customer is not None:
        return ("c", customer.pk)
    return ("n", (name or "").strip().lower())


def _unbilled(table_day):
    return (
        FramePlayer.objects.filter(
            frame__table_day=table_day,
            frame__status=Frame.Status.COMPLETED,
            amount_charged__gt=0,
            bill_line__isnull=True,
        )
        .select_related("customer", "frame")
        .order_by("frame__started_at", "id")
    )


def _describe(fp):
    f = fp.frame
    if f.mode == Frame.Mode.DOUBLE:
        return f"Double frame (share of Rs. {f.price_charged})"
    if f.mode == Frame.Mode.CENTURY:
        return "Century"
    if f.mode == Frame.Mode.HOURLY:
        return "Per hour"
    return "Single frame"


def people_with_unbilled(table_day):
    found = {}
    for fp in _unbilled(table_day):
        key = make_key(fp.customer, fp.name)
        row = found.setdefault(
            key, {"key": key, "name": fp.name, "total": 0, "count": 0}
        )
        row["total"] += fp.amount_charged
        row["count"] += 1
    return sorted(found.values(), key=lambda r: r["name"].lower())


@transaction.atomic
def create_bill(table_day, key, user=None):
    running = FramePlayer.objects.filter(
        frame__table_day=table_day, frame__status=Frame.Status.RUNNING
    ).select_related("customer")
    for fp in running:
        if make_key(fp.customer, fp.name) == key:
            raise PlayError(
                f"{fp.name} is still playing. End the frame first."
            )

    entries = [
        fp for fp in _unbilled(table_day)
        if make_key(fp.customer, fp.name) == key
    ]
    if not entries:
        raise PlayError("Nothing to bill for this player.")

    first = entries[0]
    bill = Bill.objects.create(
        table_day=table_day,
        customer=first.customer,
        name=first.name,
        created_by=user,
    )
    total = 0
    for fp in entries:
        BillLine.objects.create(
            bill=bill,
            frame_player=fp,
            description=_describe(fp),
            minutes=fp.frame.minutes or 0,
            amount=fp.amount_charged,
        )
        total += fp.amount_charged
    bill.subtotal = total
    bill.save()
    return bill


VALID_METHODS = {m for m, _ in Payment.Method.choices}


@transaction.atomic
def add_payment(bill, method, amount_raw, sender_number="", user=None, now=None):
    now = now or timezone.now()
    bill = Bill.objects.select_for_update().get(pk=bill.pk)
    if bill.status == Bill.Status.PAID:
        raise PlayError("This bill is already paid.")
    if method not in VALID_METHODS:
        raise PlayError("Choose Cash or an online method.")
    raw = (amount_raw or "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        raise PlayError("Enter the amount received in whole rupees.")
    amount = int(raw)
    if amount > bill.balance:
        raise PlayError(
            f"The amount is more than the balance (Rs. {bill.balance})."
        )
    number = (sender_number or "").strip()
    is_cash = method == Payment.Method.CASH
    if not is_cash and not number:
        raise PlayError("Type the number the money came from.")
    payment = Payment.objects.create(
        bill=bill,
        method=method,
        amount=amount,
        sender_number="" if is_cash else number[:30],
        received_at=now,
        received_by=user,
    )
    if bill.paid_total >= bill.final_amount:
        bill.status = Bill.Status.PAID
        bill.paid_at = now
        bill.save()
    return payment


@transaction.atomic
def add_discount(bill, amount_raw, reason="", user=None, now=None):
    now = now or timezone.now()
    bill = Bill.objects.select_for_update().get(pk=bill.pk)
    if bill.status == Bill.Status.PAID:
        raise PlayError("This bill is already paid.")
    raw = (amount_raw or "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        raise PlayError("Enter the discount in whole rupees.")
    amount = int(raw)
    if amount > bill.balance:
        raise PlayError(
            f"The discount is more than the balance (Rs. {bill.balance})."
        )
    discount = Discount.objects.create(
        bill=bill,
        amount=amount,
        reason=(reason or "").strip()[:200],
        given_at=now,
        given_by=user,
    )
    bill.discount_amount = bill.discount_amount + amount
    if bill.paid_total >= bill.final_amount:
        bill.status = Bill.Status.PAID
        bill.paid_at = now
    bill.save()
    return discount

@transaction.atomic
def automatically_bill_frame(frame, user=None):
    """
    Automatically add all unbilled player charges from a completed frame
    to each player's unpaid bill for this specific table visit.
    """
    if frame.status != Frame.Status.COMPLETED:
        raise PlayError("Only completed games can be billed.")

    players = (
        FramePlayer.objects.filter(
            frame=frame,
            amount_charged__gt=0,
        )
        .select_related("customer", "frame")
        .order_by("id")
    )

    created_bills = []

    for fp in players:
        # Never charge the same player entry twice.
        if BillLine.objects.filter(frame_player=fp).exists():
            continue

        bills = Bill.objects.filter(
            table_day=frame.table_day,
            status=Bill.Status.UNPAID,
        )

        if fp.customer_id:
            bills = bills.filter(customer_id=fp.customer_id)
        else:
            bills = bills.filter(
                customer__isnull=True,
                name__iexact=fp.name.strip(),
            )

        bill = bills.select_for_update().order_by(
            "-created_at", "-id"
        ).first()

        # Create a separate bill if no unpaid bill exists.
        # Previously paid bills are never modified.
        if bill is None:
            bill = Bill.objects.create(
                table_day=frame.table_day,
                customer=fp.customer,
                name=fp.name,
                created_by=user,
            )

        BillLine.objects.create(
            bill=bill,
            frame_player=fp,
            description=_describe(fp),
            minutes=frame.minutes or 0,
            amount=fp.amount_charged,
        )

        bill.subtotal += fp.amount_charged
        bill.save(update_fields=["subtotal"])

        created_bills.append(bill)

    return created_bills
