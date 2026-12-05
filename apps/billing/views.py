from datetime import date

from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.roles import operations_required
from apps.play.models import Frame, TableDay
from apps.play.services import PlayError
from apps.tables.models import PlayTable

from .models import Bill, Discount, Payment
from .services import (
    add_discount, add_payment, create_bill, people_with_unbilled,
)


@operations_required
def table_bills(request, pk):
    table = get_object_or_404(PlayTable, pk=pk)
    visits = table.days.prefetch_related("bills").all()

    return render(request, "billing/table_visits.html", {
        "table": table,
        "visits": visits,
    })


@operations_required
def visit_bills(request, day_pk):
    day = get_object_or_404(
        TableDay.objects.select_related("table"),
        pk=day_pk,
    )
    people = people_with_unbilled(day)
    bills = list(day.bills.all())

    return render(request, "billing/table_bills.html", {
        "table": day.table,
        "day": day,
        "people": people,
        "bills": bills,
    })


@operations_required
@require_POST
def make_visit_bill(request, day_pk):
    day = get_object_or_404(
        TableDay.objects.select_related("table"),
        pk=day_pk,
    )

    kind = request.POST.get("key_type", "")
    value = request.POST.get("key_value", "").strip()

    if kind == "c" and value.isdigit():
        key = ("c", int(value))
    elif kind == "n" and value:
        key = ("n", value.lower())
    else:
        messages.error(request, "Choose a player to bill.")
        return redirect("billing:visit", day_pk=day.pk)

    try:
        bill = create_bill(day, key, user=request.user)
    except PlayError as e:
        messages.error(request, str(e))
        return redirect("billing:visit", day_pk=day.pk)

    messages.success(request, f"Bill made for {bill.name}.")
    return redirect("billing:bill", pk=bill.pk)


@operations_required
def bill_detail(request, pk):
    bill = get_object_or_404(
        Bill.objects.select_related('table_day__table'), pk=pk
    )
    lines = list(bill.lines.all())
    return render(request, 'billing/bill_detail.html', {
        'bill': bill,
        'table': bill.table_day.table,
        'lines': lines,
        'total_minutes': sum(l.minutes for l in lines),
        'payments': list(bill.payments.all()),
        'online_methods': [
            (v, label) for v, label in Payment.Method.choices if v != 'cash'
        ],
    })


@operations_required
@require_POST
def pay(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    try:
        payment = add_payment(
            bill,
            request.POST.get('method', ''),
            request.POST.get('amount', ''),
            request.POST.get('sender_number', ''),
            user=request.user,
        )
    except PlayError as e:
        messages.error(request, str(e))
    else:
        bill.refresh_from_db()
        text = f'Rs. {payment.amount} received.'
        if bill.status == Bill.Status.PAID:
            text += ' Bill fully paid.'
        messages.success(request, text)
    return redirect('billing:bill', pk=bill.pk)


@operations_required
def pending_bills(request):
    tables = list(PlayTable.objects.all())

    bills = (
        Bill.objects.filter(status=Bill.Status.UNPAID)
        .select_related("table_day", "table_day__table")
        .prefetch_related("payments")
        .order_by("-created_at", "-id")
    )

    grouped = {table.pk: [] for table in tables}

    for bill in bills:
        paid_total = sum(payment.amount for payment in bill.payments.all())
        balance = max(0, bill.final_amount - paid_total)

        if balance > 0:
            grouped[bill.table_day.table_id].append({
                "bill": bill,
                "paid_total": paid_total,
                "balance": balance,
            })

    rows = []

    for table in tables:
        table_bills = grouped[table.pk]

        rows.append({
            "table": table,
            "bills": table_bills,
            "bill_count": len(table_bills),
            "total_balance": sum(item["balance"] for item in table_bills),
        })

    return render(request, "billing/pending_bills.html", {
        "rows": rows,
        "total_pending": sum(row["bill_count"] for row in rows),
        "total_balance": sum(row["total_balance"] for row in rows),
    })

@operations_required
def sales_history(request):
    raw_from = request.GET.get('from_date', '').strip()
    raw_to = request.GET.get('to_date', '').strip()

    bills = (
        Bill.objects.filter(status=Bill.Status.PAID)
        .select_related('table_day__table')
        .prefetch_related('lines__frame_player__frame', 'payments')
        .order_by('-paid_at', '-id')
    )

    start_date = None
    end_date = None

    if raw_from:
        try:
            start_date = date.fromisoformat(raw_from)
            bills = bills.filter(paid_at__date__gte=start_date)
        except ValueError:
            messages.error(request, 'From Date is invalid.')

    if raw_to:
        try:
            end_date = date.fromisoformat(raw_to)
            bills = bills.filter(paid_at__date__lte=end_date)
        except ValueError:
            messages.error(request, 'To Date is invalid.')

    if start_date and end_date and start_date > end_date:
        messages.error(request, 'From Date cannot be later than To Date.')
        bills = Bill.objects.none()

    rows = []
    for b in bills[:200]:
        lines = list(b.lines.all())
        methods = sorted({p.get_method_display() for p in b.payments.all()})
        frame_count = sum(
            1 for line in lines
            if line.frame_player.frame.mode != Frame.Mode.CENTURY
        )
        century_count = sum(
            1 for line in lines
            if line.frame_player.frame.mode == Frame.Mode.CENTURY
        )

        rows.append({
            'bill': b,
            'frames': frame_count,
            'century': century_count,
            'minutes': sum(l.minutes for l in lines),
            'methods': ', '.join(methods),
        })

    return render(request, 'billing/sales_history.html', {
        'rows': rows,
        'total': sum(r['bill'].final_amount for r in rows),
        'total_discount': sum(r['bill'].discount_amount for r in rows),
        'from_date': raw_from,
        'to_date': raw_to,
    })

@operations_required
@require_POST
def discount(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    try:
        d = add_discount(
            bill,
            request.POST.get('amount', ''),
            request.POST.get('reason', ''),
            user=request.user,
        )
    except PlayError as e:
        messages.error(request, str(e))
    else:
        bill.refresh_from_db()
        text = f'Discount of Rs. {d.amount} saved.'
        if bill.status == Bill.Status.PAID:
            text += ' Nothing left to pay, bill is paid.'
        messages.success(request, text)
    return redirect('billing:bill', pk=bill.pk)


@operations_required
def discount_history(request):
    from_raw = request.GET.get('from_date', '').strip()
    to_raw = request.GET.get('to_date', '').strip()

    items = Discount.objects.select_related(
        'bill__table_day__table', 'given_by'
    )

    valid_from = None
    valid_to = None

    if from_raw:
        try:
            valid_from = date.fromisoformat(from_raw)
        except ValueError:
            messages.error(request, 'Start date must be in YYYY-MM-DD format.')

    if to_raw:
        try:
            valid_to = date.fromisoformat(to_raw)
        except ValueError:
            messages.error(request, 'End date must be in YYYY-MM-DD format.')

    if valid_from and valid_to and valid_from > valid_to:
        messages.error(request, 'Start date cannot be later than end date.')
        valid_from = None
        valid_to = None

    if valid_from:
        items = items.filter(given_at__date__gte=valid_from)

    if valid_to:
        items = items.filter(given_at__date__lte=valid_to)

    total = items.aggregate(total=Sum('amount'))['total'] or 0

    displayed_items = list(items.order_by('-given_at', '-id')[:200])

    return render(request, 'billing/discount_history.html', {
        'items': displayed_items,
        'total': total,
        'from_date': from_raw,
        'to_date': to_raw,
    })

