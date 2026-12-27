import unittest

from src.nr_crash_free import crash_free_percent, month_bounds


class CrashFreePercentTests(unittest.TestCase):
    def test_MonthBounds_WhenNovember_ThenUsesDecemberFirstAsUntil(self):
        start, end = month_bounds(2026, 11)
        self.assertEqual(start, "2026-11-01")
        self.assertEqual(end, "2026-12-01")

    def test_CrashFreePercent_WhenNoCrashes_ThenReturnsHundred(self):
        self.assertEqual(crash_free_percent(100, 0), 100.0)

    def test_CrashFreePercent_WhenSomeUsersCrash_ThenReturnsRemainder(self):
        self.assertAlmostEqual(crash_free_percent(1000, 18), 98.2)


class LastFullMonthTests(unittest.TestCase):
    def test_ParseMonth_WhenAuto_ThenUsesPreviousCalendarMonth(self):
        from datetime import datetime, timedelta, timezone

        from cli import last_full_month

        now = datetime(2026, 12, 27, tzinfo=timezone(timedelta(hours=7)))
        self.assertEqual(last_full_month(now), (2026, 11))


if __name__ == "__main__":
    unittest.main()
