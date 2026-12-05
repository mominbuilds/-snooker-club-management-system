from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from .models import Customer


class CustomerPagesTests(TestCase):
    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        staff_group, _ = Group.objects.get_or_create(name='Staff')
        self.admin = User.objects.create_user('boss', password='x')
        self.admin.groups.add(admin_group)
        self.staff = User.objects.create_user('counter', password='x')
        self.staff.groups.add(staff_group)
        self.nobody = User.objects.create_user('nobody', password='x')
        self.list_url = reverse('customers:list')
        self.add_url = reverse('customers:add')

    def edit_url(self, customer):
        return reverse('customers:edit', args=[customer.pk])

    def test_anonymous_goes_to_login(self):
        self.assertEqual(self.client.get(self.list_url).status_code, 302)

    def test_user_without_role_gets_403(self):
        self.client.force_login(self.nobody)
        self.assertEqual(self.client.get(self.list_url).status_code, 403)
        self.assertEqual(self.client.get(self.add_url).status_code, 403)

    def test_staff_can_open_list(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.list_url).status_code, 200)

    def test_admin_can_open_list(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.list_url).status_code, 200)

    def test_staff_can_add_customer_with_name_only(self):
        self.client.force_login(self.staff)
        response = self.client.post(self.add_url, {'name': 'Ali', 'phone': ''})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Customer.objects.count(), 1)
        self.assertEqual(Customer.objects.get().phone, '')

    def test_name_is_required(self):
        self.client.force_login(self.staff)
        response = self.client.post(self.add_url, {'name': '  ', 'phone': '1'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Customer.objects.count(), 0)

    def test_name_is_trimmed(self):
        self.client.force_login(self.staff)
        self.client.post(self.add_url, {'name': '  Ali  ', 'phone': ''})
        self.assertEqual(Customer.objects.get().name, 'Ali')

    def test_duplicate_name_warns_and_does_not_save(self):
        Customer.objects.create(name='Ali')
        self.client.force_login(self.staff)
        response = self.client.post(self.add_url, {'name': 'Ali', 'phone': ''})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')
        self.assertEqual(Customer.objects.count(), 1)

    def test_duplicate_check_ignores_case(self):
        Customer.objects.create(name='Ali')
        self.client.force_login(self.staff)
        response = self.client.post(self.add_url, {'name': 'ALI', 'phone': ''})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Customer.objects.count(), 1)

    def test_duplicate_name_not_allowed_even_with_confirm(self):
        Customer.objects.create(name='Ali')
        self.client.force_login(self.staff)
        response = self.client.post(
            self.add_url, {'name': 'Ali', 'phone': '0300', 'confirm': '1'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')
        self.assertEqual(Customer.objects.count(), 1)

    def test_staff_can_edit_customer(self):
        c = Customer.objects.create(name='Ali')
        self.client.force_login(self.staff)
        response = self.client.post(
            self.edit_url(c), {'name': 'Ali Khan', 'phone': '0300'}
        )
        self.assertEqual(response.status_code, 302)
        c.refresh_from_db()
        self.assertEqual(c.name, 'Ali Khan')
        self.assertEqual(c.phone, '0300')

    def test_edit_keeping_own_name_has_no_warning(self):
        c = Customer.objects.create(name='Ali')
        self.client.force_login(self.staff)
        response = self.client.post(
            self.edit_url(c), {'name': 'Ali', 'phone': '0300'}
        )
        self.assertEqual(response.status_code, 302)
        c.refresh_from_db()
        self.assertEqual(c.phone, '0300')

    def test_edit_to_another_customers_name_warns(self):
        Customer.objects.create(name='Ali')
        other = Customer.objects.create(name='Bilal')
        self.client.force_login(self.staff)
        response = self.client.post(
            self.edit_url(other), {'name': 'Ali', 'phone': ''}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')
        other.refresh_from_db()
        self.assertEqual(other.name, 'Bilal')

    def test_search_finds_by_name_and_phone(self):
        Customer.objects.create(name='Zeeshan', phone='0300111')
        Customer.objects.create(name='Bilal', phone='0321222')
        self.client.force_login(self.staff)
        by_name = self.client.get(self.list_url, {'q': 'Zeeshan'})
        self.assertContains(by_name, 'Zeeshan')
        self.assertNotContains(by_name, 'Bilal')
        by_phone = self.client.get(self.list_url, {'q': '0321'})
        self.assertContains(by_phone, 'Bilal')
        self.assertNotContains(by_phone, 'Zeeshan')
