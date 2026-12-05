from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from .models import PlayTable, Price


class PricesPageTests(TestCase):
    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        staff_group, _ = Group.objects.get_or_create(name='Staff')
        self.admin = User.objects.create_user('boss', password='x')
        self.admin.groups.add(admin_group)
        self.staff = User.objects.create_user('counter', password='x')
        self.staff.groups.add(staff_group)
        self.table = PlayTable.objects.create(name='Table 1', sort_order=1)
        self.room = PlayTable.objects.create(
            name='Private Room', kind='private_room', sort_order=7
        )
        self.url = reverse('tables:prices')

    def test_anonymous_goes_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)

    def test_staff_cannot_open_page(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_staff_cannot_save_prices(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            self.url, {'table_id': self.table.id, 'single_frame': '100'}
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Price.objects.count(), 0)

    def test_admin_can_open_page(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_admin_saves_prices_and_history_is_kept(self):
        self.client.force_login(self.admin)
        self.client.post(self.url, {
            'table_id': self.table.id,
            'single_frame': '100',
            'double_frame': '200',
        })
        self.assertEqual(self.table.current_price('single_frame'), 100)
        self.assertEqual(self.table.current_price('double_frame'), 200)
        self.assertEqual(Price.objects.count(), 2)

        self.client.post(self.url, {
            'table_id': self.table.id,
            'single_frame': '150',
            'double_frame': '200',
        })
        self.assertEqual(self.table.current_price('single_frame'), 150)
        # old row kept, only the changed price added a row
        self.assertEqual(Price.objects.count(), 3)
        self.assertEqual(
            Price.objects.filter(
                table=self.table, price_type='single_frame'
            ).count(),
            2,
        )

    def test_same_price_adds_no_row(self):
        self.client.force_login(self.admin)
        data = {'table_id': self.table.id, 'single_frame': '100'}
        self.client.post(self.url, data)
        self.client.post(self.url, data)
        self.assertEqual(Price.objects.count(), 1)

    def test_bad_input_saves_nothing(self):
        self.client.force_login(self.admin)
        self.client.post(self.url, {
            'table_id': self.table.id,
            'single_frame': 'abc',
            'double_frame': '200',
        })
        self.assertEqual(Price.objects.count(), 0)

    def test_per_hour_only_for_private_room(self):
        self.client.force_login(self.admin)
        self.client.post(
            self.url, {'table_id': self.table.id, 'per_hour': '1200'}
        )
        self.assertEqual(Price.objects.count(), 0)
        self.client.post(
            self.url, {'table_id': self.room.id, 'per_hour': '1200'}
        )
        self.assertEqual(self.room.current_price('per_hour'), 1200)

    def test_changed_by_is_recorded(self):
        self.client.force_login(self.admin)
        self.client.post(
            self.url, {'table_id': self.table.id, 'single_frame': '100'}
        )
        self.assertEqual(Price.objects.get().changed_by, self.admin)
