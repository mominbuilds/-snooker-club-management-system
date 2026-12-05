from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.accounts.roles import operations_required

from .forms import CustomerForm
from .models import Customer


@operations_required
def customer_list(request):
    q = request.GET.get('q', '').strip()
    customers = Customer.objects.all()
    if q:
        customers = customers.filter(
            Q(name__icontains=q) | Q(phone__icontains=q)
        )
    return render(request, 'customers/list.html', {
        'customers': customers,
        'q': q,
    })


def _customer_form_view(request, customer):
    is_edit = customer is not None
    if request.method == 'POST':
        form = CustomerForm(request.POST, instance=customer)
        if form.is_valid():
            saved = form.save()
            if is_edit:
                messages.success(request, f'{saved.name}: changes saved.')
            else:
                messages.success(request, f'{saved.name}: customer added.')
            return redirect('customers:list')
    else:
        form = CustomerForm(instance=customer)
    return render(request, 'customers/form.html', {
        'form': form,
        'is_edit': is_edit,
        'duplicates': [],
    })


@operations_required
def customer_add(request):
    return _customer_form_view(request, None)


@operations_required
def customer_edit(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    return _customer_form_view(request, customer)
