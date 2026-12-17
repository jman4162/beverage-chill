"""Cooling-curve plot. Needs the ``viz`` extra: ``pip install beverage-chill[viz]``."""

from __future__ import annotations

from typing import Any

from beverage_chill.estimate import ChillEstimate
from beverage_chill.units import c_to_f


def plot_curve(est: ChillEstimate, ax: Any = None, units: str = "F") -> Any:
    """Plot beverage (and inner wall, and towel) temperature against time; returns the axes."""
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise ImportError(
            "plotting needs matplotlib: install beverage-chill[viz] (pip install "
            "'beverage-chill[viz]')"
        ) from exc
    fahrenheit = units.upper() == "F"

    def conv(c: float) -> float:
        return c_to_f(c) if fahrenheit else c

    if ax is None:
        _, ax = plt.subplots(figsize=(7, 4))
    curve = est.curve
    minutes = [t / 60.0 for t in curve.t_s]
    ax.plot(minutes, [conv(c) for c in curve.beverage_c], label="drink")
    ax.plot(minutes, [conv(c) for c in curve.inner_wall_c], linestyle="--", label="inner wall")
    if curve.towel_c is not None:
        ax.plot(minutes, [conv(c) for c in curve.towel_c], linestyle=":", label="towel")
    ax.axhline(conv(est.target_c), color="gray", linewidth=0.8, label="target")
    if est.can_freeze:
        ax.axhline(
            conv(est.freezing_point.celsius), color="tab:blue", linewidth=0.8, label="freezes"
        )
    symbol = "°F" if fahrenheit else "°C"
    ax.set_xlabel("minutes")
    ax.set_ylabel(f"temperature ({symbol})")
    ax.set_title(f"{est.beverage.label}, {est.container.label}")
    ax.legend(frameon=False)
    return ax
