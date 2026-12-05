from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

ADMIN_GROUP = 'Admin'
STAFF_GROUP = 'Staff'


def is_admin(user):
    """Admin = an active user in the Admin role (or a superuser)."""
    return (
        user.is_authenticated
        and user.is_active
        and (user.is_superuser or user.groups.filter(name=ADMIN_GROUP).exists())
    )


def is_staff_member(user):
    """Staff = an active user in the Staff role."""
    return (
        user.is_authenticated
        and user.is_active
        and user.groups.filter(name=STAFF_GROUP).exists()
    )


def admin_required(view):
    """Only the Admin can open this page. Everyone else gets 403."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not is_admin(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return login_required(wrapper)


def operations_required(view):
    """Admin or Staff can open this page. Everyone else gets 403."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not (is_admin(request.user) or is_staff_member(request.user)):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return login_required(wrapper)
