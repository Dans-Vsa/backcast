"""Load a time series from CSV and work out how its dates are spaced."""

import csv
import math
from calendar import monthrange
from dataclasses import dataclass
from datetime import datetime, time, timedelta


class DataError(Exception):
    """The input cannot be used; the message says what to fix."""


@dataclass(frozen=True)
class Series:
    name: str
    dates: list[datetime]
    values: list[float]
    frequency: str
    season: int  # points per seasonal cycle, 1 when there is no usual one


FIXED_STEPS = {
    timedelta(hours=1): ("hourly", 24),
    timedelta(days=1): ("daily", 7),
    timedelta(weeks=1): ("weekly", 52),
}
MONTH_STEPS = {1: ("monthly", 12), 3: ("quarterly", 4), 12: ("yearly", 1)}


def load(path, date_column=None, value_column=None, delimiter=","):
    """Read a CSV with a header row. Columns default to the first two."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as file:
            return _read(csv.reader(file, delimiter=delimiter, strict=True), date_column, value_column)
    except OSError as error:
        raise DataError(f"cannot read {path}: {error.strerror}") from error
    except UnicodeDecodeError as error:
        raise DataError(f"{path} is not UTF-8 text") from error
    except csv.Error as error:
        raise DataError(f"{path} is not valid CSV: {error}") from error


def _read(reader, date_column, value_column):
    header = [name.strip() for name in next(reader, [])]
    if len(header) < 2:
        raise DataError("the header needs a date column and a value column (check --delimiter)")
    date_at = _column(header, date_column, 0)
    value_at = _column(header, value_column, 1)

    points = []
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        if len(row) <= max(date_at, value_at):
            raise DataError(f"line {reader.line_num}: expected {len(header)} columns, found {len(row)}")
        try:
            points.append((_date(row[date_at].strip()), _number(row[value_at].strip())))
        except ValueError as error:
            raise DataError(f"line {reader.line_num}: {error}") from None

    if len(points) < 3:
        raise DataError(f"need at least 3 rows of data, found {len(points)}")
    try:
        points.sort(key=lambda point: point[0])
    except TypeError:
        raise DataError("some dates have a time zone and others do not") from None
    dates = [date for date, _ in points]
    frequency, season = spacing(dates)
    return Series(header[value_at], dates, [value for _, value in points], frequency, season)


def _column(header, wanted, default):
    if wanted is None:
        return default
    if wanted not in header:
        raise DataError(f"no column named {wanted!r}; found: {', '.join(header)}")
    return header.index(wanted)


def _date(text):
    for candidate in (text, text + "-01"):  # the second form accepts "2024-03"
        try:
            return datetime.fromisoformat(candidate)
        except ValueError:
            pass
    raise ValueError(f"{text!r} is not an ISO date such as 2024-03-31")


def _number(text):
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise ValueError(f"{text!r} is not a number")
    return value


def spacing(dates):
    """Return (frequency, season) for sorted dates, or raise if they are uneven."""
    for before, after in zip(dates, dates[1:]):
        if before == after:
            raise DataError(f"{_show(after)} appears more than once")

    if _calendar_months(dates):
        positions = [date.year * 12 + date.month for date in dates]
        names, unit = MONTH_STEPS, "months"
    else:
        positions, names, unit = dates, FIXED_STEPS, ""
    steps = [after - before for before, after in zip(positions, positions[1:])]
    step = min(steps)
    label = f"{step} {unit}".rstrip().removesuffix(", 0:00:00")
    for before, after, actual in zip(dates, dates[1:], steps):
        if actual != step:
            raise DataError(
                f"dates are not evenly spaced: {_show(before)} is followed by {_show(after)}, "
                f"but the usual step is {label}"
            )
    return names.get(step, (f"every {label}", 1))


def future(dates, count):
    """Return the next `count` dates after evenly spaced ones."""
    try:
        return _future(dates, count)
    except (OverflowError, ValueError):
        raise DataError(f"{count} steps after {_show(dates[-1])} is past the year 9999") from None


def _future(dates, count):
    before, last = dates[-2:]
    if not _calendar_months(dates):
        return [last + (last - before) * n for n in range(1, count + 1)]

    step = (last.year - before.year) * 12 + last.month - before.month
    upcoming = []
    for n in range(1, count + 1):
        years, month = divmod(last.month - 1 + step * n, 12)
        year, month = last.year + years, month + 1
        month_end = monthrange(year, month)[1]
        day = month_end if _month_ends(dates) else min(last.day, month_end)
        upcoming.append(last.replace(year=year, month=month, day=day))
    return upcoming


def labels(dates):
    """Dates as text, without the time of day when it is midnight for all of them."""
    midnight = all(date.time() == time() and date.tzinfo is None for date in dates)
    return [str(date.date()) if midnight else date.isoformat(sep=" ") for date in dates]


def _month_ends(dates):
    return all(date.day == monthrange(date.year, date.month)[1] for date in dates)


def _calendar_months(dates):
    """True when every date is the same day of its month, or every date ends its month."""
    same_day = len({(date.day, date.time()) for date in dates}) == 1
    months = {(date.year, date.month) for date in dates}
    return (same_day or _month_ends(dates)) and len(months) == len(dates)


def _show(date):
    return date.isoformat(sep=" ").removesuffix(" 00:00:00")
