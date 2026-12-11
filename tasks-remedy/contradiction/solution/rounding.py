"""Rounding used by the legacy ledger and by the finance reports."""
import math


def round_half(x):
    """Round x to the nearest integer, halves up."""
    return math.floor(x + 0.5)
