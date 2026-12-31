# backcast

[![CI](https://github.com/Dans-Vsa/backcast/actions/workflows/ci.yml/badge.svg)](https://github.com/Dans-Vsa/backcast/actions/workflows/ci.yml)

Find out which forecasting model works best on your own time series.

Give backcast a CSV file with dates and numbers. It hides the end of the series, asks several
simple models to predict it, measures how wrong each one was, and repeats that at several points in
the past. You get a ranked table, so you know which model to trust before you forecast anything.

## Features

- [x] Load a CSV and detect hourly, daily, weekly, monthly, quarterly or yearly spacing
- [x] Clear errors for gaps, duplicate dates and bad values, with the line or date to fix
- [x] Five baseline models: naive, seasonal naive, mean, moving average, drift
- [x] Rolling-origin backtest with MAE, RMSE and MASE
- [x] Exponential smoothing: simple, Holt (trend) and Holt-Winters (trend and season), with fitted weights
- [x] `forecast` command: write predictions with intervals to CSV
- [x] `report` command: one HTML page with a chart, the ranking and the error of every test round
- [x] Tests on Linux and Windows for every push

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

### Compare the models

```powershell
.\.venv\Scripts\backcast.exe compare examples\daily_orders.csv
```

```text
orders: 240 points, daily, 2025-01-01 to 2025-08-28
season 7, horizon 7, folds 5

model                    MAE        RMSE    MASE
holt-winters           5.701       6.952    0.85
seasonal-naive         6.914       8.806    1.03
holt                   13.25       16.63    1.97
exp-smoothing          13.51       16.75    2.00
moving-average         13.67       16.53    2.03
mean                   15.09       20.33    2.24
naive                  15.43       19.75    2.29
drift                   15.5       19.72    2.30

best: holt-winters - Follow a level, a trend and a seasonal pattern that adapt over time.
```

### Forecast the next dates

```powershell
.\.venv\Scripts\backcast.exe forecast examples\daily_orders.csv --output forecast.csv
```

This runs the same backtest, takes the winner and writes one row per future date. An existing output
file is replaced, but the input file never is:

```text
date,forecast,low,high
2025-08-29,162.0897725,154.0647166,170.1148283
2025-08-30,178.739557,170.7145011,186.7646128
...
```

Without `--output` the CSV is printed. In Windows PowerShell prefer `--output` over `>`, which writes
UTF-16. Dates given as `2024-03` come back as the first day of the month.

### Write a report

```powershell
.\.venv\Scripts\backcast.exe report examples\daily_orders.csv --output report.html
```

![Report for the daily orders example](docs/report.png)

The page shows the forecast next to what the same model would have predicted in each test round, so you
can see its misses and not only read the average. Below that are the model ranking, the error of every
model in every round, and the forecast values. Hover over the chart, or focus it and use the arrow keys,
to read single points.

It is one file that loads nothing from the internet, so you can email it or open it offline. A long
history is cut to its most recent part in the chart, and the page says so. An existing output file is
replaced, but the input file never is.

### Options for `forecast` and `report`

| Option | Meaning | Default |
| --- | --- | --- |
| `--model NAME` | Model to use | the backtest winner |
| `--level PERCENT` | How much of the time the interval should hold | 80 |
| `-o`, `--output FILE` | File to write | `forecast` prints the CSV, `report` needs a name |

### Options for every command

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

## How the models and intervals work

- The three smoothing models choose their weights by minimising the one-step-ahead error inside the data
  they are given, separately for every fold. Trend and season are additive.
- `holt-winters` needs two full seasons before the first fold. `compare` says so when it is skipped.
- `low` and `high` come from the sizes of the chosen model's own backtest errors, not from a formula that
  assumes a normal distribution. The margin is the same for every step, so it tends to be too wide for
  the first steps and too narrow for the last ones.
- High levels need more errors: 95% needs at least 19, which is horizon times folds.
- Nothing stops a forecast or its lower bound from going below zero, even for counts.

A good score in the past is evidence, not a promise: no model here knows about holidays, promotions or
other outside events.

## Example data

The files in `examples/` are made up. `python examples/make_examples.py` regenerates them from a fixed
seed.

## Tests

```powershell
python -m unittest
```

CI runs them on Linux and Windows with Python 3.11 and 3.14, then installs the package and runs all three
commands on the example data. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## Project structure

```text
backcast/
  series.py      CSV loading, date spacing, future dates, input errors
  models.py      forecasting models
  smoothing.py   exponential smoothing and its weight search
  backtest.py    rolling-origin folds, scores and interval margins
  report.py      the HTML page: chart, tables, styles and script
  __main__.py    command line interface
docs/            image for this README
examples/        made-up data and the script that writes it
tests/           unit tests
```

## License

MIT
