"""Finite ice baths: the NaCl-water liquidus, the bath enthalpy state and the coupled run."""

from dataclasses import replace

import pytest

from beverage_chill import get_beverage, get_container
from beverage_chill.bath import (
    EUTECTIC_C,
    bath_enthalpy_j,
    bath_state,
    liquidus_c,
    salinity_wt_pct,
)
from beverage_chill.environments import (
    LiquidBath,
    bath_sizes,
    finite_bath,
    ice_bath,
    salt_ice_bath,
)
from beverage_chill.model import Setup, capacitance_j_k, simulate, time_to_target_s


def lager_can(env, start_c: float = 21.0) -> Setup:  # type: ignore[no-untyped-def]
    return Setup(get_beverage("american-lager"), get_container("can-12oz"), env, start_c)


@pytest.mark.parametrize("theta", [0.5, 3.4, 10.0, 16.7, 21.0])
def test_liquidus_inverts_bodnar(theta: float) -> None:
    assert liquidus_c(salinity_wt_pct(theta) / 100.0) == pytest.approx(-theta, abs=1e-9)


def test_liquidus_ends() -> None:
    assert liquidus_c(0.0) == 0.0
    assert liquidus_c(0.30) == EUTECTIC_C
    # Bodnar's worked value: ice melting at -3.4 °C means about 5.6 wt% NaCl.
    assert salinity_wt_pct(3.4) == pytest.approx(5.56, abs=0.01)


def test_salt_ice_bath_size_starts_at_its_temperature() -> None:
    env = salt_ice_bath(-10.0, size="bowl")
    assert env.temp_c == pytest.approx(-10.0)
    assert env.ice_kg == 0.5 and env.water_kg == 0.5
    assert env.salt_kg is not None and env.salt_kg > 0
    t, ice = bath_state(env, bath_enthalpy_j(env, env.ice_kg))
    assert t == pytest.approx(-10.0, abs=1e-9) and ice == pytest.approx(0.5, abs=1e-12)


def test_default_baths_stay_unbounded() -> None:
    assert ice_bath().ice_kg is None and salt_ice_bath().ice_kg is None


def test_size_presets_carry_assumptions() -> None:
    sizes = bath_sizes()
    assert set(sizes) == {"bucket", "bowl"}
    assert all(s["assumption"] for s in sizes.values())


def test_huge_bath_matches_unbounded() -> None:
    huge = finite_bath("ice-water", water_kg=1e6, ice_kg=1e6, salt_kg=0.0)
    a = time_to_target_s(lager_can(ice_bath()), 4.4)
    b = time_to_target_s(lager_can(huge), 4.4)
    assert a is not None and b is not None
    # The bath adds a state to the step-size norm, so steps differ a little; 1e-3 is far
    # inside the model's own error.
    assert b == pytest.approx(a, rel=1e-3)


def test_plain_ice_water_stays_at_zero_while_ice_remains() -> None:
    run = simulate(lager_can(ice_bath(size="bucket")), target_c=4.4)
    assert run.curve.medium_c is not None
    assert max(abs(t) for t in run.curve.medium_c) < 1e-9
    assert "ice_melted" not in run.events


def test_bath_warms_after_its_ice_melts() -> None:
    small = finite_bath("ice-water", water_kg=0.5, ice_kg=0.02, salt_kg=0.0)
    run = simulate(lager_can(small), t_end_s=3600.0)
    assert "ice_melted" in run.events
    assert run.curve.medium_c is not None and run.curve.medium_c[-1] > 0.5


def test_dilution_warms_a_salt_bowl_and_slows_the_chill() -> None:
    bowl = salt_ice_bath(-10.0, size="bowl")
    run = simulate(lager_can(bowl), target_c=4.4)
    assert run.curve.medium_c is not None
    assert -10.0 < run.curve.medium_c[-1] < -5.0
    t_bowl = time_to_target_s(lager_can(bowl), 4.4)
    t_open = time_to_target_s(lager_can(salt_ice_bath(-10.0)), 4.4)
    assert t_bowl is not None and t_open is not None and t_bowl > t_open


def test_excess_salt_holds_the_eutectic() -> None:
    # Schulze Grachtrup et al.: 0.25 kg of salt is more than 0.2 kg of water can take.
    env = finite_bath("salt-ice", water_kg=0.2, ice_kg=0.28, salt_kg=0.25)
    assert env.temp_c == pytest.approx(EUTECTIC_C)
    run = simulate(lager_can(env), target_c=4.4)
    assert run.curve.medium_c is not None
    assert max(run.curve.medium_c) == pytest.approx(EUTECTIC_C, abs=1e-9)


def test_energy_is_conserved_between_drink_and_bath() -> None:
    env = salt_ice_bath(-10.0, size="bowl")
    setup = lager_can(env)
    run = simulate(setup, target_c=4.4)
    lost = capacitance_j_k(setup) * (setup.start_c - run.final_c)
    gained = run.extra["bath_enthalpy_end_j"] - run.extra["bath_enthalpy_start_j"]
    assert gained == pytest.approx(lost, rel=1e-6)


def test_ice_with_no_liquid_water_starts_at_zero() -> None:
    from beverage_chill.properties import LATENT_FUSION

    env = finite_bath("ice-water", water_kg=0.0, ice_kg=1.0)
    assert env.temp_c == 0.0
    assert bath_enthalpy_j(env, 1.0) == pytest.approx(-LATENT_FUSION)
    assert bath_state(env, bath_enthalpy_j(env, 1.0)) == pytest.approx((0.0, 1.0))


@pytest.mark.parametrize(
    "build",
    [
        lambda: LiquidBath("ice-water", 0.0, "water", water_kg=2.0, ice_kg=2.0, salt_kg=0.3),
        lambda: replace(ice_bath(size="bucket"), salt_kg=0.3),
        lambda: LiquidBath("salt-ice", -10.0, "brine", water_kg=1.0, ice_kg=1.0),
        lambda: LiquidBath("ice-water", 0.0, "water", water_kg=1.0),
        lambda: LiquidBath("ice-water", 0.0, "water", water_kg=-1.0, ice_kg=1.0),
    ],
    ids=["salt-added", "replaced-salt", "salt-ice-without-salt", "water-without-ice", "negative"],
)
def test_bath_amounts_must_agree_with_its_temperature(build) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValueError):
        build()
