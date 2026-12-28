"""Forecasting models.

Each model takes the past values, how many steps to predict and the season length, and returns
the predictions. A model may only look at `history`, which is what keeps the backtest honest.
"""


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


MODELS = {
    "naive": naive,
    "seasonal-naive": seasonal_naive,
    "mean": mean,
    "moving-average": moving_average,
    "drift": drift,
}


def available(season):
    """Models worth comparing; without a season, seasonal-naive is just naive."""
    return {name: model for name, model in MODELS.items() if season > 1 or name != "seasonal-naive"}
