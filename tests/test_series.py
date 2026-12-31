import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from backcast.series import DataError, future, labels, load, spacing


def days(*numbers):
    return [datetime(2024, 1, number) for number in numbers]


class SpacingTests(unittest.TestCase):
    def test_fixed_steps(self):
        start = datetime(2024, 1, 1)
        for step, expected in [
            (timedelta(hours=1), ("hourly", 24)),
            (timedelta(days=1), ("daily", 7)),
            (timedelta(weeks=1), ("weekly", 52)),
            (timedelta(minutes=15), ("every 0:15:00", 1)),
        ]:
            self.assertEqual(spacing([start + step * n for n in range(40)]), expected)

    def test_calendar_steps(self):
        self.assertEqual(spacing([datetime(2024, m, 1) for m in range(1, 13)]), ("monthly", 12))
        self.assertEqual(spacing([datetime(2024, m, 15) for m in (1, 4, 7, 10)]), ("quarterly", 4))
        self.assertEqual(spacing([datetime(y, 1, 1) for y in range(2000, 2010)]), ("yearly", 1))
        self.assertEqual(spacing([datetime(2024, m, 1) for m in (1, 3, 5)]), ("every 2 months", 1))

    def test_month_ends_are_monthly(self):
        ends = [datetime(2024, 1, 31), datetime(2024, 2, 29), datetime(2024, 3, 31), datetime(2024, 4, 30)]
        self.assertEqual(spacing(ends), ("monthly", 12))

    def test_gap_is_reported_with_its_dates(self):
        with self.assertRaisesRegex(DataError, "2024-01-03 is followed by 2024-01-05, but the usual step is 1 day$"):
            spacing(days(1, 2, 3, 5, 6))

    def test_missing_month_is_reported(self):
        with self.assertRaisesRegex(DataError, "2024-02-01 is followed by 2024-04-01.*1 months"):
            spacing([datetime(2024, m, 1) for m in (1, 2, 4)])

    def test_duplicate_date(self):
        with self.assertRaisesRegex(DataError, "2024-01-02 appears more than once"):
            spacing(days(1, 2, 2, 3))


class FutureTests(unittest.TestCase):
    def assertFuture(self, dates, *expected):
        self.assertEqual(future(dates, len(expected)), list(expected))

    def test_fixed_steps(self):
        self.assertFuture(days(29, 30, 31), datetime(2024, 2, 1), datetime(2024, 2, 2))
        self.assertFuture([datetime(2024, 1, 1, h) for h in (21, 22, 23)], datetime(2024, 1, 2, 0))

    def test_labels_show_the_time_only_when_needed(self):
        midnight, noon = datetime(2024, 1, 1), datetime(2024, 1, 1, 12)
        self.assertEqual(labels([midnight]), ["2024-01-01"])
        self.assertEqual(labels([midnight, noon]), ["2024-01-01 00:00:00", "2024-01-01 12:00:00"])

    def test_months_cross_the_year(self):
        self.assertFuture([datetime(2024, m, 1) for m in (10, 11, 12)], datetime(2025, 1, 1), datetime(2025, 2, 1))
        self.assertFuture([datetime(2024, m, 15) for m in (3, 6, 9)], datetime(2024, 12, 15), datetime(2025, 3, 15))
        self.assertFuture([datetime(y, 7, 1) for y in (2022, 2023, 2024)], datetime(2025, 7, 1))

    def test_month_ends_stay_month_ends(self):
        ends = [datetime(2023, 11, 30), datetime(2023, 12, 31), datetime(2024, 1, 31)]
        self.assertFuture(ends, datetime(2024, 2, 29), datetime(2024, 3, 31), datetime(2024, 4, 30))

    def test_a_day_missing_from_a_short_month_is_moved_back(self):
        self.assertFuture([datetime(2024, m, 30) for m in (10, 11, 12)], datetime(2025, 1, 30), datetime(2025, 2, 28))

    def test_dates_past_the_last_year_are_an_error(self):
        for dates in ([datetime(9999, 12, 30), datetime(9999, 12, 31)],
                      [datetime(9999, 11, 15), datetime(9999, 12, 15)]):
            with self.subTest(dates), self.assertRaisesRegex(DataError, "past the year 9999"):
                future(dates, 1)


class LoadTests(unittest.TestCase):
    def load(self, text, encoding="utf-8", **options):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            path.write_text(text, encoding=encoding)
            return load(path, **options)

    def test_defaults_to_first_two_columns_and_sorts(self):
        series = self.load("day,sales\n2024-01-03,3\n2024-01-01,1\n\n2024-01-02,2.5\n", encoding="utf-8-sig")
        self.assertEqual((series.name, series.values, series.frequency), ("sales", [1, 2.5, 3], "daily"))

    def test_named_columns_and_delimiter(self):
        text = "id;amount;when\n1;5;2024-01\n2;6;2024-02\n3;7;2024-03\n"
        series = self.load(text, date_column="when", value_column="amount", delimiter=";")
        self.assertEqual((series.values, series.frequency), ([5, 6, 7], "monthly"))

    def test_bad_input_says_what_to_fix(self):
        good = "d,v\n2024-01-01,1\n2024-01-02,2\n"
        for text, message in [
            ("", "header needs"),
            (good, "at least 3 rows"),
            (good + "2024-01-03,\n", "line 4: '' is not a number"),
            (good + "2024-01-03,nan\n", "line 4: 'nan' is not a number"),
            (good + "03/01/2024,3\n", "line 4: '03/01/2024' is not an ISO date"),
            (good + "2024-01-03\n", "line 4: expected 2 columns, found 1"),
            (good + "2024-01-03T00:00+07:00,3\n", "time zone"),
        ]:
            with self.subTest(message), self.assertRaisesRegex(DataError, message):
                self.load(text)

    def test_unknown_column_lists_the_real_ones(self):
        with self.assertRaisesRegex(DataError, "no column named 'x'; found: d, v"):
            self.load("d,v\n", value_column="x")

    def test_missing_file_and_wrong_encoding(self):
        with self.assertRaisesRegex(DataError, "cannot read"):
            load("does-not-exist.csv")
        with self.assertRaisesRegex(DataError, "not UTF-8"):
            self.load("d,v\n2024-01-01,caf\u00e9\n", encoding="latin-1")


if __name__ == "__main__":
    unittest.main()
