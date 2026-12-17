import pytest

from beverage_chill.correlations import (
    SIGMA,
    combine_h,
    h_mass,
    h_radiation,
    nu_crossflow,
    nu_horizontal_cylinder,
    nu_vertical,
    rayleigh,
)
from beverage_chill.properties import air_props, lewis_number


def test_limits() -> None:
    assert nu_vertical(0.0, 0.71) == pytest.approx(0.825**2)
    assert nu_horizontal_cylinder(0.0, 0.71) == pytest.approx(0.60**2)
    assert nu_crossflow(0.0, 0.71) == pytest.approx(0.3)


def test_vertical_vs_mcadams() -> None:
    assert nu_vertical(1e6, 0.71) == pytest.approx(0.59 * 1e6**0.25, rel=0.2)
    assert nu_vertical(1e10, 0.71) == pytest.approx(0.1 * 1e10 ** (1 / 3), rel=0.2)


def test_horizontal_vs_morgan() -> None:
    assert nu_horizontal_cylinder(1e6, 0.71) == pytest.approx(0.48 * 1e6**0.25, rel=0.1)


def test_crossflow_vs_hilpert() -> None:
    hilpert = 0.193 * 1e4**0.618 * 0.71 ** (1 / 3)
    assert nu_crossflow(1e4, 0.71) == pytest.approx(hilpert, rel=0.1)


def test_rayleigh_uses_magnitude() -> None:
    air = air_props(0.0)
    ra = rayleigh(air.beta, 20.0, 0.1, air)
    assert ra == pytest.approx(9.81 * air.beta * 20.0 * 0.1**3 / (air.nu * air.alpha))
    assert rayleigh(air.beta, -20.0, 0.1, air) == ra


def test_radiation_and_combine() -> None:
    expected = 0.9 * SIGMA * (278.15**2 + 253.15**2) * (278.15 + 253.15)
    assert h_radiation(5, -20, 0.9) == pytest.approx(expected, rel=1e-9)
    assert combine_h(3.0, 4.0) == pytest.approx(91 ** (1 / 3))
    assert combine_h(5.0, 0.0) == pytest.approx(5.0)


def test_mass_transfer_coefficient() -> None:
    air = air_props(-10.0)
    le = lewis_number(-10.0)
    assert h_mass(10.0, air, le) == pytest.approx(10.0 / (air.rho * air.cp * le ** (2 / 3)))
