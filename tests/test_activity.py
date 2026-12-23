from datetime import datetime, timedelta, timezone
from unittest import TestCase

from modules.activity import monthly
from modules.activity_sessions import Commit, bridges, effort_minutes, title_items, title_minutes


class ActivityTests(TestCase):
    months = [datetime(2026, i, 1, tzinfo=timezone.utc) for i in range(1, 13)]
    first = Commit(months[0], False, "example", 841, 19, 3)

    def test_title_items(self):
        self.assertEqual(title_items("Fix plugins (Go, TS), registration, callbacks"), 3)
        self.assertEqual(title_items("Raise limit to 1,000"), 1)
        self.assertEqual(title_items("Docs, , tests, "), 2)

    def test_size_limits_title_credit(self):
        for lines, expected in [(0, 30), (39, 30), (40, 60), (60, 90), (2111, 90)]:
            self.assertEqual(title_minutes(self.first._replace(lines=lines)), expected)
        self.assertEqual(title_minutes(self.first._replace(files=None)), 30)
        self.assertEqual(title_minutes(self.first._replace(items=1)), 30)
        self.assertEqual(title_minutes(self.first._replace(items=13)), 360)

    def test_size_safeguards(self):
        for lines, files in [(400, 40), (6000, 1), (6000, None), (6000, 151), (20001, 50)]:
            self.assertEqual(effort_minutes(self.first._replace(lines=lines, files=files, items=1)), 30)
        self.assertEqual(effort_minutes(self.first._replace(root=True, lines=6000, items=1)), 30)

    def test_large_session_across_midnight(self):
        start = self.months[0] + timedelta(hours=22, minutes=41)
        dates = [Commit(start, False, "example", 6750, 108, 5),
                 Commit(start + timedelta(minutes=59), False, "example", 1322, 12),
                 Commit(start + timedelta(minutes=215), False, "example", 5753, 36)]
        self.assertEqual(effort_minutes(dates[0]), 240)
        self.assertEqual(bridges(dates, 90), {2})
        self.assertAlmostEqual(monthly(dates, self.months, 90)[0][0], 4 + 215 / 60)

    def test_only_session_starts_get_credit(self):
        second = self.first._replace(date=self.first.date + timedelta(minutes=10), items=4)
        third = self.first._replace(date=second.date + timedelta(hours=8), private=True,
                                    lines=6750, files=108, items=5)
        dates = [self.first, second, third]
        public, private = monthly(dates, self.months, 90)
        self.assertAlmostEqual(public[0], 1.5 + 10 / 60)
        self.assertEqual(private[0], 4)
        self.assertEqual(monthly(dates, self.months, 90, infer=False)[1][0], 0.5)

    def test_title_bridges_without_calibration(self):
        second = self.first._replace(date=self.first.date + timedelta(minutes=113), lines=200)
        self.assertEqual(bridges([self.first, second], 90), {1})
        self.assertAlmostEqual(monthly([self.first, second], self.months, 90)[0][0], 1.5 + 113 / 60)
        self.assertFalse(bridges([self.first, second._replace(lines=12)], 90))
        self.assertFalse(bridges([self.first, second._replace(items=1)], 90))
        boundary = second._replace(date=self.first.date + timedelta(minutes=180))
        self.assertFalse(bridges([self.first, boundary], 90))
