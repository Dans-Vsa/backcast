"""Forecasting models.

Each model takes the past values, how many steps to predict and the season length, and returns
the predictions. A model may only look at `history`, which is what keeps the backtest honest.
"""

from .smoothing import predict


def naive(history, horizon, season):
    """Repeat the last value."""
    return [history[-1]] * horizon


def seasonal_naive(history, horizon, season):
    """Repeat the last full season."""
    cycle = history[-season:]
    return [cycle[step % season] for step in range(horizon)]


def mean(history, horizon, season):
    """Predict the average of everything seen so far."""
    return [sum(history) / len(history)] * horizon


def moving_average(history, horizon, season):
    """Predict the average of the last season, or of the last 3 points without one."""
    window = history[-(season if season > 1 else 3):]
    return [sum(window) / len(window)] * horizon


def drift(history, horizon, season):
    """Continue the straight line from the first value to the last."""
    slope = (history[-1] - history[0]) / (len(history) - 1)
    return [history[-1] + slope * step for step in range(1, horizon + 1)]


def exp_smoothing(history, horizon, season):
    """Predict a weighted average that favours recent points."""
    return predict(history, horizon)


def holt(history, horizon, season):
    """Follow a level and a trend that adapt over time."""
    return predict(history, horizon, trended=True)


def holt_winters(history, horizon, season):
    """Follow a level, a trend and a seasonal pattern that adapt over time."""
    return predict(history, horizon, season, trended=True)


MODELS = {
    "naive": naive,
    "seasonal-naive": seasonal_naive,
    "mean": mean,
    "moving-average": moving_average,
    "drift": drift,
    "exp-smoothing": exp_smoothing,
    "holt": holt,
    "holt-winters": holt_winters,
}


def available(season, points):
    """Models that make sense for this season and this many training points."""
    unusable = set()
    if season == 1:
        unusable |= {"seasonal-naive", "holt-winters"}  # the same as naive and holt
    elif points < 2 * season:
        unusable.add("holt-winters")
    return {name: model for name, model in MODELS.items() if name not in unusable}
