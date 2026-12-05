from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.play.services import PlayError
from apps.tables.models import PlayTable, Price

from .models import Discount
from .services import add_discount, add_payment
from .test_payments import make_unpaid_bill


class DiscountServiceTests(TestCase):
    def setUp(self):
        self.table = PlayTable.objects.create(name='Table 1', sort_order=1)
        Price.objects.create(
            table=self.table, price_type='single_frame', amount=120
        )
        self.bill = make_unpaid_bill(self.table)
        self.user = User.objects.create_user('counter', password='x')

    def test_discount_saved_with_reason_and_user(self):
        add_discount(self.bill, '20', 'Regular customer', user=self.user)
        d = Discount.objects.get()
        self.assertEqual(d.amount, 20)
        self.assertEqual(d.reason, 'Regular customer')
        self.assertEqual(d.given_by, self.user)
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.discount_amount, 20)
        self.assertEqual(self.bill.final_amount, 100)

    def test_any_amount_up_to_balance_is_allowed(self):
        add_discount(self.bill, '119')
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.final_amount, 1)
        self.assertEqual(self.bill.status, 'unpaid')

    def test_full_discount_marks_bill_paid(self):
        add_discount(self.bill, '120')
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.status, 'paid')
        self.assertIsNotNone(self.bill.paid_at)

    def test_discount_after_part_payment_can_complete_bill(self):
        add_payment(self.bill, 'cash', '50')
        add_discount(self.bill, '70')
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.status, 'paid')
        self.assertEqual(self.bill.final_amount, 50)

    def test_more_than_balance_refused(self):
        add_payment(self.bill, 'cash', '50')
        with self.assertRaises(PlayError):
            add_discount(self.bill, '71')
        self.assertEqual(Discount.objects.count(), 0)

    def test_bad_amounts_refused(self):
        for bad in ('0', 'abc', '-5', '', '2.5'):
            with self.assertRaises(PlayError):
                add_discount(self.bill, bad)
        self.assertEqual(Discount.objects.count(), 0)

    def test_paid_bill_cannot_get_discount(self):
        add_payment(self.bill, 'cash', '120')
        with self.assertRaises(PlayError):
            add_discount(self.bill, '10')

    def test_discounts_add_up(self):
        add_discount(self.bill, '20')
        add_discount(self.bill, '30')
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.discount_amount, 50)
        self.assertEqual(Discount.objects.count(), 2)

    def test_other_players_bill_is_not_changed(self):
        second = make_unpaid_bill(self.table, loser='Basit')
        add_discount(self.bill, '20')
        second.refresh_from_db()
        self.assertEqual(second.discount_amount, 0)

    def test_pay_after_discount(self):
        add_discount(self.bill, '20')
        add_payment(self.bill, 'cash', '100')
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.status, 'paid')


class DiscountPagesTests(TestCase):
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
        self.url = reverse('billing:discount', args=[self.bill.pk])
        self.pay_url = reverse('billing:pay', args=[self.bill.pk])
        self.bill_url = reverse('billing:bill', args=[self.bill.pk])
        self.list_url = reverse('billing:discounts')
        self.history_url = reverse('billing:history')
        self.client.force_login(self.staff)

    def test_discount_needs_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_user_without_role_gets_403(self):
        self.client.force_login(self.nobody)
        self.assertEqual(self.client.get(self.list_url).status_code, 403)
        self.assertEqual(
            self.client.post(self.url, {'amount': '5'}).status_code, 403
        )

    def test_staff_gives_discount_and_page_shows_it(self):
        self.client.post(self.url, {'amount': '20', 'reason': 'Friend'})
        self.bill.refresh_from_db()
        self.assertEqual(self.bill.discount_amount, 20)
        page = self.client.get(self.bill_url)
        self.assertContains(page, 'Friend')
        self.assertContains(page, 'Rs. 100')

    def test_bad_discount_saves_nothing(self):
        self.client.post(self.url, {'amount': 'abc'})
        self.assertEqual(Discount.objects.count(), 0)

    def test_sales_history_shows_discount(self):
        self.client.post(self.url, {'amount': '20', 'reason': 'Friend'})
        self.client.post(
            self.pay_url, {'method': 'cash', 'amount': '100'}
        )
        response = self.client.get(self.history_url)
        self.assertContains(response, 'Rs. 120')
        self.assertContains(response, 'Rs. 20')
        self.assertContains(response, 'TOTAL DISCOUNTS')

    def test_discount_history_lists_it(self):
        self.client.post(self.url, {'amount': '20', 'reason': 'Friend'})
        response = self.client.get(self.list_url)
        self.assertContains(response, 'Friend')
        self.assertContains(response, 'Bilal')

    def test_discount_history_date_filter(self):
        self.client.post(self.url, {'amount': '20', 'reason': 'Friend'})
        today = timezone.localdate().isoformat()
        self.assertContains(
            self.client.get(self.list_url, {'from_date': today}), 'Friend'
        )
        self.assertNotContains(
            self.client.get(self.list_url, {'from_date': '2099-01-01'}), 'Friend'
        )

    def test_board_has_discount_history_link(self):
        response = self.client.get(reverse('play:board'))
        self.assertContains(response, 'Discount History')
