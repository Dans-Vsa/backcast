# backcast

Find out which forecasting model works best on your own time series.

Give backcast a CSV file with dates and numbers. It hides the end of the series, asks several
simple models to predict it, measures how wrong each one was, and repeats that at several points in
the past. You get a ranked table, so you know which model to trust before you forecast anything.

## Features

- [x] Load a CSV and detect hourly, daily, weekly, monthly, quarterly or yearly spacing
- [x] Clear errors for gaps, duplicate dates and bad values, with the line or date to fix
- [x] Five baseline models: naive, seasonal naive, mean, moving average, drift
- [x] Rolling-origin backtest with MAE, RMSE and MASE
- [ ] Exponential smoothing models (Holt-Winters)
- [ ] `forecast` command: write predictions with intervals to CSV
- [ ] HTML report with charts
- [ ] CI and the 1.0.0 release

## Tech stack

Python 3.11+, standard library only (`csv`, `datetime`, `argparse`, `unittest`).

## Setup

```powershell
git clone https://github.com/Dans-Vsa/backcast.git
cd backcast
python -m venv .venv
.\.venv\Scripts\pip.exe install -e .
```

On Linux or macOS use `.venv/bin/` instead of `.\.venv\Scripts\`.

## Usage

```powershell
.\.venv\Scripts\backcast.exe compare examples\daily_orders.csv
```

```text
orders: 240 points, daily, 2025-01-01 to 2025-08-28
season 7, horizon 7, folds 5

model                    MAE        RMSE    MASE
seasonal-naive         6.914       8.806    1.03
moving-average         13.67       16.53    2.03
mean                   15.09       20.33    2.24
naive                  15.43       19.75    2.29
drift                   15.5       19.72    2.30

best: seasonal-naive - Repeat the last full season.
```

| Option | Meaning | Default |
| --- | --- | --- |
| `--date COLUMN` | Column with the dates | first column |
| `--value COLUMN` | Column with the numbers | second column |
| `--delimiter` | Column separator, or the word `tab` | `,` |
| `--horizon N` | How many steps ahead to predict | one season |
| `--folds N` | How many times to repeat the test | up to 5, as the data allows |
| `--season N` | Points per repeating cycle | from the date spacing |

The default season is 24 for hourly data, 7 for daily, 52 for weekly, 12 for monthly, 4 for quarterly
and 1 (no season) for anything else.

### Input format

A UTF-8 CSV with a header row. Dates are ISO dates such as `2024-03-31`, `2024-03-31 14:00` or
`2024-03`. Rows may be in any order, but the dates must be evenly spaced: backcast reports a gap
instead of guessing a value for it. Write numbers without thousands separators.

## How the backtest works

With a horizon of 7 and 5 folds, the last 35 points become five test windows of 7. For each window a
model sees only the points before it. Errors from all windows are pooled.

- **MAE**: the average size of the error, in the units of your data. The table is sorted by it.
- **RMSE**: like MAE, but large misses count for more.
- **MASE**: MAE divided by the average error of repeating the previous season, one season back, inside
  the first training window. Use it to compare series with different units. It shows `n/a` when that
  error is zero.

A good score in the past is evidence, not a promise: no model here knows about holidays, promotions or
other outside events.

## Example data

The files in `examples/` are made up. `python examples/make_examples.py` regenerates them from a fixed
seed.

## Tests

```powershell
python -m unittest
```

## Project structure

```text
backcast/
  series.py      CSV loading, date spacing, input errors
  models.py      forecasting models
  backtest.py    rolling-origin folds and scores
  __main__.py    command line interface
examples/        made-up data and the script that writes it
tests/           unit tests
```

## License

MIT
