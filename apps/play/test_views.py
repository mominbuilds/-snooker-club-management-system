from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from apps.customers.models import Customer
from apps.tables.models import PlayTable, Price

from .models import Frame
from .services import start_frame


class PlayPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        staff_group, _ = Group.objects.get_or_create(name='Staff')
        cls.staff = User.objects.create_user('counter', password='x')
        cls.staff.groups.add(staff_group)
        cls.nobody = User.objects.create_user('nobody', password='x')
        cls.table = PlayTable.objects.create(name='Table 1', sort_order=1)
        Price.objects.create(
            table=cls.table, price_type='single_frame', amount=120
        )
        Price.objects.create(
            table=cls.table, price_type='double_frame', amount=240
        )

    def setUp(self):
        self.board_url = reverse('play:board')
        self.start_url = reverse('play:start', args=[self.table.pk])
        self.close_url = reverse('play:close', args=[self.table.pk])

    def running_single(self):
        return start_frame(
            self.table, 'single',
            {'A': [{'name': 'Ali'}], 'B': [{'name': 'Bilal'}]},
        )

    def test_anonymous_goes_to_login(self):
        self.assertEqual(self.client.get(self.board_url).status_code, 302)

    def test_user_without_role_gets_403(self):
        self.client.force_login(self.nobody)
        self.assertEqual(self.client.get(self.board_url).status_code, 403)
        self.assertEqual(self.client.get(self.start_url).status_code, 403)

    def test_staff_sees_board(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.board_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Table 1')

    def test_start_single_with_typed_names(self):
        self.client.force_login(self.staff)
        response = self.client.post(self.start_url, {
            'mode': 'single', 'a1_name': 'Ali', 'b1_name': 'Bilal',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Frame.objects.count(), 1)
        self.assertEqual(Frame.objects.get().players.count(), 2)

    def test_start_with_saved_customer(self):
        c = Customer.objects.create(name='Zeeshan')
        self.client.force_login(self.staff)
        self.client.post(self.start_url, {
            'mode': 'single', 'a1_customer': str(c.pk), 'b1_name': 'Bilal',
        })
        p = Frame.objects.get().players.get(side='A')
        self.assertEqual(p.customer, c)
        self.assertEqual(p.name, 'Zeeshan')

    def test_double_with_missing_players_saves_nothing(self):
        self.client.force_login(self.staff)
        response = self.client.post(self.start_url, {
            'mode': 'double', 'a1_name': 'Ali', 'b1_name': 'Bilal',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Frame.objects.count(), 0)

    def test_double_with_four_players(self):
        self.client.force_login(self.staff)
        self.client.post(self.start_url, {
            'mode': 'double', 'a1_name': 'Ali', 'a2_name': 'Asad',
            'b1_name': 'Bilal', 'b2_name': 'Basit',
        })
        self.assertEqual(Frame.objects.get().players.count(), 4)

    def test_cannot_start_while_frame_running(self):
        self.running_single()
        self.client.force_login(self.staff)
        self.client.post(self.start_url, {
            'mode': 'single', 'a1_name': 'X', 'b1_name': 'Y',
        })
        self.assertEqual(Frame.objects.count(), 1)

    def test_end_frame_charges_loser(self):
        frame = self.running_single()
        self.client.force_login(self.staff)
        self.client.post(
            reverse('play:end', args=[frame.pk]), {'losing_side': 'B'}
        )
        frame.refresh_from_db()
        self.assertEqual(frame.status, 'completed')
        self.assertEqual(frame.players.get(side='B').amount_charged, 120)

    def test_end_needs_post(self):
        frame = self.running_single()
        self.client.force_login(self.staff)
        response = self.client.get(reverse('play:end', args=[frame.pk]))
        self.assertEqual(response.status_code, 405)

    def test_quit_needs_reason(self):
        frame = self.running_single()
        self.client.force_login(self.staff)
        self.client.post(
            reverse('play:quit', args=[frame.pk]), {'reason': '  '}
        )
        frame.refresh_from_db()
        self.assertEqual(frame.status, 'running')

    def test_quit_with_reason(self):
        frame = self.running_single()
        self.client.force_login(self.staff)
        self.client.post(
            reverse('play:quit', args=[frame.pk]), {'reason': 'Power cut'}
        )
        frame.refresh_from_db()
        self.assertEqual(frame.status, 'quit')
        self.assertEqual(frame.quit_reason, 'Power cut')

    def test_close_refused_while_running_then_allowed(self):
        frame = self.running_single()
        self.client.force_login(self.staff)
        self.client.post(self.close_url)
        day = frame.table_day
        day.refresh_from_db()
        self.assertIsNone(day.closed_at)
        self.client.post(
            reverse('play:end', args=[frame.pk]), {'losing_side': 'A'}
        )
        self.client.post(self.close_url)
        day.refresh_from_db()
        self.assertIsNotNone(day.closed_at)

    def test_same_players_prefills_names(self):
        frame = self.running_single()
        self.client.force_login(self.staff)
        self.client.post(
            reverse('play:end', args=[frame.pk]), {'losing_side': 'A'}
        )
        response = self.client.get(self.start_url, {'same': '1'})
        self.assertContains(response, 'value="Ali"')
        self.assertContains(response, 'value="Bilal"')
