from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum, F, Value, IntegerField, ExpressionWrapper, Q
from django.db.models.functions import Coalesce
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.billing.models import Bill, Payment, Discount
from apps.play.models import TableDay, Frame
from apps.tables.models import PlayTable

from .roles import (
    ADMIN_GROUP,
    STAFF_GROUP,
    admin_required,
    is_admin,
    is_staff_member,
    operations_required,
)


class RoleLoginView(LoginView):
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True


@login_required
def home(request):
    """Send each person to the right page for their role."""
    if is_admin(request.user):
        return redirect('accounts:admin_dashboard')
    if is_staff_member(request.user):
        return redirect('accounts:staff_home')
    raise PermissionDenied


@admin_required
def admin_dashboard(request):
    today = timezone.localdate()

    today_bills = Bill.objects.filter(
        created_at__date=today,
    )

    sales_total = (
        (today_bills.aggregate(total=Sum('subtotal'))['total'] or 0)
        - (today_bills.aggregate(total=Sum('discount_amount'))['total'] or 0)
    )

    received_total = (
        Payment.objects.filter(
            received_at__date=today
        ).aggregate(total=Sum('amount'))['total'] or 0
    )

    unpaid_bills = Bill.objects.filter(status=Bill.Status.UNPAID).annotate(
        received=Coalesce(Sum('payments__amount'), Value(0))
    ).annotate(
        remaining=ExpressionWrapper(
            F('subtotal') - F('discount_amount') - F('received'),
            output_field=IntegerField(),
        )
    )

    outstanding_credit = (
        unpaid_bills.filter(remaining__gt=0)
        .aggregate(total=Sum('remaining'))['total'] or 0
    )

    active_tables = TableDay.objects.filter(closed_at__isnull=True).count()

    running_frames = Frame.objects.filter(
        status=Frame.Status.RUNNING
    ).count()

    over_limit = Discount.objects.filter(
        given_at__date=today,
        is_over_limit=True,
    )

    over_limit_count = over_limit.count()
    over_limit_amount = over_limit.aggregate(
        total=Sum('amount')
    )['total'] or 0

    table_performance = []

    for table in PlayTable.objects.all():
        frames = Frame.objects.filter(
            table_day__table=table,
            started_at__date=today,
            status=Frame.Status.COMPLETED,
        )

        table_performance.append({
            'table': table,
            'frames': frames.count(),
            'centuries': frames.filter(
                mode=Frame.Mode.CENTURY
            ).count(),
            'minutes': frames.aggregate(
                total=Sum('minutes')
            )['total'] or 0,
        })

    context = {
        'today_sales': sales_total,
        'money_received': received_total,
        'outstanding_credit': outstanding_credit,
        'active_tables': active_tables,
        'running_frames': running_frames,
        'over_limit_count': over_limit_count,
        'over_limit_amount': over_limit_amount,
        'table_performance': table_performance,
        'is_admin_user': True,
    }

    return render(request, 'accounts/admin_dashboard.html', context)


@operations_required
def staff_home(request):
    return render(request, 'accounts/staff_home.html')


@admin_required
def change_password(request):
    User = get_user_model()

    eligible_users = User.objects.filter(
        is_active=True
    ).filter(
        Q(groups__name__in=[ADMIN_GROUP, STAFF_GROUP]) |
        Q(is_superuser=True)
    ).distinct().order_by('username')

    accounts = [
        {
            'user': account,
            'role': 'Admin' if is_admin(account) else 'Staff',
        }
        for account in eligible_users
    ]

    error = None
    success = None
    selected_user_id = ''

    if request.method == 'POST':
        selected_user_id = request.POST.get('user_id', '').strip()
        current_password = request.POST.get('current_password', '')
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')

        target_user = eligible_users.filter(
            pk=selected_user_id
        ).first()

        if not target_user:
            error = 'Please select a valid Admin or Staff account.'

        elif not request.user.check_password(current_password):
            error = 'Your current Admin password is incorrect.'

        elif not new_password:
            error = 'Please enter a new password.'

        elif new_password != confirm_password:
            error = 'The new passwords do not match.'

        else:
            try:
                validate_password(new_password, user=target_user)

            except ValidationError as validation_error:
                error = ' '.join(validation_error.messages)

            else:
                target_user.set_password(new_password)
                target_user.save(update_fields=['password'])

                if target_user.pk == request.user.pk:
                    update_session_auth_hash(request, target_user)

                success = (
                    f'Password successfully changed for '
                    f'{target_user.username}.'
                )

    context = {
        'accounts': accounts,
        'error': error,
        'success': success,
        'selected_user_id': selected_user_id,
        'is_admin_user': True,
    }

    return render(request, 'accounts/change_password.html', context)
