"""Regenerate the example CSV files. The numbers are made up, with a fixed seed."""

import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
WEEK = [0, -6, -4, 2, 18, 34, 21]  # Monday first


def write(name, column, rows):
    with open(HERE / name, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["date", column])
        writer.writerows(rows)


def main():
    rng = random.Random(7)
    days = [date(2025, 1, 1) + timedelta(days=n) for n in range(240)]
    write("daily_orders.csv", "orders",
          [(day, round(120 + 0.1 * n + WEEK[day.weekday()] + rng.gauss(0, 6))) for n, day in enumerate(days)])

    months = [(2018 + n // 12, n % 12 + 1) for n in range(96)]
    write("monthly_power.csv", "kwh",
          [(f"{year}-{month:02}", round(310 + 0.8 * n + 70 * math.cos((month - 1) * math.pi / 6) + rng.gauss(0, 12), 1))
           for n, (year, month) in enumerate(months)])


if __name__ == "__main__":
    main()
