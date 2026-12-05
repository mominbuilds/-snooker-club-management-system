from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.customers.models import Customer
from apps.tables.models import PlayTable, Price

from .models import Frame
from .services import (
    PlayError, close_table, end_frame, get_open_day, quit_frame,
    start_frame, table_day_times,
)


def single_players(a='Ali', b='Bilal'):
    return {'A': [{'name': a}], 'B': [{'name': b}]}


def double_players():
    return {
        'A': [{'name': 'Ali'}, {'name': 'Asad'}],
        'B': [{'name': 'Bilal'}, {'name': 'Basit'}],
    }


class PlayServicesTests(TestCase):
    def setUp(self):
        self.table = PlayTable.objects.create(name='Table 1', sort_order=1)
        Price.objects.create(
            table=self.table, price_type='single_frame', amount=120
        )
        Price.objects.create(
            table=self.table, price_type='double_frame', amount=240
        )
        self.t0 = timezone.now()

    def test_start_opens_table_and_frame(self):
        frame = start_frame(
            self.table, 'single', single_players(), now=self.t0
        )
        self.assertEqual(frame.status, 'running')
        self.assertEqual(frame.players.count(), 2)
        self.assertIsNotNone(get_open_day(self.table))

    def test_second_frame_reuses_same_open_day(self):
        f1 = start_frame(self.table, 'single', single_players(), now=self.t0)
        end_frame(f1, 'B', now=self.t0 + timedelta(minutes=10))
        f2 = start_frame(
            self.table, 'single', single_players(),
            now=self.t0 + timedelta(minutes=11),
        )
        self.assertEqual(f1.table_day_id, f2.table_day_id)

    def test_only_one_running_frame_per_table(self):
        start_frame(self.table, 'single', single_players(), now=self.t0)
        with self.assertRaises(PlayError):
            start_frame(self.table, 'single', single_players(), now=self.t0)

    def test_single_needs_one_player_each_side(self):
        with self.assertRaises(PlayError):
            start_frame(self.table, 'single', double_players(), now=self.t0)

    def test_double_needs_two_players_each_side(self):
        with self.assertRaises(PlayError):
            start_frame(self.table, 'double', single_players(), now=self.t0)

    def test_player_needs_a_name(self):
        with self.assertRaises(PlayError):
            start_frame(
                self.table, 'single', single_players(a='  '), now=self.t0
            )

    def test_saved_customer_name_is_copied(self):
        c = Customer.objects.create(name='Zeeshan')
        players = {'A': [{'customer': c}], 'B': [{'name': 'Bilal'}]}
        frame = start_frame(self.table, 'single', players, now=self.t0)
        p = frame.players.get(side='A')
        self.assertEqual(p.name, 'Zeeshan')
        self.assertEqual(p.customer, c)

    def test_single_loser_pays_full_single_price_and_minutes(self):
        f = start_frame(self.table, 'single', single_players(), now=self.t0)
        end_frame(f, 'B', now=self.t0 + timedelta(minutes=23, seconds=50))
        f.refresh_from_db()
        self.assertEqual(f.minutes, 23)  # seconds ignored
        self.assertEqual(f.price_charged, 120)
        self.assertEqual(f.players.get(side='B').amount_charged, 120)
        self.assertEqual(f.players.get(side='A').amount_charged, 0)

    def test_double_losing_team_splits_price(self):
        f = start_frame(self.table, 'double', double_players(), now=self.t0)
        end_frame(f, 'B', now=self.t0 + timedelta(minutes=23))
        f.refresh_from_db()
        self.assertEqual(f.price_charged, 240)
        self.assertEqual(f.minutes, 23)
        losers = f.players.filter(side='B')
        self.assertEqual([p.amount_charged for p in losers], [120, 120])
        winners = f.players.filter(side='A')
        self.assertEqual([p.amount_charged for p in winners], [0, 0])

    def test_price_is_saved_at_that_moment(self):
        f = start_frame(self.table, 'single', single_players(), now=self.t0)
        end_frame(f, 'A', now=self.t0 + timedelta(minutes=5))
        Price.objects.create(
            table=self.table, price_type='single_frame', amount=200
        )
        f.refresh_from_db()
        self.assertEqual(f.price_charged, 120)

    def test_end_without_price_is_refused(self):
        other = PlayTable.objects.create(name='Table 2', sort_order=2)
        f = start_frame(other, 'single', single_players(), now=self.t0)
        with self.assertRaises(PlayError):
            end_frame(f, 'A', now=self.t0 + timedelta(minutes=5))
        f.refresh_from_db()
        self.assertEqual(f.status, 'running')

    def test_odd_double_price_is_refused(self):
        Price.objects.create(
            table=self.table, price_type='double_frame', amount=241
        )
        f = start_frame(self.table, 'double', double_players(), now=self.t0)
        with self.assertRaises(PlayError):
            end_frame(f, 'A', now=self.t0 + timedelta(minutes=5))

    def test_cannot_end_twice(self):
        f = start_frame(self.table, 'single', single_players(), now=self.t0)
        end_frame(f, 'A', now=self.t0 + timedelta(minutes=5))
        with self.assertRaises(PlayError):
            end_frame(f, 'A', now=self.t0 + timedelta(minutes=6))

    def test_must_select_who_lost(self):
        f = start_frame(self.table, 'single', single_players(), now=self.t0)
        with self.assertRaises(PlayError):
            end_frame(f, '', now=self.t0 + timedelta(minutes=5))

    def test_quit_needs_a_reason(self):
        f = start_frame(self.table, 'single', single_players(), now=self.t0)
        with self.assertRaises(PlayError):
            quit_frame(f, '   ', now=self.t0 + timedelta(minutes=5))
        f.refresh_from_db()
        self.assertEqual(f.status, 'running')

    def test_quit_charges_nothing_and_keeps_reason(self):
        f = start_frame(self.table, 'single', single_players(), now=self.t0)
        quit_frame(f, 'Player left', now=self.t0 + timedelta(minutes=7))
        f.refresh_from_db()
        self.assertEqual(f.status, 'quit')
        self.assertEqual(f.quit_reason, 'Player left')
        self.assertIsNone(f.price_charged)
        self.assertEqual(sum(p.amount_charged for p in f.players.all()), 0)

    def test_close_refused_while_frame_running(self):
        start_frame(self.table, 'single', single_players(), now=self.t0)
        with self.assertRaises(PlayError):
            close_table(self.table, now=self.t0 + timedelta(minutes=5))

    def test_close_refused_when_table_not_open(self):
        with self.assertRaises(PlayError):
            close_table(self.table, now=self.t0)

    def test_open_working_and_free_times(self):
        f1 = start_frame(self.table, 'single', single_players(), now=self.t0)
        end_frame(f1, 'A', now=self.t0 + timedelta(minutes=20))
        f2 = start_frame(
            self.table, 'single', single_players(),
            now=self.t0 + timedelta(minutes=30),
        )
        quit_frame(f2, 'Left', now=self.t0 + timedelta(minutes=40))
        day = close_table(self.table, now=self.t0 + timedelta(minutes=60))
        times = table_day_times(day)
        self.assertEqual(times['open_minutes'], 60)
        self.assertEqual(times['working_minutes'], 30)  # 20 + 10
        self.assertEqual(times['free_minutes'], 30)

    def test_new_day_after_close(self):
        f = start_frame(self.table, 'single', single_players(), now=self.t0)
        end_frame(f, 'A', now=self.t0 + timedelta(minutes=5))
        day1 = close_table(self.table, now=self.t0 + timedelta(minutes=10))
        f2 = start_frame(
            self.table, 'single', single_players(),
            now=self.t0 + timedelta(hours=1),
        )
        self.assertNotEqual(day1.id, f2.table_day_id)
