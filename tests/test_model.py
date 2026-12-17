from dataclasses import replace
from itertools import pairwise

import pytest

from beverage_chill.beverages import get_beverage
from beverage_chill.containers import get_container
from beverage_chill.environments import (
    Environment,
    describe,
    freezer,
    fridge,
    ice_bath,
    load_presets,
    medium_temp_c,
    salt_ice_bath,
)
from beverage_chill.model import Setup, capacitance_j_k, simulate, time_to_target_s


def setup_for(
    container: str = "can-12oz",
    env: Environment | None = None,
    bev: str = "american-lager",
    start: float = 21.1,
) -> Setup:
    return Setup(get_beverage(bev), get_container(container), env or freezer(-18, "typical"), start)


def t(**kw: object) -> float:
    result = time_to_target_s(setup_for(**kw), 5.0)  # type: ignore[arg-type]
    assert result is not None
    return result


def test_presets_and_factories() -> None:
    presets = load_presets()
    assert set(presets) == {"restricted", "typical", "fan"}
    assert freezer(-18).airflow == "unknown"
    assert freezer(-18).air_speed_m_s == presets["typical"].air_speed_m_s
    assert freezer(-18, 1.5).airflow == "custom"
    assert freezer(-18, "fan", placement_factor=0.5).placement_factor == 0.5
    assert medium_temp_c(ice_bath()) == 0.0
    assert medium_temp_c(fridge()) == 4.0
    assert "freezer" in describe(freezer(-17.78), "F") and "0°F" in describe(freezer(-17.78), "F")
    with pytest.raises(ValueError):
        freezer(-18, "breezy")
    with pytest.raises(ValueError):
        freezer(-18, -1.0)


def test_capacitance_includes_container() -> None:
    s = setup_for()
    bev = s.beverage.mass_kg(355) * s.beverage.cp()
    assert capacitance_j_k(s) == pytest.approx(bev + 0.013 * 900)


def test_monotonic_and_bounded() -> None:
    r = simulate(setup_for(), t_end_s=4 * 3600)
    temps = r.curve.beverage_c
    assert all(a >= b for a, b in pairwise(temps))
    assert min(temps) > -18
    assert all(w <= b + 1e-9 for w, b in zip(r.curve.inner_wall_c, temps, strict=True))
    assert r.final_c == temps[-1]
    assert r.extra == {}


def test_physical_orderings() -> None:
    assert t(env=freezer(-18, "fan")) < t(env=freezer(-18, "typical"))
    assert t(env=freezer(-18, "typical")) < t(env=freezer(-18, "restricted"))
    assert t(env=salt_ice_bath(-10)) < t(env=ice_bath()) < t(env=freezer(-18, "typical"))
    assert t(container="can-12oz") < t(container="can-16oz")
    assert t(container="can-12oz") < t(container="bottle-12oz-stubby")
    assert t(env=freezer(-25, "typical")) < t(env=freezer(-18, "typical"))


def test_can_versus_bottle() -> None:
    # In air the outside film dominates, so a long-neck and a can come out close; in an ice bath
    # the glass wall matters and the can is clearly faster.
    can_air, bottle_air = t(container="can-12oz"), t(container="bottle-12oz")
    assert abs(bottle_air / can_air - 1) < 0.1
    can_ice = t(container="can-12oz", env=ice_bath())
    bottle_ice = t(container="bottle-12oz", env=ice_bath())
    assert bottle_ice > 1.2 * can_ice


def test_ice_bath_cannot_go_below_zero() -> None:
    assert time_to_target_s(setup_for(env=ice_bath()), 0.0) is None
    r = simulate(setup_for(env=ice_bath()), t_end_s=7200)
    assert min(r.curve.beverage_c) >= 0.0


def test_already_at_target() -> None:
    assert time_to_target_s(setup_for(start=4.0), 5.0) == 0.0


def test_freeze_events() -> None:
    r = simulate(setup_for(env=salt_ice_bath(-16)), freezing_point_c=-2.0, t_end_s=3600)
    assert "wall_freeze" in r.events
    assert r.terminated_by == "bulk_freeze"
    assert r.events["wall_freeze"] < r.events["bulk_freeze"]


def test_lying_is_close_to_upright() -> None:
    up = time_to_target_s(setup_for(), 5.0)
    lying = time_to_target_s(replace(setup_for(), orientation="lying"), 5.0)
    assert up is not None and lying is not None
    assert abs(lying / up - 1) < 0.3
