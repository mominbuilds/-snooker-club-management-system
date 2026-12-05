from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.customers.models import Customer
from apps.play.services import (
    PlayError, end_frame, get_open_day, quit_frame, start_frame,
)
from apps.play.special import end_century, start_century
from apps.tables.models import PlayTable, Price

from .models import BillLine
from .services import create_bill, make_key, people_with_unbilled


class BillingServiceTests(TestCase):
    def setUp(self):
        self.table = self.make_table('Table 1', 1)
        self.t0 = timezone.now()
        self.tick = 0

    def make_table(self, name, order):
        t = PlayTable.objects.create(name=name, sort_order=order)
        Price.objects.create(table=t, price_type='single_frame', amount=120)
        Price.objects.create(table=t, price_type='double_frame', amount=240)
        Price.objects.create(
            table=t, price_type='century_per_minute', amount=10
        )
        return t

    def now(self):
        self.tick += 30
        return self.t0 + timedelta(minutes=self.tick)

    def single(self, loser='B', a='Ali', b='Bilal', table=None):
        table = table or self.table
        start = self.now()
        f = start_frame(
            table, 'single',
            {'A': [{'name': a}], 'B': [{'name': b}]}, now=start,
        )
        end_frame(f, loser, now=start + timedelta(minutes=10))
        return f

    def day(self, table=None):
        return get_open_day(table or self.table)

    def test_losses_on_same_table_go_in_one_bill(self):
        self.single()
        self.single()
        bill = create_bill(self.day(), make_key(name='Bilal'))
        self.assertEqual(bill.subtotal, 240)
        self.assertEqual(bill.lines.count(), 2)
        self.assertEqual(bill.name, 'Bilal')

    def test_century_and_frames_in_one_bill(self):
        self.single()
        start = self.now()
        c = start_century(
            self.table, [{'name': 'Ali'}, {'name': 'Bilal'}], now=start
        )
        loser = c.players.get(name='Bilal')
        end_century(c, loser.pk, now=start + timedelta(minutes=23))
        bill = create_bill(self.day(), make_key(name='Bilal'))
        self.assertEqual(bill.subtotal, 350)
        self.assertEqual(sum(l.minutes for l in bill.lines.all()), 33)
        self.assertEqual(bill.lines.count(), 2)

    def test_winner_has_nothing_to_bill(self):
        self.single(loser='B')
        with self.assertRaises(PlayError):
            create_bill(self.day(), make_key(name='Ali'))

    def test_double_each_losing_player_gets_own_bill(self):
        start = self.now()
        f = start_frame(
            self.table, 'double',
            {'A': [{'name': 'Ali'}, {'name': 'Asad'}],
             'B': [{'name': 'Bilal'}, {'name': 'Basit'}]},
            now=start,
        )
        end_frame(f, 'B', now=start + timedelta(minutes=23))
        b1 = create_bill(self.day(), make_key(name='Bilal'))
        b2 = create_bill(self.day(), make_key(name='Basit'))
        self.assertEqual(b1.subtotal, 120)
        self.assertEqual(b2.subtotal, 120)
        self.assertEqual(b1.lines.get().minutes, 23)
        self.assertEqual(b2.lines.get().minutes, 23)
        with self.assertRaises(PlayError):
            create_bill(self.day(), make_key(name='Ali'))

    def test_frame_is_billed_only_once(self):
        self.single()
        create_bill(self.day(), make_key(name='Bilal'))
        with self.assertRaises(PlayError):
            create_bill(self.day(), make_key(name='Bilal'))
        self.assertEqual(BillLine.objects.count(), 1)

    def test_new_loss_after_billing_makes_new_bill(self):
        self.single()
        b1 = create_bill(self.day(), make_key(name='Bilal'))
        self.single()
        b2 = create_bill(self.day(), make_key(name='Bilal'))
        self.assertNotEqual(b1.pk, b2.pk)
        self.assertEqual(b2.subtotal, 120)

    def test_player_still_playing_cannot_be_billed(self):
        self.single()
        start_frame(
            self.table, 'single',
            {'A': [{'name': 'Ali'}], 'B': [{'name': 'Bilal'}]},
            now=self.now(),
        )
        with self.assertRaises(PlayError):
            create_bill(self.day(), make_key(name='Bilal'))

    def test_typed_names_match_ignoring_capitals(self):
        self.single(b='Bilal')
        self.single(b='bilal ')
        bill = create_bill(self.day(), make_key(name='BILAL'))
        self.assertEqual(bill.subtotal, 240)

    def test_other_table_is_a_separate_bill(self):
        table2 = self.make_table('Table 2', 2)
        self.single()
        self.single(table=table2)
        b1 = create_bill(self.day(), make_key(name='Bilal'))
        b2 = create_bill(self.day(table2), make_key(name='Bilal'))
        self.assertNotEqual(b1.pk, b2.pk)
        self.assertEqual(b1.subtotal, 120)
        self.assertEqual(b2.subtotal, 120)

    def test_quit_frame_is_not_billed(self):
        start = self.now()
        f = start_frame(
            self.table, 'single',
            {'A': [{'name': 'Ali'}], 'B': [{'name': 'Bilal'}]}, now=start,
        )
        quit_frame(f, 'Left', now=start + timedelta(minutes=5))
        with self.assertRaises(PlayError):
            create_bill(self.day(), make_key(name='Bilal'))

    def test_saved_customer_bill(self):
        c = Customer.objects.create(name='Zeeshan')
        start = self.now()
        f = start_frame(
            self.table, 'single',
            {'A': [{'name': 'Ali'}], 'B': [{'customer': c}]}, now=start,
        )
        end_frame(f, 'B', now=start + timedelta(minutes=10))
        bill = create_bill(self.day(), make_key(customer=c))
        self.assertEqual(bill.customer, c)
        self.assertEqual(bill.name, 'Zeeshan')
        self.assertEqual(bill.subtotal, 120)

    def test_pending_list_shows_totals(self):
        self.single(loser='B')
        self.single(loser='B')
        self.single(loser='A')
        rows = {r['name']: r for r in people_with_unbilled(self.day())}
        self.assertEqual(rows['Bilal']['total'], 240)
        self.assertEqual(rows['Bilal']['count'], 2)
        self.assertEqual(rows['Ali']['total'], 120)
