"""Unit conversion and parsing at the user-facing boundary.

The model works in °C, seconds and SI units. Everything here converts to or from those.
"""

from __future__ import annotations

import math
import re

ML_PER_US_FL_OZ = 29.5735295625

_TEMPERATURE = re.compile(r"^\s*(?P<value>[+-]?(\d+(\.\d*)?|\.\d+))\s*°?\s*(?P<unit>[FfCcKk])?\s*$")
_DURATION_PART = re.compile(r"(\d+(?:\.\d+)?)\s*([hms])")


def f_to_c(f: float) -> float:
    """Convert degrees Fahrenheit to degrees Celsius."""
    return (f - 32.0) * 5.0 / 9.0


def c_to_f(c: float) -> float:
    """Convert degrees Celsius to degrees Fahrenheit."""
    return c * 9.0 / 5.0 + 32.0


def floz_to_ml(oz: float) -> float:
    """Convert US fluid ounces to millilitres."""
    return oz * ML_PER_US_FL_OZ


def ml_to_floz(ml: float) -> float:
    """Convert millilitres to US fluid ounces."""
    return ml / ML_PER_US_FL_OZ


def parse_temperature(text: str, default_unit: str = "F") -> float:
    """Parse a temperature such as ``70F``, ``21 °C``, ``-6F`` or ``294K``; return °C.

    A bare number is read in ``default_unit`` (``F``, ``C`` or ``K``).
    """
    match = _TEMPERATURE.match(text)
    if match is None:
        raise ValueError(f"cannot read temperature {text!r}; use a form like 70F or 21C")
    value = float(match.group("value"))
    unit = (match.group("unit") or default_unit).upper()
    if unit == "F":
        return f_to_c(value)
    if unit == "C":
        return value
    if unit == "K":
        return value - 273.15
    raise ValueError(f"unknown temperature unit {default_unit!r}")


def parse_duration(text: str) -> float:
    """Parse ``30m``, ``1h``, ``1h30m`` or ``90s`` into seconds. A bare number means minutes."""
    stripped = text.strip().lower()
    if not stripped:
        raise ValueError("empty duration")
    try:
        minutes = float(stripped)
    except ValueError:
        pass
    else:
        if not math.isfinite(minutes) or minutes < 0:
            raise ValueError(f"duration must be a finite, non-negative number: {text!r}")
        return minutes * 60.0
    parts = _DURATION_PART.findall(stripped)
    if not parts or _DURATION_PART.sub("", stripped).strip():
        raise ValueError(f"cannot read duration {text!r}; use a form like 30m or 1h30m")
    scale = {"h": 3600.0, "m": 60.0, "s": 1.0}
    return sum(float(number) * scale[unit] for number, unit in parts)


def format_temperature(c: float, units: str) -> str:
    """Format a °C value for display: whole degrees in °F, one decimal in °C."""
    if units.upper() == "F":
        return f"{round(c_to_f(c)):d}°F"
    return f"{c:.1f}°C"
