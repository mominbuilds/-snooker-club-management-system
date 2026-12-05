from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.roles import admin_required

from .models import PlayTable, Price

MAX_PRICE = 1000000


def price_types_for(table):
    """Which price types apply to this table or room."""
    types = [
        Price.PriceType.SINGLE_FRAME,
        Price.PriceType.DOUBLE_FRAME,
        Price.PriceType.CENTURY_PER_MINUTE,
    ]
    if table.kind == PlayTable.Kind.PRIVATE_ROOM:
        types.append(Price.PriceType.PER_HOUR)
    return types


@admin_required
def prices(request):
    if request.method == 'POST':
        table = get_object_or_404(PlayTable, pk=request.POST.get('table_id'))
        note = request.POST.get('note', '').strip()[:200]
        changes = []
        errors = []
        for ptype in price_types_for(table):
            raw = request.POST.get(ptype.value, '').strip()
            if raw == '':
                continue
            label = ptype.label
            if not raw.isdigit():
                errors.append(f'{label}: enter whole rupees only (digits).')
                continue
            amount = int(raw)
            if amount > MAX_PRICE:
                errors.append(f'{label}: too large (maximum Rs. {MAX_PRICE}).')
                continue
            if amount == table.current_price(ptype.value):
                continue
            changes.append((ptype.value, amount))

        if errors:
            for e in errors:
                messages.error(request, f'{table.name} - {e}')
        elif not changes:
            messages.info(request, f'{table.name}: no changes to save.')
        else:
            with transaction.atomic():
                for ptype, amount in changes:
                    Price.objects.create(
                        table=table,
                        price_type=ptype,
                        amount=amount,
                        changed_by=request.user,
                        note=note,
                    )
            messages.success(
                request, f'{table.name}: {len(changes)} price(s) saved.'
            )
        return redirect('tables:prices')

    table_rows = []
    for table in PlayTable.objects.all():
        fields = []
        for ptype in price_types_for(table):
            fields.append({
                'name': ptype.value,
                'label': ptype.label,
                'current': table.current_price(ptype.value),
            })
        table_rows.append({'table': table, 'fields': fields})

    history = Price.objects.select_related('table', 'changed_by')[:100]
    return render(request, 'tables/prices.html', {
        'table_rows': table_rows,
        'history': history,
    })
