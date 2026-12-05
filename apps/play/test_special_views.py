from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from apps.customers.models import Customer
from apps.tables.models import PlayTable, Price

from .models import Frame
from .special import start_century, start_hourly


class SpecialPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        staff_group, _ = Group.objects.get_or_create(name='Staff')
        cls.staff = User.objects.create_user('counter', password='x')
        cls.staff.groups.add(staff_group)
        cls.nobody = User.objects.create_user('nobody', password='x')
        cls.table = PlayTable.objects.create(name='Table 1', sort_order=1)
        cls.room = PlayTable.objects.create(
            name='Private Room', kind='private_room', sort_order=7
        )
        for t in (cls.table, cls.room):
            Price.objects.create(
                table=t, price_type='century_per_minute', amount=10
            )
        Price.objects.create(
            table=cls.room, price_type='per_hour', amount=1200
        )

    def setUp(self):
        self.client.force_login(self.staff)
        self.c_url = reverse('play:century_start', args=[self.table.pk])
        self.h_url = reverse('play:hourly_start', args=[self.room.pk])

    def test_user_without_role_gets_403(self):
        self.client.force_login(self.nobody)
        self.assertEqual(self.client.get(self.c_url).status_code, 403)
        self.assertEqual(self.client.get(self.h_url).status_code, 403)

    def test_century_page_opens(self):
        self.assertEqual(self.client.get(self.c_url).status_code, 200)

    def test_start_century_with_three_players(self):
        c = Customer.objects.create(name='Zeeshan')
        response = self.client.post(self.c_url, {
            'count': '3', 'p1_customer': str(c.pk),
            'p2_name': 'Bilal', 'p3_name': 'Asad',
        })
        self.assertEqual(response.status_code, 302)
        f = Frame.objects.get()
        self.assertEqual(f.mode, 'century')
        self.assertEqual(f.players.count(), 3)

    def test_century_with_one_player_saves_nothing(self):
        response = self.client.post(
            self.c_url, {'count': '2', 'p1_name': 'Ali'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Frame.objects.count(), 0)

    def test_add_another_player_adds_slot_and_starts_nothing(self):
        response = self.client.post(self.c_url, {
            'count': '2', 'add_slot': '1',
            'p1_name': 'Ali', 'p2_name': 'Bilal',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Player 3')
        self.assertContains(response, 'value="Ali"')
        self.assertContains(response, 'value="Bilal"')
        self.assertEqual(Frame.objects.count(), 0)

    def test_century_end_charges_loser(self):
        f = start_century(
            self.table, [{'name': 'Ali'}, {'name': 'Bilal'}]
        )
        pid = f.players.get(name='Bilal').pk
        self.client.post(
            reverse('play:century_end', args=[f.pk]), {'player_id': pid}
        )
        f.refresh_from_db()
        self.assertEqual(f.status, 'completed')
        self.assertTrue(f.players.get(pk=pid).is_payer)

    def test_century_end_needs_post(self):
        f = start_century(
            self.table, [{'name': 'Ali'}, {'name': 'Bilal'}]
        )
        response = self.client.get(reverse('play:century_end', args=[f.pk]))
        self.assertEqual(response.status_code, 405)

    def test_hourly_only_in_private_room_page(self):
        url = reverse('play:hourly_start', args=[self.table.pk])
        self.client.post(url, {'p1_name': 'Ali'})
        self.assertEqual(Frame.objects.count(), 0)

    def test_start_and_end_hourly(self):
        response = self.client.post(self.h_url, {'p1_name': 'Ali'})
        self.assertEqual(response.status_code, 302)
        f = Frame.objects.get()
        self.assertEqual(f.mode, 'hourly')
        self.client.post(reverse('play:hourly_end', args=[f.pk]))
        f.refresh_from_db()
        self.assertEqual(f.status, 'completed')
        self.assertEqual(f.price_charged, 600)

    def test_hourly_needs_a_name(self):
        self.client.post(self.h_url, {'p1_name': '  '})
        self.assertEqual(Frame.objects.count(), 0)

    def test_board_shows_century_and_hourly_buttons(self):
        response = self.client.get(reverse('play:board'))
        self.assertContains(response, 'Start Century')
        self.assertContains(response, 'Start Per Hour')

    def test_running_century_shows_player_buttons(self):
        start_century(self.table, [{'name': 'Ali'}, {'name': 'Bilal'}])
        response = self.client.get(reverse('play:board'))
        self.assertContains(response, 'Ali lost')
        self.assertContains(response, 'Bilal lost')

    def test_running_hourly_shows_end_session(self):
        start_hourly(self.room, {'name': 'Ali'})
        response = self.client.get(reverse('play:board'))
        self.assertContains(response, 'End Hourly Session')
