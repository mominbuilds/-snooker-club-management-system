from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .roles import ADMIN_GROUP, STAFF_GROUP


class RoleAccessTests(TestCase):
    def setUp(self):
        User = get_user_model()
        admin_group = Group.objects.create(name=ADMIN_GROUP)
        staff_group = Group.objects.create(name=STAFF_GROUP)

        self.admin = User.objects.create_user('boss', password='test-pass-12345')
        self.admin.groups.add(admin_group)

        self.staff = User.objects.create_user('counter', password='test-pass-12345')
        self.staff.groups.add(staff_group)

        self.nobody = User.objects.create_user('nobody', password='test-pass-12345')

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(reverse('accounts:admin_dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)

    def test_staff_cannot_open_admin_dashboard(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse('accounts:admin_dashboard'))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_open_admin_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('accounts:admin_dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_staff_can_open_staff_home(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse('accounts:staff_home'))
        self.assertEqual(response.status_code, 200)

    def test_admin_can_open_staff_home(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('accounts:staff_home'))
        self.assertEqual(response.status_code, 200)

    def test_user_without_role_is_blocked(self):
        self.client.force_login(self.nobody)
        self.assertEqual(self.client.get(reverse('accounts:admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('accounts:staff_home')).status_code, 403)

    def test_home_sends_each_role_to_its_page(self):
        self.client.force_login(self.admin)
        self.assertRedirects(
            self.client.get(reverse('accounts:home')),
            reverse('accounts:admin_dashboard'),
        )
        self.client.force_login(self.staff)
        self.assertRedirects(
            self.client.get(reverse('accounts:home')),
            reverse('accounts:staff_home'),
        )

    def test_staff_cannot_use_django_admin_site(self):
        self.client.force_login(self.staff)
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response.url)

    def test_switched_off_staff_account_is_blocked(self):
        self.staff.is_active = False
        self.staff.save()
        self.client.force_login(self.staff)
        response = self.client.get(reverse('accounts:staff_home'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)
