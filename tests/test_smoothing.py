import unittest

from backcast.smoothing import _minimise, _run, predict


class SmoothingTests(unittest.TestCase):
    def assertClose(self, got, want):
        for a, b in zip(got, want, strict=True):
            self.assertAlmostEqual(a, b)

    def test_one_step_matches_the_textbook_formulas(self):
        # level = .5*(12-1) + .5*(10+2) = 11.5; trend = .5*(11.5-10) + .5*2 = 1.75;
        # offset = .5*(12-11.5) + .5*1 = .75
        total, level, trend, offsets = _run([12], (10, 2, [1, -1]), 0.5, 0.5, 0.5)
        self.assertEqual((total, level, trend, offsets), (1, 11.5, 1.75, [0.75, -1]))

    def test_exact_patterns_are_continued(self):
        self.assertClose(predict([5] * 8, 3), [5, 5, 5])
        self.assertClose(predict([3 * n for n in range(12)], 3, trended=True), [36, 39, 42])

    def test_season_continues_from_the_middle_of_a_cycle(self):
        series = [2 * n + [0, 5, -3, 1][n % 4] for n in range(20)]
        self.assertClose(predict(series[:14], 6, season=4, trended=True), series[14:])

    def test_smoothing_adapts_to_a_level_shift(self):
        self.assertAlmostEqual(predict([10] * 10 + [50] * 10, 1)[0], 50, places=1)

    def test_weights_stay_between_0_and_1(self):
        self.assertEqual(_minimise(lambda w: (w[0] - 3) ** 2 + (w[1] + 3) ** 2, 2), (1, 0))
        near = _minimise(lambda w: (w[0] - 0.42) ** 2, 1)[0]
        self.assertAlmostEqual(near, 0.42, delta=0.01)


if __name__ == "__main__":
    unittest.main()
