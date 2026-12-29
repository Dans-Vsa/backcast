"""Rolling-origin evaluation: hide the end of a series, predict it, measure the error, repeat."""

import math
from dataclasses import dataclass

from .models import available
from .series import DataError

DEFAULT_FOLDS = 5


@dataclass(frozen=True)
class Score:
    model: str
    mae: float
    rmse: float
    mase: float | None  # None when the training data never changes, so there is nothing to scale by


def split(values, horizon, folds):
    """Yield (training, actual) pairs, oldest first. The test windows do not overlap."""
    for fold in range(folds, 0, -1):
        origin = len(values) - fold * horizon
        yield values[:origin], values[origin:origin + horizon]


def folds_that_fit(count, horizon, season):
    """How many folds leave the first one enough training data: a season plus one point."""
    return max(0, (count - _minimum_training(season)) // horizon)


def _minimum_training(season):
    return max(season + 1, 3)


def compare(values, horizon, season, folds=None):
    """Score every model on the same folds, lowest mean absolute error first."""
    possible = folds_that_fit(len(values), horizon, season)
    if possible < (folds or 1):
        needed = _minimum_training(season) + (folds or 1) * horizon
        raise DataError(
            f"{folds or 1} fold(s) of {horizon} steps with a season of {season} need {needed} points, "
            f"found {len(values)}; try a smaller --horizon, --folds or --season"
        )
    windows = list(split(values, horizon, folds or min(possible, DEFAULT_FOLDS)))
    scale = _seasonal_naive_error(windows[0][0], season)

    scores = []
    for name, model in available(season, len(windows[0][0])).items():
        errors = [
            predicted - actual
            for training, actuals in windows
            for predicted, actual in zip(model(training, horizon, season), actuals, strict=True)
        ]
        mae = sum(map(abs, errors)) / len(errors)
        rmse = math.sqrt(sum(error * error for error in errors) / len(errors))
        scores.append(Score(name, mae, rmse, mae / scale if scale else None))
    return len(windows), sorted(scores, key=lambda score: score.mae)


def _seasonal_naive_error(training, season):
    """Mean one-season-back error inside the first training window, the usual MASE scale."""
    pairs = list(zip(training, training[season:]))
    return sum(abs(after - before) for before, after in pairs) / len(pairs)
