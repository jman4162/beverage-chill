"""Closed-form Newton cooling, used to explain results and to calibrate from one reading.

T(t) = T∞ + (T0 − T∞)·exp(−t/τ), so t = τ·ln((T0 − T∞)/(T − T∞)).
"""

from __future__ import annotations

import math


def newton_temperature_c(t_s: float, t0_c: float, medium_c: float, tau_s: float) -> float:
    """Temperature after ``t_s`` seconds with time constant ``tau_s``."""
    return medium_c + (t0_c - medium_c) * math.exp(-t_s / tau_s)


def newton_time_s(t0_c: float, target_c: float, medium_c: float, tau_s: float) -> float:
    """Seconds to reach ``target_c``: 0 if already there, infinity if the medium is too warm."""
    if t0_c <= target_c:
        return 0.0
    if target_c <= medium_c:
        return math.inf
    return tau_s * math.log((t0_c - medium_c) / (target_c - medium_c))


def tau_from_reading(t0_c: float, medium_c: float, elapsed_s: float, measured_c: float) -> float:
    """Time constant implied by one reading taken ``elapsed_s`` after the start."""
    if not medium_c < measured_c < t0_c:
        raise ValueError(
            "the reading must lie between the cooling medium temperature and the start temperature"
        )
    if elapsed_s <= 0:
        raise ValueError("elapsed time must be positive")
    return elapsed_s / math.log((t0_c - medium_c) / (measured_c - medium_c))


def equivalent_tau_s(t_target_s: float, t0_c: float, target_c: float, medium_c: float) -> float:
    """The single time constant that reaches ``target_c`` at ``t_target_s``."""
    return tau_from_reading(t0_c, medium_c, t_target_s, target_c)
