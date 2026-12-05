from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.play.services import (
    PlayError, end_frame, get_open_day, start_frame,
)
from apps.tables.models import PlayTable, Price

from .models import Bill, Payment
from .services import add_payment, create_bill, make_key


def make_unpaid_bill(table, loser='Bilal', minutes=10):
    t0 = timezone.now() - timedelta(minutes=minutes + 5)
    f = start_frame(
        table, 'single',
        {'A': [{'name': 'Ali'}], 'B': [{'name': loser}]}, now=t0,
    )
    end_frame(f, 'B', now=t0 + timedelta(minutes=minutes))
    return create_bill(get_open_day(table), make_key(name=loser))


class PaymentServiceTests(TestCase):
    def setUp(self):
        self.table = PlayTable.objects.create(name='Table 1', sort_order=1)
        Price.objects.create(
            table=self.table, price_type='single_frame', amount=120
        )
        self.bill = make_unpaid_bill(self.table)

    def test_cash_full_payment_marks_paid(self):
        add_payment(self.bill, 'cash', '120')
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.status, 'paid')
        self.assertIsNotNone(self.bill.paid_at)
        self.assertEqual(self.bill.balance, 0)

    def test_part_payments(self):
        add_payment(self.bill, 'cash', '50')
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.status, 'unpaid')
        self.assertEqual(self.bill.balance, 70)
        add_payment(self.bill, 'cash', '70')
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.status, 'paid')

    def test_overpay_refused(self):
        with self.assertRaises(PlayError):
            add_payment(self.bill, 'cash', '121')
        self.assertEqual(Payment.objects.count(), 0)

    def test_bad_amounts_refused(self):
        for bad in ('0', 'abc', '-5', '', '1.5'):
            with self.assertRaises(PlayError):
                add_payment(self.bill, 'cash', bad)
        self.assertEqual(Payment.objects.count(), 0)

    def test_online_needs_number(self):
        with self.assertRaises(PlayError):
            add_payment(self.bill, 'jazzcash', '120', '   ')
        self.assertEqual(Payment.objects.count(), 0)

    def test_online_saves_method_and_number(self):
        add_payment(self.bill, 'easypaisa', '120', '0300-1234567')
        p = Payment.objects.get()
        self.assertEqual(p.method, 'easypaisa')
        self.assertEqual(p.sender_number, '0300-1234567')

    def test_cash_ignores_number(self):
        add_payment(self.bill, 'cash', '120', '0300')
        self.assertEqual(Payment.objects.get().sender_number, '')

    def test_invalid_method_refused(self):
        with self.assertRaises(PlayError):
            add_payment(self.bill, 'bitcoin', '120', '1')

    def test_paid_bill_cannot_be_paid_again(self):
        add_payment(self.bill, 'cash', '120')
        with self.assertRaises(PlayError):
            add_payment(self.bill, 'cash', '1')

    def test_discount_reduces_balance(self):
        self.bill.discount_amount = 20
        self.bill.save()
        self.assertEqual(self.bill.final_amount, 100)
        add_payment(self.bill, 'cash', '100')
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.status, 'paid')


class PaymentPagesTests(TestCase):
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

    def setUp(self):
        self.bill = make_unpaid_bill(self.table)
        self.pay_url = reverse('billing:pay', args=[self.bill.pk])
        self.bill_url = reverse('billing:bill', args=[self.bill.pk])
        self.history_url = reverse('billing:history')
        self.client.force_login(self.staff)

    def test_pay_needs_post(self):
        self.assertEqual(self.client.get(self.pay_url).status_code, 405)

    def test_user_without_role_gets_403(self):
        self.client.force_login(self.nobody)
        self.assertEqual(self.client.get(self.history_url).status_code, 403)
        self.assertEqual(
            self.client.post(self.pay_url, {'amount': '1'}).status_code, 403
        )

    def test_staff_pays_cash_and_bill_becomes_paid(self):
        self.client.post(
            self.pay_url, {'method': 'cash', 'amount': '120'}
        )
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.status, 'paid')

    def test_online_without_number_saves_nothing(self):
        self.client.post(
            self.pay_url,
            {'method': 'jazzcash', 'amount': '120', 'sender_number': ''},
        )
        self.assertEqual(Payment.objects.count(), 0)

    def test_bill_page_shows_total_minutes_and_form(self):
        response = self.client.get(self.bill_url)
        self.assertContains(response, '10 playing minutes')
        self.assertContains(response, 'Receive Payment')
        self.assertContains(response, 'Raast')

    def test_history_lists_paid_only(self):
        self.assertNotContains(self.client.get(self.history_url), 'Bilal')
        self.client.post(
            self.pay_url, {'method': 'cash', 'amount': '120'}
        )
        response = self.client.get(self.history_url)
        self.assertContains(response, 'Bilal')
        self.assertContains(response, 'Rs. 120')

    def test_history_shows_method(self):
        self.client.post(self.pay_url, {
            'method': 'raast', 'amount': '120', 'sender_number': '0300',
        })
        self.assertContains(self.client.get(self.history_url), 'Raast')

    def test_history_date_filter(self):
        self.client.post(
            self.pay_url, {'method': 'cash', 'amount': '120'}
        )
        today = timezone.localdate().isoformat()
        self.assertContains(
            self.client.get(self.history_url, {'from_date': today}), 'Bilal'
        )
        self.assertNotContains(
            self.client.get(self.history_url, {'from_date': '2099-01-01'}),
            'Bilal',
        )

    def test_board_has_history_link(self):
        response = self.client.get(reverse('play:board'))
        self.assertContains(response, 'Sales History')
