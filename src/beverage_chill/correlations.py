"""Heat- and mass-transfer correlations.

References (validity ranges in MODEL.md):
- Churchill & Chu (1975), natural convection on a vertical plate and a horizontal cylinder.
- Churchill & Bernstein (1977), forced convection across a cylinder.
- Churchill & Usagi blending (exponent 3) for mixed natural and forced convection.
- Chilton-Colburn heat/mass-transfer analogy for evaporation.
"""

from __future__ import annotations

from beverage_chill.properties import KELVIN, FluidProps

G = 9.81  # m/s²
SIGMA = 5.670374e-8  # W/(m² K⁴)


def rayleigh(beta: float, delta_t: float, length: float, props: FluidProps) -> float:
    """Rayleigh number g·β·|ΔT|·L³/(ν·α)."""
    return G * beta * abs(delta_t) * length**3 / (props.nu * props.alpha)


def nu_vertical(ra: float, pr: float) -> float:
    """Churchill-Chu average Nusselt number for a vertical plate or cylinder (length = height)."""
    denom = (1.0 + (0.492 / pr) ** (9.0 / 16.0)) ** (8.0 / 27.0)
    return float((0.825 + 0.387 * ra ** (1.0 / 6.0) / denom) ** 2)


def nu_horizontal_cylinder(ra_d: float, pr: float) -> float:
    """Churchill-Chu average Nusselt number for a horizontal cylinder (length = diameter)."""
    denom = (1.0 + (0.559 / pr) ** (9.0 / 16.0)) ** (8.0 / 27.0)
    return float((0.60 + 0.387 * ra_d ** (1.0 / 6.0) / denom) ** 2)


def nu_crossflow(re_d: float, pr: float) -> float:
    """Churchill-Bernstein average Nusselt number for a cylinder in crossflow."""
    lead = 0.62 * re_d**0.5 * pr ** (1.0 / 3.0) / (1.0 + (0.4 / pr) ** (2.0 / 3.0)) ** 0.25
    return float(0.3 + lead * (1.0 + (re_d / 282_000.0) ** (5.0 / 8.0)) ** 0.8)


def combine_h(h_natural: float, h_forced: float) -> float:
    """Blend natural and forced convection coefficients: (h_n³ + h_f³)^(1/3)."""
    return float((h_natural**3 + h_forced**3) ** (1.0 / 3.0))


def h_radiation(t_surface_c: float, t_surround_c: float, emissivity: float) -> float:
    """Linearized gray-body radiation coefficient εσ(Ts² + T∞²)(Ts + T∞), W/(m² K)."""
    ts = t_surface_c + KELVIN
    tinf = t_surround_c + KELVIN
    return emissivity * SIGMA * (ts * ts + tinf * tinf) * (ts + tinf)


def h_mass(h_conv: float, air: FluidProps, lewis: float) -> float:
    """Mass-transfer coefficient (m/s) from the Chilton-Colburn analogy h/(ρ·cp·Le^(2/3))."""
    return float(h_conv / (air.rho * air.cp * lewis ** (2.0 / 3.0)))
