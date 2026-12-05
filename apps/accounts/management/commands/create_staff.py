import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.roles import STAFF_GROUP


class Command(BaseCommand):
    help = 'Create the shared Staff login (Staff role only, no admin rights).'

    def add_arguments(self, parser):
        parser.add_argument('username')

    def handle(self, *args, **options):
        User = get_user_model()
        username = options['username']

        if User.objects.filter(username=username).exists():
            raise CommandError(f'The username "{username}" already exists.')

        password = getpass.getpass('Password: ')
        if password != getpass.getpass('Password (again): '):
            raise CommandError('The two passwords do not match.')

        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(' '.join(error.messages))

        user = User.objects.create_user(username=username, password=password)
        user.groups.add(Group.objects.get(name=STAFF_GROUP))
        self.stdout.write(self.style.SUCCESS(f'Staff login created: {username}'))
