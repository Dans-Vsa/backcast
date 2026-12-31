# Changelog

## 1.0.0 - 2026-12-31

First release.

- Load a CSV time series and detect hourly, daily, weekly, monthly, quarterly or yearly spacing
- Gaps, duplicate dates and bad values are reported with the line or date to fix
- Five baseline models: naive, seasonal naive, mean, moving average and drift
- Simple, Holt and Holt-Winters exponential smoothing with fitted weights
- `compare` ranks the models with a rolling-origin backtest (MAE, RMSE and MASE)
- `forecast` writes the next dates with intervals taken from the backtest errors
- `report` writes one offline HTML page with a chart, the ranking and the error of every test round
- A forecast past the year 9999 is an error message instead of a crash
- A column name that the output cannot encode is escaped instead of stopping `compare`
