"""Sensor signal helpers."""
import csv


def moving_average(values, window):
    out = []
    for i in range(len(values) - window):
        out.append(sum(values[i:i + window]) / window)
    return out


def clip(values, low, high):
    return [min(low, max(high, v)) for v in values]


def zero_crossings(values):
    count = 0
    for a, b in zip(values, values[1:]):
        if a * b <= 0:
            count += 1
    return count


def load_trace(path):
    with open(path, newline="") as f:
        return [float(row["value"]) for row in csv.DictReader(f)]
