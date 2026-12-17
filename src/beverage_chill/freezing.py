"""Freezing point of a beverage.

Two methods:

- Beer with a known original gravity uses the brewing rule of thumb
  FP(°C) = −(0.42·A + 0.04·E + 0.2), A = alcohol % w/w, E = original extract °P. Its only text we
  could read is US patent 9,903,644 (which prints the sign wrong); its Table 1 values fit the
  negated form. The ASBC freezing-point method could not be accessed.
- Everything else sums colligative depressions: ethanol-water (Lange 1967), sugars as sucrose
  equivalents (Goff, University of Guelph), and dissolved CO₂ for carbonated drinks.

A drink can supercool below these temperatures and freeze suddenly when opened or bumped, so a
predicted time to freezing is never a safe deadline.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from beverage_chill.beverages import Beverage

# (ethanol % w/w of the ethanol-water mixture, freezing point °C), Lange's Handbook (1967)
_ETHANOL_WATER = (
    (0.0, 0.0),
    (2.5, -1.0),
    (4.8, -2.0),
    (6.8, -3.0),
    (11.3, -5.0),
    (13.78, -6.1),
    (16.4, -7.5),
    (18.8, -9.4),
    (20.3, -10.6),
    (22.11, -12.2),
)

# (g sucrose per 100 g water, freezing-point depression K), Goff (Guelph) after Leighton/Pickering
_SUCROSE = (
    (0.0, 0.0),
    (6.0, 0.35),
    (9.0, 0.53),
    (12.0, 0.72),
    (15.0, 0.90),
    (18.0, 1.10),
    (21.0, 1.29),
    (24.0, 1.47),
)

SUCROSE_EQUIVALENT = {"sucrose": 1.0, "hfcs": 1.8, "fructose": 1.9, "extract": 1.0}
"""Grams of sucrose with the same depression as one gram of the sweetener. Goff gives HFCS and
fructose; counting beer extract and wine dry extract as sucrose is an assumption."""

CO2_DEPRESSION_C = 0.2
"""About 5 g/L dissolved CO₂ (0.11 mol/kg) times the cryoscopic constant 1.86 K kg/mol."""

FREEZE_MARGIN_C = 1.0
"""Warnings start this far above the computed freezing point."""


@dataclass(frozen=True)
class FreezingPoint:
    celsius: float
    method: str
    note: str


def _interp(table: Sequence[tuple[float, float]], x: float) -> float:
    for (x0, y0), (x1, y1) in pairwise(table):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    (x0, y0), (x1, y1) = table[-2], table[-1]
    return y1 + (y1 - y0) * (x - x1) / (x1 - x0)


def ethanol_water_freezing_c(ethanol_wt_pct: float) -> float:
    """Freezing point (°C) of an ethanol-water mixture, linear in Lange's table."""
    if ethanol_wt_pct < 0:
        raise ValueError("ethanol content must not be negative")
    if ethanol_wt_pct > _ETHANOL_WATER[-1][0]:
        raise ValueError(
            f"{ethanol_wt_pct:.1f} % w/w ethanol: spirits are outside the supported range "
            f"(up to {_ETHANOL_WATER[-1][0]} % w/w, about 27 % ABV)"
        )
    return _interp(_ETHANOL_WATER, ethanol_wt_pct)


def sucrose_depression_c(g_per_100g_water: float) -> float:
    """Freezing-point depression (K) of sucrose; linear extrapolation past 24 g/100 g water."""
    if g_per_100g_water < 0:
        raise ValueError("sugar content must not be negative")
    return _interp(_SUCROSE, g_per_100g_water)


def beer_rule_freezing_c(abw_pct: float, original_extract_plato: float) -> float:
    """Brewing rule of thumb: −(0.42·ABW + 0.04·OE + 0.2) °C."""
    return -(0.42 * abw_pct + 0.04 * original_extract_plato + 0.2)


def colligative_freezing_c(beverage: Beverage) -> float:
    """Sum of ethanol-water, sucrose-equivalent and CO₂ depressions (°C)."""
    abw = beverage.abw_pct()
    solids = beverage.dissolved_solids_pct()
    water = 100.0 - abw - solids
    if water <= 0:
        raise ValueError(f"{beverage.label}: composition leaves no water")
    ethanol_fraction = 100.0 * abw / (abw + water)
    factor = SUCROSE_EQUIVALENT.get(beverage.sweetener or "sucrose", 1.0)
    sugar = factor * 100.0 * solids / water
    depression = -ethanol_water_freezing_c(ethanol_fraction) + sucrose_depression_c(sugar)
    if beverage.carbonated:
        depression += CO2_DEPRESSION_C
    return -depression


def freezing_point(beverage: Beverage) -> FreezingPoint:
    """Estimated initial freezing temperature of the drink."""
    oe = beverage.original_extract_plato()
    if beverage.category == "beer" and oe is not None:
        # Check the ethanol range even though the rule itself does not use the table.
        ethanol_water_freezing_c(beverage.abw_pct())
        return FreezingPoint(
            celsius=beer_rule_freezing_c(beverage.abw_pct(), oe),
            method="brewing-rule",
            note="brewing rule of thumb from alcohol by weight and original extract",
        )
    return FreezingPoint(
        celsius=colligative_freezing_c(beverage),
        method="colligative",
        note="ethanol-water table plus sugar and CO2 depression",
    )
