"""Fitting the placement factor to measured cooling, and saved freezer profiles."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace

from beverage_chill.model import DEFAULT_T_END_S, Setup, simulate, time_to_target_s

_ITERATIONS = 80
_REL_WIDTH = 1e-6


def _with_factor(setup: Setup, factor: float) -> Setup:
    return replace(setup, environment=replace(setup.environment, placement_factor=factor))


def _bisect_log(residual: Callable[[float], float], lo: float, hi: float, what: str) -> float:
    """Root of a residual that decreases with the factor, bisecting on log(factor)."""
    r_lo, r_hi = residual(lo), residual(hi)
    if not (r_lo > 0.0 > r_hi):
        raise ValueError(
            f"no placement factor between {lo} and {hi} reproduces the {what}; check the inputs"
        )
    a, b = math.log(lo), math.log(hi)
    for _ in range(_ITERATIONS):
        mid = 0.5 * (a + b)
        if residual(math.exp(mid)) > 0.0:
            a = mid
        else:
            b = mid
        if b - a < _REL_WIDTH:
            break
    return math.exp(0.5 * (a + b))


def fit_placement_for_time(
    setup: Setup, target_c: float, measured_s: float, lo: float = 0.05, hi: float = 20.0
) -> float:
    """Placement factor that makes the model reach ``target_c`` at ``measured_s``."""
    t_end = max(DEFAULT_T_END_S, 4.0 * measured_s)

    def residual(factor: float) -> float:
        t = time_to_target_s(_with_factor(setup, factor), target_c, t_end_s=t_end)
        return math.inf if t is None else t - measured_s

    return _bisect_log(residual, lo, hi, "measured time")


def fit_placement_for_reading(
    setup: Setup, elapsed_s: float, measured_c: float, lo: float = 0.05, hi: float = 20.0
) -> float:
    """Placement factor that makes the model read ``measured_c`` after ``elapsed_s``."""

    def residual(factor: float) -> float:
        return simulate(_with_factor(setup, factor), t_end_s=elapsed_s).final_c - measured_c

    return _bisect_log(residual, lo, hi, "measured reading")
