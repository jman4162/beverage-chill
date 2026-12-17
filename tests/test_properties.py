import pytest

from beverage_chill.properties import (
    LATENT_FUSION,
    air_props,
    brine_props,
    latent_vaporization,
    lewis_number,
    vapor_density_ice,
    vapor_density_water,
    water_density,
    water_props,
)


def test_air_matches_incropera_table_a4() -> None:
    a = air_props(26.85)  # 300 K
    assert a.k == pytest.approx(0.0263, rel=0.03)
    assert a.nu == pytest.approx(15.89e-6, rel=0.03)
    assert a.pr == pytest.approx(0.707, rel=0.03)
    b = air_props(-23.15)  # 250 K
    assert b.k == pytest.approx(0.0223, rel=0.03)
    assert b.nu == pytest.approx(11.44e-6, rel=0.03)
    assert b.beta == pytest.approx(1 / 250.0)


def test_water_density_maximum_near_4c() -> None:
    assert water_density(3.9863) == pytest.approx(1000.0)
    assert water_density(20) == pytest.approx(998.2, abs=0.1)
    assert water_props(3.9863).beta < 1e-5 < water_props(15).beta
    assert water_props(0.0).beta > 0  # magnitude, even though dρ/dT > 0 below 4 °C


def test_water_viscosity_and_conductivity() -> None:
    w = water_props(20)
    assert w.nu * w.rho == pytest.approx(1.002e-3, rel=0.02)
    assert w.k == pytest.approx(0.598, rel=0.02)
    assert w.pr == pytest.approx(7.0, rel=0.05)


def test_brine_is_more_viscous_than_water() -> None:
    assert brine_props(-10).nu > water_props(0).nu


def test_saturation_vapor_density() -> None:
    assert vapor_density_water(20) == pytest.approx(0.01729, rel=0.02)  # 2339 Pa
    assert vapor_density_ice(-10) < vapor_density_water(-10)
    assert vapor_density_ice(0.0) == pytest.approx(vapor_density_water(0.0), rel=0.01)


def test_latent_heats() -> None:
    assert latent_vaporization(0) == pytest.approx(2.501e6)
    assert LATENT_FUSION == pytest.approx(333.55e3)


def test_lewis_number_air_water_vapor() -> None:
    assert 0.75 < lewis_number(-10) < 0.95
