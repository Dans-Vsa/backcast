"""Command line interface."""

import argparse
import sys

from . import __version__
from .backtest import compare
from .models import MODELS
from .series import DataError, load


def positive(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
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

    command = commands.add_parser("compare", help="backtest every model and rank them")
    command.add_argument("file", help="CSV file with a header row")
    command.add_argument("--date", metavar="COLUMN", help="date column (default: the first)")
    command.add_argument("--value", metavar="COLUMN", help="value column (default: the second)")
    command.add_argument("--delimiter", type=separator, default=",", help="column separator, or tab (default: a comma)")
    command.add_argument("--horizon", type=positive, metavar="N", help="steps to predict (default: one season)")
    command.add_argument("--folds", type=positive, metavar="N", help="backtest rounds (default: up to 5)")
    command.add_argument("--season", type=positive, metavar="N", help="points per cycle (default: from the dates)")
    command.set_defaults(run=run_compare)
    return parser


def run_compare(args):
    series = load(args.file, args.date, args.value, args.delimiter)
    season = args.season or series.season
    horizon = args.horizon or season
    folds, scores = compare(series.values, horizon, season, args.folds)

    print(f"{series.name}: {len(series.values)} points, {series.frequency}, "
          f"{series.dates[0]:%Y-%m-%d} to {series.dates[-1]:%Y-%m-%d}")
    print(f"season {season}, horizon {horizon}, folds {folds}\n")
    print(f"{'model':<16}{'MAE':>12}{'RMSE':>12}{'MASE':>8}")
    for score in scores:
        mase = "n/a" if score.mase is None else f"{score.mase:.2f}"
        print(f"{score.model:<16}{score.mae:>12.4g}{score.rmse:>12.4g}{mase:>8}")
    best = scores[0].model
    print(f"\nbest: {best} - {MODELS[best].__doc__}")


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.run(args)
    except DataError as error:
        print(f"backcast: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
