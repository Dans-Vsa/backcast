import json
import re
import unittest
from datetime import datetime, timedelta

from backcast.backtest import Forecast, compare, margin
from backcast.models import MODELS
from backcast.report import decimals, render, ticks
from backcast.series import Series, future


def page(values, name="sales", horizon=2, season=1, folds=3, model="naive"):
    dates = [datetime(2024, 1, 1) + timedelta(days=n) for n in range(len(values))]
    folds, scores = compare(values, horizon, season, folds)
    score = next(score for score in scores if score.model == model)
    forecast = Forecast(score, 50, margin(score.errors, 50), future(dates, horizon),
                        MODELS[model](values, horizon, season))
    return render(Series(name, dates, values, "daily", season), season, horizon, folds, scores, forecast)


def points(html):
    return json.loads(re.search(r'id="points">(.*?)</script>', html).group(1))


class ReportTests(unittest.TestCase):
    def test_points_hold_history_test_rounds_and_forecast(self):
        shown = points(page([float(n) for n in range(10)]))
        self.assertEqual(len(shown), 12)
        self.assertEqual(shown[3], ["2024-01-04", [["actual", "3.00"]]])
        # The first round starts at the fifth point; naive repeats the value before it.
        self.assertEqual(shown[5], ["2024-01-06", [["actual", "5.00"], ["predicted", "3.00"]]])
        # Naive is off by 1 and 2 in turn, so the 50% margin is 2.
        self.assertEqual(shown[11], ["2024-01-12", [["predicted", "9.00"], ["50% interval", "7.00 to 11.00"]]])

    def test_text_from_the_file_is_escaped(self):
        html = page([float(n) for n in range(10)], name="</title><script>alert(1)</script>$name")
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;$name", html)

    def test_page_loads_nothing_from_elsewhere(self):
        self.assertNotRegex(page([float(n) for n in range(10)]), r"https?://|src=|<link|@import")

    def test_long_history_is_cut_to_the_recent_part(self):
        html = page([float(n % 9) for n in range(500)])
        self.assertEqual(len(points(html)), 62)
        self.assertIn("The last 60 of 500 points", html)

    def test_flat_series_and_single_steps_still_draw(self):
        for value in (0.0, 5.0, -1e9):
            with self.subTest(value):
                html = page([value] * 8, horizon=1)
                self.assertNotIn("nan", html)
                self.assertIn("naive had the lowest error in 3 of 3 rounds", html)

    def test_ticks_are_round_and_enclose_the_data(self):
        self.assertEqual(ticks(123, 187), [120, 140, 160, 180, 200])
        self.assertEqual(ticks(0, 1), [0, 0.25, 0.5, 0.75, 1])
        for low, high in [(-3, 4), (5, 5), (0, 0), (1e-7, 3e-7), (-2e9, 1e12)]:
            with self.subTest((low, high)):
                axis = ticks(low, high)
                self.assertTrue(axis[0] <= low and axis[-1] >= high)
                self.assertLessEqual(len(axis), 7)

    def test_decimals_give_four_significant_digits(self):
        self.assertEqual([decimals([n]) for n in (0, 5.7, 162.1, 98765, 0.012)], [0, 3, 1, 0, 5])


if __name__ == "__main__":
    unittest.main()
