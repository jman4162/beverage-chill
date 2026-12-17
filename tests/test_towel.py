from dataclasses import replace

import pytest

from beverage_chill.beverages import get_beverage
from beverage_chill.containers import get_container
from beverage_chill.environments import freezer, ice_bath
from beverage_chill.model import Setup, Towel, simulate, time_to_target_s


def towel_setup(airflow: str = "typical", **towel: float) -> Setup:
    return Setup(
        get_beverage("wheat"),
        get_container("bottle-12oz"),
        freezer(-21.1, airflow),
        21.1,
        towel=Towel(**towel),
    )


def test_default_water_mass_is_a_layer() -> None:
    bottle = get_container("bottle-12oz")
    grams = Towel().resolved_water_g(bottle)
    assert grams == pytest.approx(0.73e-3 * bottle.heat_transfer_area_m2() * 1e6)
    assert Towel(water_g=5.0).resolved_water_g(bottle) == 5.0


def test_empty_towel_is_no_towel() -> None:
    a = time_to_target_s(towel_setup(water_g=0.0, paper_g=0.0), 7.2)
    b = time_to_target_s(replace(towel_setup(), towel=None), 7.2)
    assert a == b


def test_evaporation_is_bounded() -> None:
    r = simulate(towel_setup(), t_end_s=3600)
    assert r.curve.towel_c is not None
    water = Towel().resolved_water_g(get_container("bottle-12oz"))
    assert 0 < r.extra["evaporated_g"] < water


def test_drier_air_evaporates_more() -> None:
    wet = simulate(towel_setup(), t_end_s=1800).extra["evaporated_g"]
    s = towel_setup()
    dry_env = replace(s.environment, relative_humidity=0.3)
    dry = simulate(replace(s, environment=dry_env), t_end_s=1800).extra["evaporated_g"]
    assert dry > wet


def test_towel_freezes_with_plateau() -> None:
    r = simulate(towel_setup(), t_end_s=5 * 3600, freezing_point_c=-50)
    assert r.curve.towel_c is not None
    plateau = [t for t, c in zip(r.curve.t_s, r.curve.towel_c, strict=True) if abs(c) < 0.01]
    assert plateau
    assert plateau[-1] - plateau[0] > 60
    assert "towel_frozen" in r.events


def test_towel_rejected_in_bath() -> None:
    with pytest.raises(ValueError, match="air"):
        simulate(replace(towel_setup(), environment=ice_bath()))


@pytest.mark.parametrize(
    ("container", "airflow", "water_g"),
    [
        ("can-12oz", "fan", 5.0),
        ("can-12oz", "typical", 3.0),
        ("pet-500ml", "typical", 5.0),
        ("bottle-22oz", "restricted", 8.0),
    ],
)
def test_small_towels_do_not_crash(container: str, airflow: str, water_g: float) -> None:
    from beverage_chill.environments import freezer as make_freezer

    setup = Setup(
        get_beverage("american-lager"),
        get_container(container),
        make_freezer(-18, airflow),
        21.1,
        towel=Towel(water_g=water_g),
    )
    r = simulate(setup, target_c=0.6, t_end_s=4 * 3600)
    assert r.terminated_by == "target"
    assert r.curve.towel_c is not None
    assert all(-30.0 < c < 25.0 for c in r.curve.towel_c)
