from dataclasses import replace

import pytest

from beverage_chill.beverages import get_beverage
from beverage_chill.calibration import fit_placement_for_reading, fit_placement_for_time
from beverage_chill.containers import get_container
from beverage_chill.environments import AirEnvironment, freezer, load_presets
from beverage_chill.model import Setup, simulate, time_to_target_s
from beverage_chill.published import load_published_cases


def test_cases_load_and_have_roles() -> None:
    cases = load_published_cases()
    assert {c.role for c in cases} >= {"fit", "no_fit", "out_of_sample"}
    assert all(c.measured_s > 0 for c in cases)
    assert len({c.id for c in cases}) == len(cases)
    fit = [c for c in cases if c.role == "fit"]
    assert len(fit) == 3
    assert all(c.setup.towel is None for c in fit)
    assert all(c.source.startswith("Butts & Murillo") for c in fit)


def test_inline_containers_and_beverages() -> None:
    cases = {c.id: c for c in load_published_cases()}
    bm = cases["bm-restricted-unwrapped"].setup.container
    assert bm.inner_diameter_m() == pytest.approx(0.05785)
    sg = cases["sg-freezer"].setup.beverage
    assert sg.abv_pct == 5.0


def test_fit_recovers_known_factor() -> None:
    s = Setup(
        get_beverage("wheat"), get_container("bottle-12oz"), freezer(-21.1, "typical", 0.7), 21.1
    )
    measured = time_to_target_s(s, 7.2)
    assert measured is not None
    assert isinstance(s.environment, AirEnvironment)
    s1 = replace(s, environment=replace(s.environment, placement_factor=1.0))
    assert fit_placement_for_time(s1, 7.2, measured) == pytest.approx(0.7, rel=1e-4)


def test_fit_by_reading_recovers_known_factor() -> None:
    s = Setup(get_beverage("water"), get_container("can-12oz"), freezer(-18, "typical", 1.3), 21.0)
    reading = simulate(s, t_end_s=1800).final_c
    s1 = replace(s, environment=freezer(-18, "typical", 1.0))
    assert fit_placement_for_reading(s1, 1800, reading) == pytest.approx(1.3, rel=1e-4)


def test_fit_rejects_impossible_time() -> None:
    s = Setup(get_beverage("wheat"), get_container("bottle-12oz"), freezer(-21.1, "fan"), 21.1)
    with pytest.raises(ValueError):
        fit_placement_for_time(s, 7.2, 5.0)  # 5 seconds is beyond any placement factor


def test_presets_are_fitted() -> None:
    p = load_presets()
    assert all(x.fitted for x in p.values())
    assert p["fan"].air_speed_m_s > p["typical"].air_speed_m_s > p["restricted"].air_speed_m_s


def test_baths_with_stated_amounts_are_finite() -> None:
    from beverage_chill.published import load_published_cases

    cases = {c.id: c for c in load_published_cases()}
    sg = cases["sg-water-ice-salt"].setup.environment
    sintef = cases["sintef-can-saltice"].setup.environment
    assert sg.ice_kg == 0.28 and sg.salt_kg == 0.25 and sg.water_kg == 0.2
    assert sintef.water_kg == 5.0 and sintef.salt_kg == 1.25 and sintef.ice_kg == 1.0
    assert cases["sintef-can-icewater"].setup.environment.ice_kg is None
