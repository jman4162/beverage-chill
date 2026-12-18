"""Thermophysical properties of air, water, brine and water vapor.

All temperatures are °C. Outputs are SI. Sources and validity ranges are listed in MODEL.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

KELVIN = 273.15
P_ATM = 101_325.0
R_AIR = 287.05  # J/(kg K)
R_UNIVERSAL = 8.314462  # J/(mol K)
M_WATER = 0.018015  # kg/mol

CP_WATER = 4186.0  # J/(kg K), liquid water near 0-20 °C
CP_ICE = 2050.0  # J/(kg K), ice near 0 °C
LATENT_FUSION = 333.55e3  # J/kg


@dataclass(frozen=True)
class FluidProps:
    """Properties needed by the convection correlations.

    ``beta`` is the magnitude of the volumetric expansion coefficient (1/K). It drives buoyancy in
    the Rayleigh number; the sign does not matter for a heat-transfer coefficient.
    """

    rho: float
    cp: float
    k: float
    nu: float
    alpha: float
    pr: float
    beta: float


def _props(rho: float, cp: float, k: float, mu: float, beta: float) -> FluidProps:
    nu = mu / rho
    alpha = k / (rho * cp)
    return FluidProps(rho=rho, cp=cp, k=k, nu=nu, alpha=alpha, pr=nu / alpha, beta=beta)


def air_props(t_c: float) -> FluidProps:
    """Dry air at 1 atm. Sutherland's law for viscosity and conductivity; ideal-gas density."""
    T = t_c + KELVIN
    rho = P_ATM / (R_AIR * T)
    mu = 1.716e-5 * (T / KELVIN) ** 1.5 * (KELVIN + 110.4) / (T + 110.4)
    k = 0.0241 * (T / KELVIN) ** 1.5 * (KELVIN + 194.0) / (T + 194.0)
    return _props(rho=rho, cp=1006.0, k=k, mu=mu, beta=1.0 / T)


WATER_DENSITY_MAX_C = 3.9863
WATER_PROPS_MIN_C = -5.0


def water_density(t_c: float) -> float:
    """Liquid water density (kg/m³), Thiesen-type fit with its maximum at 3.9863 °C."""
    T = t_c
    return 1000.0 * (1.0 - (T + 288.9414) / (508929.2 * (T + 68.12963)) * (T - 3.9863) ** 2)


def water_film_beta(bulk_c: float, wall_c: float, rho: float) -> float:
    """Effective expansion coefficient (1/K) for a water film between ``bulk_c`` and ``wall_c``.

    Buoyancy is the largest density difference between the bulk and any temperature in the film,
    Δρ_eff = max(ρ_max − ρ_bulk, ρ_bulk − ρ_min) over [wall, bulk], returned as Δρ_eff/(ρ·|ΔT|)
    so it can stand in for β in g·β·ΔT. Away from the density maximum this is the plain density
    difference. When the film spans 3.98 °C the densest water in it sets the buoyancy, so Δρ_eff
    never shrinks as the wall gets colder and the wall balance has one root. Temperatures below
    −5 °C are evaluated at −5 °C, like :func:`water_props`, in the density difference and in the
    temperature span it is divided by, so the film extrapolates linearly below −5 °C.
    """
    b = max(bulk_c, WATER_PROPS_MIN_C)
    w = max(wall_c, WATER_PROPS_MIN_C)
    if abs(b - w) < 1e-9:
        return water_props(b).beta
    lo, hi = min(b, w), max(b, w)
    rho_lo, rho_hi = water_density(lo), water_density(hi)
    rho_max = water_density(WATER_DENSITY_MAX_C) if lo <= WATER_DENSITY_MAX_C <= hi else None
    densest = max(rho_lo, rho_hi) if rho_max is None else rho_max
    lightest = min(rho_lo, rho_hi)
    rho_bulk = water_density(b)
    delta = max(densest - rho_bulk, rho_bulk - lightest)
    return max(delta / (rho * (hi - lo)), 1e-6)


def water_props(t_c: float) -> FluidProps:
    """Liquid water properties. Evaluated at no less than −5 °C (supercooled liquid)."""
    T = max(t_c, WATER_PROPS_MIN_C)
    rho = water_density(T)
    mu = 2.414e-5 * 10.0 ** (247.8 / (T + KELVIN - 140.0))
    k = 0.561 + 0.00190 * T - 8e-6 * T * T
    d = 0.01
    beta = abs(water_density(T + d) - water_density(T - d)) / (2.0 * d) / rho
    return _props(rho=rho, cp=CP_WATER, k=k, mu=mu, beta=max(beta, 1e-6))


def brine_props(t_c: float) -> FluidProps:
    """Salt-ice brine, about 20 wt% NaCl near −10 °C.

    Constant properties; an assumption documented in MODEL.md. ``t_c`` is accepted for a uniform
    interface.
    """
    del t_c
    return _props(rho=1150.0, cp=3300.0, k=0.52, mu=3.0e-3, beta=3.5e-4)


def _vapor_density(pressure_pa: float, t_c: float) -> float:
    return pressure_pa * M_WATER / (R_UNIVERSAL * (t_c + KELVIN))


def saturation_pressure_water(t_c: float) -> float:
    """Saturation vapor pressure over liquid water (Pa), Buck (1981)."""
    return 611.21 * math.exp((18.678 - t_c / 234.5) * (t_c / (257.14 + t_c)))


def saturation_pressure_ice(t_c: float) -> float:
    """Saturation vapor pressure over ice (Pa), Buck (1981)."""
    return 611.15 * math.exp((23.036 - t_c / 333.7) * (t_c / (279.82 + t_c)))


def vapor_density_water(t_c: float) -> float:
    """Saturated water-vapor density over liquid water (kg/m³)."""
    return _vapor_density(saturation_pressure_water(t_c), t_c)


def vapor_density_ice(t_c: float) -> float:
    """Saturated water-vapor density over ice (kg/m³)."""
    return _vapor_density(saturation_pressure_ice(t_c), t_c)


def latent_vaporization(t_c: float) -> float:
    """Latent heat of vaporization of water (J/kg), linear in temperature."""
    return 2.501e6 - 2361.0 * t_c


def vapor_diffusivity(t_c: float) -> float:
    """Diffusivity of water vapor in air at 1 atm (m²/s), power-law form (assumption)."""
    return float(2.26e-5 * ((t_c + KELVIN) / KELVIN) ** 1.81)


def lewis_number(t_c: float) -> float:
    """Lewis number of water vapor in air, thermal diffusivity over mass diffusivity."""
    return air_props(t_c).alpha / vapor_diffusivity(t_c)
