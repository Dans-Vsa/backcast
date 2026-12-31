import contextlib
import csv
import io
import os
import subprocess
import sys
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
        self.assertIn("best: holt-winters", out)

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

    def test_column_name_the_output_cannot_encode(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            path.write_text("d,\u58f2\u4e0a\n" + "".join(f"{2000 + n}-01,{n}\n" for n in range(10)), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "backcast", "compare", path], cwd=EXAMPLES.parent,
                env=os.environ | {"PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}, capture_output=True, text=True,
            )
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertTrue(result.stdout.startswith("\\u58f2\\u4e0a: 10 points"))

    def test_bad_option_values_are_rejected(self):
        for option, value in [("--horizon", "0"), ("--folds", "x"), ("--delimiter", "::"), ("--delimiter", ""),
                              ("--season", "-1")]:
            with self.subTest(option), self.assertRaises(SystemExit) as caught:
                run("compare", EXAMPLES / "daily_orders.csv", option, value)
            self.assertEqual(caught.exception.code, 2)

    def test_forecast_prints_csv_and_keeps_notes_on_stderr(self):
        code, out, err = run("forecast", EXAMPLES / "daily_orders.csv", "--horizon", 3, "--model", "naive")
        rows = list(csv.DictReader(io.StringIO(out)))
        self.assertEqual(code, 0)
        self.assertEqual([row["date"] for row in rows], ["2025-08-29", "2025-08-30", "2025-08-31"])
        self.assertTrue(all(float(row["low"]) < float(row["forecast"]) < float(row["high"]) for row in rows))
        self.assertIn("naive, 3 steps, 80% interval", err)

    def test_forecast_uses_the_backtest_winner(self):
        _, _, err = run("forecast", EXAMPLES / "monthly_power.csv")
        self.assertTrue(err.startswith("holt-winters, 12 steps"))

    def test_forecast_writes_a_file_but_never_over_its_input(self):
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / "in.csv", Path(folder) / "out.csv"
            text = "t,v\n" + "".join(f"2024-01-01 {hour:02}:00,{hour}\n" for hour in range(24))
            source.write_text(text)
            code, out, _ = run("forecast", source, "--season", 1, "--horizon", 2, "-o", output)
            self.assertEqual((code, out), (0, ""))
            self.assertEqual(output.read_text().splitlines()[:2], ["date,forecast,low,high", "2024-01-02 00:00:00,24,24,24"])
            code, _, err = run("forecast", source, "--season", 1, "-o", source)
            self.assertEqual((code, source.read_text()), (1, text))
            self.assertIn("is the input file", err)

    def test_forecast_problems_are_explained(self):
        daily = EXAMPLES / "daily_orders.csv"
        for options, message in [
            (["--season", 1, "--horizon", 5, "--model", "holt-winters"], "holt-winters cannot be used with a season of 1"),
            (["--horizon", 1, "--level", 95], "needs 19 backtest errors"),
            (["-o", EXAMPLES], "cannot write"),
        ]:
            with self.subTest(message):
                code, out, err = run("forecast", daily, *options)
                self.assertEqual((code, out), (1, ""))
                self.assertIn(message, err)

    def test_report_writes_a_page_but_never_over_its_input(self):
        daily = EXAMPLES / "daily_orders.csv"
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "out.html"
            code, out, _ = run("report", daily, "--model", "drift", "-o", output)
            self.assertEqual((code, out), (0, f"drift, 7 steps: wrote {output}\n"))
            self.assertIn("drift ranked 8 of 8", output.read_text(encoding="utf-8"))
        before = daily.read_bytes()
        code, _, err = run("report", daily, "-o", daily)
        self.assertEqual((code, daily.read_bytes()), (1, before))
        self.assertIn("is the input file", err)

    def test_compare_says_when_holt_winters_is_skipped(self):
        monthly = EXAMPLES / "monthly_power.csv"
        self.assertNotIn("skipped", run("compare", monthly)[1])
        self.assertIn("skipped: holt-winters", run("compare", monthly, "--horizon", 13, "--folds", 6)[1])


if __name__ == "__main__":
    unittest.main()
