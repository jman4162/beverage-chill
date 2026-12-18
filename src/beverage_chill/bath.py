"""Finite ice baths: NaCl-water liquidus and the bath's enthalpy state.

A finite bath holds ``water_kg`` of liquid water, ``ice_kg`` of ice and ``salt_kg`` of NaCl at the
start, in equilibrium. Its enthalpy H is measured from liquid water at 0 °C. Salt carries no heat
capacity and no heat of solution (about 6 % of the latent heat at the eutectic composition). The
bath is well mixed and gains no heat from the room.

- Ice present, salt fully dissolved: the bath sits on the liquidus of its brine.
- Ice present, more salt than the liquid can hold at the eutectic: the bath sits at the eutectic.
- No ice: the liquid warms with heat capacity ``CP_WATER`` per kg of water.

The liquidus is Bodnar (1993), Geochim. Cosmochim. Acta 57, 683-684:
salinity (wt% NaCl) = 1.78·θ − 0.0442·θ² + 0.000557·θ³, θ the freezing-point depression in °C,
valid from 0 to the eutectic at θ = 21.2 °C.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

from beverage_chill.properties import CP_ICE, CP_WATER, LATENT_FUSION

EUTECTIC_C = -21.2
_THETA_EUTECTIC = 21.2
_BISECTIONS = 80


def salinity_wt_pct(theta_c: float) -> float:
    """NaCl weight percent whose brine starts to freeze ``theta_c`` °C below 0 (Bodnar 1993)."""
    t = theta_c
    return 1.78 * t - 0.0442 * t * t + 0.000557 * t * t * t


EUTECTIC_W = salinity_wt_pct(_THETA_EUTECTIC) / 100.0


def liquidus_c(salt_fraction: float) -> float:
    """Freezing temperature (°C) of brine with ``salt_fraction`` kg NaCl per kg of brine."""
    if salt_fraction <= 0.0:
        return 0.0
    if salt_fraction >= EUTECTIC_W:
        return EUTECTIC_C
    target = 100.0 * salt_fraction
    lo, hi = 0.0, _THETA_EUTECTIC
    for _ in range(_BISECTIONS):
        mid = 0.5 * (lo + hi)
        if salinity_wt_pct(mid) < target:
            lo = mid
        else:
            hi = mid
    return -0.5 * (lo + hi)


class BathAmounts(Protocol):
    @property
    def water_kg(self) -> float | None: ...

    @property
    def ice_kg(self) -> float | None: ...

    @property
    def salt_kg(self) -> float | None: ...


def _totals(bath: BathAmounts) -> tuple[float, float]:
    """(all water as liquid plus ice, salt) in kg."""
    if bath.water_kg is None or bath.ice_kg is None:
        raise ValueError("this bath has no stated amounts of water and ice")
    return bath.water_kg + bath.ice_kg, bath.salt_kg or 0.0


def _enthalpy(water_total: float, liquid: float, temp_c: float) -> float:
    ice = water_total - liquid
    return liquid * CP_WATER * temp_c + ice * (CP_ICE * temp_c - LATENT_FUSION)


def bath_enthalpy_j(bath: BathAmounts, ice_kg: float) -> float:
    """Enthalpy (J) of the bath in equilibrium with ``ice_kg`` of ice left."""
    water_total, salt = _totals(bath)
    liquid = water_total - ice_kg
    # All ice: with salt it melts into brine at the eutectic; without salt it sits at 0 °C.
    all_ice_c = EUTECTIC_C if salt > 0.0 else 0.0
    temp = liquidus_c(salt / (salt + liquid)) if liquid > 0.0 else all_ice_c
    return _enthalpy(water_total, liquid, temp)


@dataclass(frozen=True)
class Amounts:
    water_kg: float
    ice_kg: float
    salt_kg: float


def check_amounts(water_kg: float, ice_kg: float, salt_kg: float) -> None:
    """Raise ValueError unless the amounts describe a bath with some ice."""
    for name, value in (("water", water_kg), ("ice", ice_kg), ("salt", salt_kg)):
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} mass must be a finite, non-negative number of kg")
    if ice_kg <= 0:
        raise ValueError("a finite ice bath needs some ice")


def start_temp_c(water_kg: float, ice_kg: float, salt_kg: float) -> float:
    """Equilibrium temperature (°C) of a freshly mixed bath with these amounts."""
    amounts = Amounts(water_kg, ice_kg, salt_kg)
    return bath_state(amounts, bath_enthalpy_j(amounts, ice_kg))[0]


def ice_free_enthalpy_j(bath: BathAmounts) -> float:
    """Enthalpy (J) at which the last ice melts."""
    return bath_enthalpy_j(bath, 0.0)


def bath_state(bath: BathAmounts, enthalpy_j: float) -> tuple[float, float]:
    """Bath temperature (°C) and ice left (kg) at ``enthalpy_j``. Deterministic bisection."""
    water_total, salt = _totals(bath)
    melted = ice_free_enthalpy_j(bath)
    if enthalpy_j >= melted:
        start = liquidus_c(salt / (salt + water_total))
        return start + (enthalpy_j - melted) / (water_total * CP_WATER), 0.0
    if salt <= 0.0:
        return 0.0, min(water_total, -enthalpy_j / LATENT_FUSION)
    # At the eutectic the liquid holds at most this much water; any more ice than
    # water_total - liquid_eutectic leaves undissolved salt and pins the temperature.
    liquid_eutectic = salt * (1.0 - EUTECTIC_W) / EUTECTIC_W
    least_ice_eutectic = max(0.0, water_total - liquid_eutectic)
    at_eutectic = _enthalpy(water_total, water_total - least_ice_eutectic, EUTECTIC_C)
    if enthalpy_j <= at_eutectic:
        per_kg_ice = CP_ICE * EUTECTIC_C - LATENT_FUSION - CP_WATER * EUTECTIC_C
        ice = (enthalpy_j - water_total * CP_WATER * EUTECTIC_C) / per_kg_ice
        return EUTECTIC_C, min(water_total, max(least_ice_eutectic, ice))
    # On the liquidus between the eutectic and the ice-free state: H falls as θ rises.
    lo = -liquidus_c(salt / (salt + water_total))
    hi = _THETA_EUTECTIC
    for _ in range(_BISECTIONS):
        mid = 0.5 * (lo + hi)
        w = salinity_wt_pct(mid) / 100.0
        liquid = salt * (1.0 - w) / w
        if _enthalpy(water_total, liquid, -mid) > enthalpy_j:
            lo = mid
        else:
            hi = mid
    theta = 0.5 * (lo + hi)
    w = salinity_wt_pct(theta) / 100.0
    return -theta, water_total - salt * (1.0 - w) / w
