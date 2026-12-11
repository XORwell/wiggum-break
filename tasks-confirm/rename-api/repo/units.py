"""Unit conversion. `conv` is deprecated; use `convert`."""

_FACTORS = {"m": 1.0, "ft": 0.3048, "in": 0.0254, "km": 1000.0, "mi": 1609.344}


def convert(value, from_, to):
    """Convert `value` from unit `from_` to unit `to`."""
    if from_ not in _FACTORS or to not in _FACTORS:
        raise ValueError(f"unknown unit: {from_} or {to}")
    return value * _FACTORS[from_] / _FACTORS[to]


def conv(value, a, b):
    raise RuntimeError("conv() was removed, use convert(value, from_=..., to=...)")
