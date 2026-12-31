"""Command line interface."""

import argparse
import csv
import io
import os
import sys

from . import __version__
from .backtest import Forecast, compare, margin
from .models import MODELS
from .report import render
from .series import DataError, future, labels, load


def positive(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def percentage(text):
    value = int(text)
    if not 1 <= value <= 99:
        raise argparse.ArgumentTypeError("must be from 1 to 99")
    return value


def separator(text):
    text = "\t" if text == "tab" else text
    if len(text) != 1 or text in '"\r\n':
        raise argparse.ArgumentTypeError("must be a single character, or the word tab")
    return text


def build_parser():
    parser = argparse.ArgumentParser(
        prog="backcast", description="Find out which forecasting model works best on your time series."
    )
    parser.add_argument("--version", action="version", version=f"backcast {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    data = argparse.ArgumentParser(add_help=False)
    data.add_argument("file", help="CSV file with a header row")
    data.add_argument("--date", metavar="COLUMN", help="date column (default: the first)")
    data.add_argument("--value", metavar="COLUMN", help="value column (default: the second)")
    data.add_argument("--delimiter", type=separator, default=",", help="column separator, or tab (default: a comma)")
    data.add_argument("--horizon", type=positive, metavar="N", help="steps to predict (default: one season)")
    data.add_argument("--folds", type=positive, metavar="N", help="backtest rounds (default: up to 5)")
    data.add_argument("--season", type=positive, metavar="N", help="points per cycle (default: from the dates)")

    command = commands.add_parser("compare", parents=[data], help="backtest every model and rank them")
    command.set_defaults(run=run_compare)

    model = argparse.ArgumentParser(add_help=False)
    model.add_argument("--model", choices=MODELS, help="model to use (default: the backtest winner)")
    model.add_argument("--level", type=percentage, default=80, metavar="PERCENT",
                       help="how much of the time the interval should hold (default: 80)")

    command = commands.add_parser("forecast", parents=[data, model],
                                  help="predict the next dates and write them as CSV")
    command.add_argument("-o", "--output", metavar="FILE", help="CSV file to write (default: print it)")
    command.set_defaults(run=run_forecast)

    command = commands.add_parser("report", parents=[data, model],
                                  help="write the forecast, ranking and errors as an HTML page")
    command.add_argument("-o", "--output", metavar="FILE", required=True, help="HTML file to write")
    command.set_defaults(run=run_report)
    return parser


def backtest(args):
    series = load(args.file, args.date, args.value, args.delimiter)
    season = args.season or series.season
    horizon = args.horizon or season
    folds, scores = compare(series.values, horizon, season, args.folds)
    return series, season, horizon, folds, scores


def run_compare(args):
    series, season, horizon, folds, scores = backtest(args)
    print(f"{series.name}: {len(series.values)} points, {series.frequency}, "
          f"{series.dates[0]:%Y-%m-%d} to {series.dates[-1]:%Y-%m-%d}")
    print(f"season {season}, horizon {horizon}, folds {folds}\n")
    print(f"{'model':<16}{'MAE':>12}{'RMSE':>12}{'MASE':>8}")
    for score in scores:
        mase = "n/a" if score.mase is None else f"{score.mase:.2f}"
        print(f"{score.model:<16}{score.mae:>12.4g}{score.rmse:>12.4g}{mase:>8}")
    best = scores[0].model
    print(f"\nbest: {best} - {MODELS[best].__doc__}")
    if season > 1 and all(score.model != "holt-winters" for score in scores):
        print("skipped: holt-winters, it needs two seasons of data before the first fold (try fewer --folds)")


def predict(args, series, season, horizon, scores):
    chosen = next((score for score in scores if args.model in (None, score.model)), None)
    if chosen is None:
        raise DataError(f"{args.model} cannot be used with a season of {season} and this much data")
    return Forecast(
        score=chosen,
        level=args.level,
        margin=margin(chosen.errors, args.level),
        dates=future(series.dates, horizon),
        values=MODELS[chosen.model](series.values, horizon, season),
    )


def run_forecast(args):
    series, season, horizon, _, scores = backtest(args)
    result = predict(args, series, season, horizon, scores)
    spread = result.margin
    rows = [("date", "forecast", "low", "high")]
    for date, value in zip(labels(result.dates), result.values, strict=True):
        rows.append((date, *(f"{number:.10g}" for number in (value, value - spread, value + spread))))
    text = io.StringIO()
    csv.writer(text, lineterminator="\n").writerows(rows)
    if args.output is None:
        sys.stdout.write(text.getvalue())
    else:
        write(text.getvalue(), args.output, args.file)

    print(f"{result.score.model}, {horizon} steps, {args.level}% interval of +/- {spread:.4g} "
          f"from {len(result.score.errors)} backtest errors", file=sys.stderr)


def run_report(args):
    series, season, horizon, folds, scores = backtest(args)
    result = predict(args, series, season, horizon, scores)
    write(render(series, season, horizon, folds, scores, result), args.output, args.file)
    print(f"{result.score.model}, {horizon} steps: wrote {args.output}")


def write(text, output, source):
    try:
        if os.path.exists(output) and os.path.samefile(output, source):
            raise DataError("--output is the input file; choose another name")
        with open(output, "w", newline="", encoding="utf-8") as file:
            file.write(text)
    except OSError as error:
        raise DataError(f"cannot write {output}: {error.strerror}") from error


def main(argv=None):
    if isinstance(sys.stdout, io.TextIOWrapper):
        # A Windows pipe may not be able to encode a column name; escape it, as stderr does.
        sys.stdout.reconfigure(errors="backslashreplace")
    args = build_parser().parse_args(argv)
    try:
        args.run(args)
    except DataError as error:
        print(f"backcast: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
