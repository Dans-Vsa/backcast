"""Exponential smoothing with an additive trend and season.

The state is a level, a trend and one offset per position in the season. After each point the
state moves towards what was observed; the weights (0 to 1) say how far. They are chosen to make
the one-step-ahead errors inside the history as small as possible.
"""

from itertools import product

STARTS = (0.05, 0.3, 0.7)
FINEST_STEP = 0.01


def predict(history, horizon, season=1, trended=False):
    """Fit the weights and forecast. A season above 1 needs two full seasons of history."""
    start = _start(history, season, trended)
    count = 1 + trended + (season > 1)

    def run(free):
        alpha = free[0]
        beta = free[1] if trended else 0
        gamma = free[-1] if season > 1 else 0
        return _run(history, start, alpha, beta, gamma)

    weights = _minimise(lambda free: run(free)[0], count)
    _, level, trend, offsets = run(weights)
    return [
        level + trend * step + offsets[(len(history) + step - 1) % season]
        for step in range(1, horizon + 1)
    ]


def _start(history, season, trended):
    """Estimate the state just before the first point from the first two blocks of data."""
    size = season if season > 1 else min(5, len(history) // 2)
    first = sum(history[:size]) / size
    second = sum(history[size:2 * size]) / size
    trend = (second - first) / size if trended else 0.0
    level = first - trend * (size + 1) / 2
    if season == 1:
        return level, trend, [0.0]
    offsets = [
        (history[i] + history[i + season]) / 2 - level - trend * (i + 1 + season / 2)
        for i in range(season)
    ]
    return level, trend, offsets


def _run(history, start, alpha, beta, gamma):
    """Pass over the history once; return the squared one-step error and the final state."""
    level, trend, offsets = start
    offsets = offsets.copy()
    season = len(offsets)
    total = 0.0
    for i, value in enumerate(history):
        error = value - (level + trend + offsets[i % season])
        total += error * error
        level += trend + alpha * error
        trend += alpha * beta * error
        offsets[i % season] += gamma * (1 - alpha) * error
    return total, level, trend, offsets


def _minimise(cost, count):
    """Coarse grid, then a pattern search from its best point. All weights stay within 0 to 1."""
    best = min(product(STARTS, repeat=count), key=cost)
    lowest = cost(best)
    step = 0.16
    while step >= FINEST_STEP:
        improved = False
        for i, change in product(range(count), (step, -step)):
            moved = min(1.0, max(0.0, best[i] + change))
            candidate = (*best[:i], moved, *best[i + 1:])
            value = cost(candidate)
            if value < lowest:
                best, lowest, improved = candidate, value, True
        if not improved:
            step /= 2
    return best
