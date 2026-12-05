from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from apps.accounts.roles import ADMIN_GROUP, STAFF_GROUP


class Command(BaseCommand):
    help = 'Create the Admin and Staff roles and put every superuser in the Admin role.'

    def handle(self, *args, **options):
        admin_group, _ = Group.objects.get_or_create(name=ADMIN_GROUP)
        Group.objects.get_or_create(name=STAFF_GROUP)

        User = get_user_model()
        for user in User.objects.filter(is_superuser=True):
            user.groups.add(admin_group)
            self.stdout.write(f'Admin role given to: {user.username}')

        self.stdout.write(self.style.SUCCESS('Roles ready: Admin and Staff.'))
