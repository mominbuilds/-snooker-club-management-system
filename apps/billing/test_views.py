from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.play.models import TableDay
from apps.play.services import end_frame, start_frame
from apps.tables.models import PlayTable, Price

from .models import Bill


class BillingPagesTests(TestCase):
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
        cls.day = TableDay.objects.create(
            table=cls.table, opened_at=timezone.now(), opened_by=cls.staff
        )

    def setUp(self):
        self.url = reverse('billing:visit', args=[self.day.pk])
        self.make_url = reverse('billing:visit_make', args=[self.day.pk])

    def play(self, loser='B'):
        f = start_frame(
            self.table, 'single',
            {'A': [{'name': 'Ali'}], 'B': [{'name': 'Bilal'}]},
        )
        end_frame(f, loser)
        return f

    def test_anonymous_goes_to_login(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_user_without_role_gets_403(self):
        self.client.force_login(self.nobody)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_page_opens_when_nothing_played(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Nobody has anything to bill')

    def test_page_lists_loser_with_total(self):
        self.play()
        self.play()
        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertContains(response, 'Bilal')
        self.assertContains(response, 'Rs. 240')

    def test_make_bill_and_open_it(self):
        self.play()
        self.client.force_login(self.staff)
        response = self.client.post(
            self.make_url, {'key_type': 'n', 'key_value': 'bilal'}
        )
        bill = Bill.objects.get()
        self.assertRedirects(
            response, reverse('billing:bill', args=[bill.pk])
        )
        page = self.client.get(reverse('billing:bill', args=[bill.pk]))
        self.assertContains(page, 'Single frame')
        self.assertContains(page, 'Rs. 120')

    def test_billed_player_leaves_the_list(self):
        self.play()
        self.client.force_login(self.staff)
        self.client.post(
            self.make_url, {'key_type': 'n', 'key_value': 'bilal'}
        )
        response = self.client.get(self.url)
        self.assertContains(response, 'Nobody has anything to bill')
        self.assertContains(response, 'Unpaid')

    def test_winner_cannot_be_billed(self):
        self.play(loser='B')
        self.client.force_login(self.staff)
        self.client.post(
            self.make_url, {'key_type': 'n', 'key_value': 'ali'}
        )
        self.assertEqual(Bill.objects.count(), 0)

    def test_make_bill_needs_post(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.make_url).status_code, 405)

    def test_bad_key_makes_no_bill(self):
        self.play()
        self.client.force_login(self.staff)
        self.client.post(self.make_url, {'key_type': 'x', 'key_value': ''})
        self.assertEqual(Bill.objects.count(), 0)

    def test_board_has_bill_pay_link(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse('play:board'))
        self.assertContains(response, 'Billing & Payments')

