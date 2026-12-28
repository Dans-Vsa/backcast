import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from backcast.__main__ import main

EXAMPLES = Path(__file__).parent.parent / "examples"


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(arg) for arg in args])
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_compare_daily_example(self):
        code, out, _ = run("compare", EXAMPLES / "daily_orders.csv")
        self.assertEqual(code, 0)
        self.assertIn("orders: 240 points, daily, 2025-01-01 to 2025-08-28", out)
        self.assertIn("season 7, horizon 7, folds 5", out)
        self.assertIn("best: seasonal-naive", out)

    def test_options_override_the_defaults(self):
        code, out, _ = run("compare", EXAMPLES / "monthly_power.csv", "--horizon", 6, "--folds", 3, "--season", 1)
        self.assertEqual(code, 0)
        self.assertIn("season 1, horizon 6, folds 3", out)
        self.assertNotIn("seasonal-naive", out)

    def test_errors_go_to_stderr_with_exit_code_1(self):
        code, out, err = run("compare", "missing.csv")
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("backcast: cannot read missing.csv"))

    def test_tab_separated_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.tsv"
            path.write_text("year\tv\n" + "".join(f"{2000 + n}-01\t{n}\n" for n in range(10)))
            code, out, _ = run("compare", path, "--delimiter", "tab")
        self.assertEqual(code, 0)
        self.assertIn("v: 10 points, yearly", out)

    def test_bad_option_values_are_rejected(self):
        for option, value in [("--horizon", "0"), ("--folds", "x"), ("--delimiter", "::"), ("--delimiter", "")]:
            with self.subTest(option), self.assertRaises(SystemExit) as caught:
                run("compare", EXAMPLES / "daily_orders.csv", option, value)
            self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
