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
from beverage_chill.model import (
    Setup,
    capacitance_j_k,
    inside_h,
    simulate,
    solve_wall,
    time_to_target_s,
)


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


def test_wall_freeze_reported_when_wall_starts_frozen() -> None:
    from beverage_chill.environments import salt_ice_bath
    from beverage_chill.freezing import freezing_point

    lager = get_beverage("american-lager")
    setup = Setup(lager, get_container("can-12oz"), salt_ice_bath(-10), 8.0)
    fp = freezing_point(lager).celsius
    assert solve_wall(setup, 8.0).inner_wall_c < fp
    r = simulate(setup, freezing_point_c=fp, t_end_s=600)
    assert r.events["wall_freeze"] == 0.0


@pytest.mark.parametrize(
    ("container", "env_name", "lo", "hi", "max_jumps"),
    [
        ("can-12oz", "salt", 11.0, 12.0, 0),
        ("can-12oz-sleek", "fan", 5.5, 6.5, 0),
        ("can-12oz", "salt", 2.0, 7.0, 0),
        ("can-12oz", "ice", 4.0, 13.0, 0),
        ("bottle-12oz", "ice", 4.0, 14.0, 0),
    ],
)
def test_wall_solution_converges_without_oscillation(
    container: str, env_name: str, lo: float, hi: float, max_jumps: int
) -> None:
    from beverage_chill.environments import ice_bath, salt_ice_bath
    from beverage_chill.model import outside_h

    env = {"salt": salt_ice_bath(-10), "ice": ice_bath(), "fan": freezer(-18, "fan")}[env_name]
    setup = Setup(get_beverage("american-lager"), get_container(container), env, 21.0)
    c = setup.container
    area = c.heat_transfer_area_m2()
    medium = {"salt": -10.0, "ice": 0.0, "fan": -18.0}[env_name]
    # 0.01 °C steps: coarser steps count the steep but continuous rise just past a root switch
    # as a second jump.
    temps = [lo + 0.01 * i for i in range(round((hi - lo) / 0.01) + 1)]
    qs = []
    for t in temps:
        w = solve_wall(setup, t)
        assert solve_wall(setup, t) == w  # deterministic
        inside = inside_h(setup, t, w.inner_wall_c) * area * (t - w.inner_wall_c)
        outside = outside_h(setup, w.outer_wall_c, c.emissivity) * area * (w.outer_wall_c - medium)
        assert inside == pytest.approx(w.q_w, rel=1e-6)
        assert outside == pytest.approx(w.q_w, rel=1e-6)  # converged flux balance
        qs.append(w.q_w)
    # v0.1 evaluated buoyancy with β at the film's mean temperature, which gave the balance two
    # roots near water's density maximum and made the flux jump once or twice. The largest
    # density difference across the film gives one root, so the flux has no jumps.
    jumps = sum(abs(b - a) > 0.05 * max(abs(a), abs(b)) for a, b in pairwise(qs))
    assert jumps <= max_jumps, qs


def test_water_film_buoyancy_is_the_density_difference_away_from_the_maximum() -> None:
    from beverage_chill.properties import water_density, water_film_beta

    rho = water_density(15.0)
    beta = water_film_beta(20.0, 10.0, rho)
    assert beta * rho * 10.0 == pytest.approx(water_density(10.0) - water_density(20.0))


def test_water_film_buoyancy_uses_the_density_maximum_inside_the_film() -> None:
    from beverage_chill.properties import WATER_DENSITY_MAX_C, water_density, water_film_beta

    rho = water_density(4.0)
    beta = water_film_beta(8.0, 0.0, rho)
    expected = water_density(WATER_DENSITY_MAX_C) - water_density(8.0)
    assert beta * rho * 8.0 == pytest.approx(expected)
    # Colder wall, same bulk: the buoyancy never shrinks, which keeps the wall balance single-rooted.
    assert water_film_beta(8.0, -1.0, rho) * 9.0 >= beta * 8.0 * (1.0 - 1e-12)


def _balance_roots(setup: Setup, beverage_c: float, n: int = 300) -> int:
    from beverage_chill.environments import medium_temp_c
    from beverage_chill.model import outside_h

    c = setup.container
    area = c.heat_transfer_area_m2()
    r_wall = max(c.wall_resistance_area() / area, 1e-12)
    sink = medium_temp_c(setup.environment)

    def f(t_wi: float) -> float:
        q_i = inside_h(setup, beverage_c, t_wi) * area * (beverage_c - t_wi)
        t_wo = t_wi - q_i * r_wall
        return q_i - outside_h(setup, t_wo, c.emissivity) * area * (t_wo - sink)

    xs = [sink + (beverage_c - sink) * i / n for i in range(1, n)]
    vals = [f(x) for x in xs]
    return sum(1 for a, b in pairwise(vals) if a * b < 0)


@pytest.mark.parametrize("container", ["can-12oz", "can-12oz-sleek", "bottle-12oz", "pet-2l"])
@pytest.mark.parametrize("env_name", ["ice", "salt", "fan"])
@pytest.mark.parametrize("orientation", ["upright", "lying"])
def test_wall_balance_has_one_root(container: str, env_name: str, orientation: str) -> None:
    from beverage_chill.environments import ice_bath, salt_ice_bath

    env = {"ice": ice_bath(), "salt": salt_ice_bath(-10), "fan": freezer(-18, "fan")}[env_name]
    setup = Setup(
        get_beverage("american-lager"),
        get_container(container),
        env,
        21.0,
        orientation=orientation,
    )
    temps = [0.5 + 0.25 * i for i in range(60)]
    multi = [t for t in temps if _balance_roots(setup, t) > 1]
    assert multi == []


def test_water_film_buoyancy_is_continuous_at_the_property_floor() -> None:
    # Properties stop at -5 °C. With the wall below that, buoyancy must neither vanish as the drink
    # nears -5 °C nor jump when it passes: both sides match the plain coefficient at -5 °C.
    from beverage_chill.properties import WATER_PROPS_MIN_C, water_film_beta, water_props

    floor = water_props(WATER_PROPS_MIN_C)
    above = water_film_beta(WATER_PROPS_MIN_C + 1e-6, -8.0, floor.rho)
    below = water_film_beta(WATER_PROPS_MIN_C - 1e-6, -8.0, floor.rho)
    assert above == pytest.approx(floor.beta, rel=1e-3)
    assert below == pytest.approx(floor.beta, rel=1e-3)
