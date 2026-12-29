import unittest

from backcast.models import MODELS, available


class ModelTests(unittest.TestCase):
    def test_predictions(self):
        history = [2, 4, 6, 3, 5, 10]
        for name, expected in {
            "naive": [10, 10, 10, 10],
            "seasonal-naive": [3, 5, 10, 3],
            "mean": [5, 5, 5, 5],
            "moving-average": [6, 6, 6, 6],
            "drift": [11.6, 13.2, 14.8, 16.4],
        }.items():
            with self.subTest(name):
                for got, want in zip(MODELS[name](history, 4, 3), expected, strict=True):
                    self.assertAlmostEqual(got, want)

    def test_models_do_not_change_the_history(self):
        history = [1, 2, 3, 4]
        for model in MODELS.values():
            model(history, 3, 2)
        self.assertEqual(history, [1, 2, 3, 4])

    def test_moving_average_without_a_season_uses_three_points(self):
        self.assertEqual(MODELS["moving-average"]([100, 1, 2, 3], 1, 1), [2])

    def test_models_that_do_not_fit_the_data_are_left_out(self):
        self.assertEqual(MODELS.keys() - available(1, 100), {"seasonal-naive", "holt-winters"})
        self.assertEqual(MODELS.keys() - available(7, 13), {"holt-winters"})
        self.assertEqual(available(7, 14), MODELS)


if __name__ == "__main__":
    unittest.main()
