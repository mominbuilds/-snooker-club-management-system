from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.tables.models import PlayTable, Price

from .services import PlayError, quit_frame, start_frame
from .special import end_century, end_hourly, start_century, start_hourly


def people(*names):
    return [{'name': n} for n in names]


class SpecialTests(TestCase):
    def setUp(self):
        self.table = PlayTable.objects.create(name='Table 1', sort_order=1)
        self.room = PlayTable.objects.create(
            name='Private Room', kind='private_room', sort_order=7
        )
        Price.objects.create(
            table=self.table, price_type='century_per_minute', amount=10
        )
        Price.objects.create(
            table=self.table, price_type='single_frame', amount=120
        )
        Price.objects.create(
            table=self.room, price_type='century_per_minute', amount=20
        )
        Price.objects.create(
            table=self.room, price_type='per_hour', amount=1200
        )
        self.t0 = timezone.now()

    def hourly_amount(self, minutes):
        f = start_hourly(self.room, {'name': 'Ali'}, now=self.t0)
        end_hourly(f, now=self.t0 + timedelta(minutes=minutes))
        f.refresh_from_db()
        return f.price_charged

    def test_century_on_normal_table(self):
        f = start_century(self.table, people('Ali', 'Bilal'), now=self.t0)
        self.assertEqual(f.status, 'running')
        self.assertEqual(f.players.count(), 2)

    def test_century_needs_two_players(self):
        with self.assertRaises(PlayError):
            start_century(self.table, people('Ali'), now=self.t0)

    def test_century_blocks_other_frame_on_table(self):
        start_century(self.table, people('Ali', 'Bilal'), now=self.t0)
        with self.assertRaises(PlayError):
            start_frame(
                self.table, 'single',
                {'A': [{'name': 'X'}], 'B': [{'name': 'Y'}]}, now=self.t0,
            )

    def test_century_loser_pays_whole_amount(self):
        f = start_century(
            self.table, people('Ali', 'Bilal', 'Asad'), now=self.t0
        )
        loser = f.players.get(name='Bilal')
        end_century(f, loser.pk, now=self.t0 + timedelta(minutes=23))
        f.refresh_from_db()
        loser.refresh_from_db()
        self.assertEqual(f.status, 'completed')
        self.assertEqual(f.minutes, 23)
        self.assertEqual(f.rate_charged, 10)
        self.assertEqual(f.price_charged, 230)
        self.assertEqual(loser.amount_charged, 230)
        self.assertTrue(loser.is_payer)
        others = f.players.exclude(pk=loser.pk)
        self.assertEqual(sum(p.amount_charged for p in others), 0)

    def test_century_seconds_ignored(self):
        f = start_century(self.table, people('Ali', 'Bilal'), now=self.t0)
        loser = f.players.get(name='Ali')
        end_century(
            f, loser.pk, now=self.t0 + timedelta(minutes=12, seconds=59)
        )
        f.refresh_from_db()
        self.assertEqual(f.minutes, 12)
        self.assertEqual(f.price_charged, 120)

    def test_century_loser_must_be_in_frame(self):
        f = start_century(self.table, people('Ali', 'Bilal'), now=self.t0)
        with self.assertRaises(PlayError):
            end_century(f, 999999, now=self.t0 + timedelta(minutes=5))
        with self.assertRaises(PlayError):
            end_century(f, '', now=self.t0 + timedelta(minutes=5))

    def test_century_without_price_refused_at_start(self):
        other = PlayTable.objects.create(name='Table 2', sort_order=2)
        with self.assertRaises(PlayError):
            start_century(other, people('Ali', 'Bilal'), now=self.t0)

    def test_century_in_private_room_uses_room_price(self):
        f = start_century(self.room, people('Ali', 'Bilal'), now=self.t0)
        loser = f.players.get(name='Ali')
        end_century(f, loser.pk, now=self.t0 + timedelta(minutes=10))
        f.refresh_from_db()
        self.assertEqual(f.price_charged, 200)

    def test_century_cannot_end_twice(self):
        f = start_century(self.table, people('Ali', 'Bilal'), now=self.t0)
        loser = f.players.get(name='Ali')
        end_century(f, loser.pk, now=self.t0 + timedelta(minutes=5))
        with self.assertRaises(PlayError):
            end_century(f, loser.pk, now=self.t0 + timedelta(minutes=6))

    def test_end_century_on_a_single_frame_refused(self):
        f = start_frame(
            self.table, 'single',
            {'A': [{'name': 'X'}], 'B': [{'name': 'Y'}]}, now=self.t0,
        )
        pid = f.players.first().pk
        with self.assertRaises(PlayError):
            end_century(f, pid, now=self.t0 + timedelta(minutes=5))

    def test_hourly_only_in_private_room(self):
        with self.assertRaises(PlayError):
            start_hourly(self.table, {'name': 'Ali'}, now=self.t0)

    def test_hourly_one_hour(self):
        self.assertEqual(self.hourly_amount(60), 1200)

    def test_hourly_rounds_up_to_next_half_hour(self):
        self.assertEqual(self.hourly_amount(61), 1800)
        self.assertEqual(self.hourly_amount(31), 1200)

    def test_hourly_exact_half_hour(self):
        self.assertEqual(self.hourly_amount(30), 600)

    def test_hourly_minimum_is_one_half_hour(self):
        self.assertEqual(self.hourly_amount(1), 600)

    def test_hourly_without_rate_refused(self):
        room2 = PlayTable.objects.create(
            name='Room 2', kind='private_room', sort_order=8
        )
        with self.assertRaises(PlayError):
            start_hourly(room2, {'name': 'Ali'}, now=self.t0)

    def test_hourly_odd_rate_refused(self):
        Price.objects.create(
            table=self.room, price_type='per_hour', amount=1201
        )
        with self.assertRaises(PlayError):
            start_hourly(self.room, {'name': 'Ali'}, now=self.t0)

    def test_hourly_needs_a_name(self):
        with self.assertRaises(PlayError):
            start_hourly(self.room, {'name': '  '}, now=self.t0)

    def test_hourly_can_be_quit_with_no_charge(self):
        f = start_hourly(self.room, {'name': 'Ali'}, now=self.t0)
        quit_frame(f, 'Left early', now=self.t0 + timedelta(minutes=10))
        f.refresh_from_db()
        self.assertEqual(f.status, 'quit')
        self.assertEqual(sum(p.amount_charged for p in f.players.all()), 0)
