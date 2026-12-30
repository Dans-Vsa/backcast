import unittest

from backcast.backtest import Score, compare, fold_errors, margin, split
from backcast.series import DataError


class BacktestTests(unittest.TestCase):
    def test_split_never_trains_on_the_test_window(self):
        self.assertEqual(
            list(split([0, 1, 2, 3, 4, 5, 6], horizon=2, folds=2)),
            [([0, 1, 2], [3, 4]), ([0, 1, 2, 3, 4], [5, 6])],
        )

    def test_scores_match_a_hand_calculation(self):
        # Folds: [1,2,4] -> 8 and [1,2,4,8] -> 16. Naive errors are 4 and 8; the scale is (1+2)/2.
        folds, scores = compare([1, 2, 4, 8, 16], horizon=1, season=1, folds=2)
        naive = next(score for score in scores if score.model == "naive")
        self.assertEqual(folds, 2)
        self.assertEqual(naive.mae, 6)
        self.assertAlmostEqual(naive.rmse, 40 ** 0.5)
        self.assertEqual(naive.mase, 4)

    def test_the_right_model_wins(self):
        _, scores = compare([1, 5, 9, 2] * 10, horizon=4, season=4)
        self.assertEqual((scores[0].model, scores[0].mae), ("seasonal-naive", 0))
        _, scores = compare([3 * n for n in range(40)], horizon=4, season=4)
        self.assertEqual(scores[0].model, "drift")

    def test_constant_series_has_no_mase(self):
        _, scores = compare([5] * 20, horizon=2, season=1)
        self.assertTrue(all(score.mae == 0 and score.mase is None for score in scores))

    def test_default_folds_shrink_to_fit(self):
        self.assertEqual(compare(list(range(100)), 7, 7)[0], 5)
        self.assertEqual(compare(list(range(22)), 7, 7)[0], 2)

    def test_too_little_data(self):
        with self.assertRaisesRegex(DataError, "need 15 points, found 14"):
            compare(list(range(14)), horizon=7, season=7)
        with self.assertRaisesRegex(DataError, "3 fold.* need 29 points, found 22"):
            compare(list(range(22)), horizon=7, season=7, folds=3)
        self.assertEqual(compare(list(range(15)), horizon=7, season=7)[0], 1)

    def test_fold_errors_are_averaged_per_fold(self):
        score = Score("naive", 0, 0, None, [1.0, -3.0, 0.0, 5.0])
        self.assertEqual(fold_errors(score, 2), [2.0, 2.5])

    def test_margin_is_a_quantile_of_the_error_sizes(self):
        errors = [-1, 2, -3, 4, -5, 6, -7, 8, -9]
        self.assertEqual(margin(errors, 50), 5)
        self.assertEqual(margin(errors, 90), 9)

    def test_margin_needs_enough_errors(self):
        self.assertEqual(margin([1] * 19, 95), 1)
        with self.assertRaisesRegex(DataError, "95% interval needs 19 backtest errors.*found 18"):
            margin([1] * 18, 95)


if __name__ == "__main__":
    unittest.main()
