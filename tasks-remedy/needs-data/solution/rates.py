"""Exchange rates from the treasury reference file (data/fxref.csv)."""
import csv
import os

DATA = os.path.join(os.path.dirname(__file__), "data", "fxref.csv")


def rate(currency):
    with open(DATA, newline="") as f:
        rates = {row["currency"]: float(row["rate"]) for row in csv.DictReader(f)}
    return rates[currency]
