import unittest

from src.nr_crash_free import (
    crash_free_percent,
    month_bounds,
    quarter_bounds,
    quarter_for_month,
    year_headers,
)


class CrashFreePercentTests(unittest.TestCase):
    def test_MonthBounds_WhenNovember_ThenUsesDecemberFirstAsUntil(self):
        start, end = month_bounds(2026, 11)
        self.assertEqual(start, "2026-11-01")
        self.assertEqual(end, "2026-12-01")

    def test_QuarterBounds_WhenQ4_ThenUsesOctoberThroughJanuary(self):
        start, end = quarter_bounds(2026, 4)
        self.assertEqual(start, "2026-10-01")
        self.assertEqual(end, "2027-01-01")

    def test_QuarterForMonth_WhenNovember_ThenReturnsQ4(self):
        self.assertEqual(quarter_for_month(11), 4)

    def test_YearHeaders_When2026_ThenInsertsQuarterAfterEachThirdMonth(self):
        headers = year_headers(2026)
        self.assertEqual(headers[0], "KPIs")
        self.assertEqual(headers[1], "January")
        self.assertEqual(headers[4], "Q1")
        self.assertEqual(headers[-2], "Q4")
        self.assertEqual(headers[-1], "Y2026 Value")

    def test_YearHeaders_When2027_ThenUsesY2027Value(self):
        headers = year_headers(2027)
        self.assertEqual(headers[1], "January")
        self.assertEqual(headers[-1], "Y2027 Value")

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

    def test_LastFullMonth_WhenJanuarySecond_ThenUsesPreviousDecember(self):
        from datetime import datetime, timedelta, timezone

        from cli import last_full_month

        now = datetime(2027, 1, 2, tzinfo=timezone(timedelta(hours=7)))
        self.assertEqual(last_full_month(now), (2026, 12))

    def test_LastFullMonth_WhenFebruarySecond_ThenUsesJanuary2027(self):
        from datetime import datetime, timedelta, timezone

        from cli import last_full_month

        now = datetime(2027, 2, 2, tzinfo=timezone(timedelta(hours=7)))
        self.assertEqual(last_full_month(now), (2027, 1))


if __name__ == "__main__":
    unittest.main()
