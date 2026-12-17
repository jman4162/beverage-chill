"""Serving temperatures and the default chilling target."""

from __future__ import annotations

from beverage_chill.beverages import Beverage
from beverage_chill.units import f_to_c


def serving_range_c(beverage: Beverage) -> tuple[float, float] | None:
    """Serving range in °C, or None when the catalog has none."""
    if beverage.serving_f is None:
        return None
    lo, hi = beverage.serving_f
    return f_to_c(lo), f_to_c(hi)


def _fmt(value: float) -> str:
    return f"{value:g}"


def default_target_c(beverage: Beverage) -> tuple[float, str]:
    """Lower bound of the serving range (°C) and a label saying where it came from.

    The lower bound is used because a drink warms in the glass (AHA advises serving a few
    degrees below the target).
    """
    if beverage.serving_f is None:
        raise ValueError(f"no serving range for {beverage.label}; give a target temperature")
    lo, hi = beverage.serving_f
    span = f"{_fmt(lo)}-{_fmt(hi)}°F"
    if beverage.serving_is_assumption:
        label = f"assumed {beverage.label} serving range {span} (no published source)"
    else:
        label = f"{beverage.label} serving range {span} ({beverage.serving_source})"
    return f_to_c(lo), label
