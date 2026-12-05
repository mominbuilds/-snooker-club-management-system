from .roles import is_admin, is_staff_member


def user_role(request):
    user = request.user

    return {
        'is_admin_user': is_admin(user),
        'is_staff_user': is_staff_member(user),
    }
