"""User-facing estimates: chill time with a range, freezing risk, method comparison, towel effect."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from beverage_chill.beverages import Beverage, get_beverage
from beverage_chill.containers import Container, get_container
from beverage_chill.environments import (
    AirEnvironment,
    Environment,
    freezer,
    fridge,
    ice_bath,
    load_presets,
    medium_temp_c,
    salt_ice_bath,
)
from beverage_chill.freezing import FREEZE_MARGIN_C, FreezingPoint, freezing_point
from beverage_chill.model import (
    DEFAULT_T_END_S,
    Curve,
    Setup,
    Towel,
    simulate,
    time_to_target_s,
)
from beverage_chill.newton import equivalent_tau_s
from beverage_chill.serving import default_target_c


@dataclass(frozen=True)
class ChillWarning:
    code: str
    message: str


@dataclass(frozen=True)
class ChillEstimate:
    """Result of :func:`estimate`. Temperatures in °C, times in minutes.

    ``range_minutes`` is a sensitivity range over the placement factor (or over airflow presets
    when airflow is unknown), not a statistical interval. Freeze times come from the fast end of
    that range, run past the target.
    """

    beverage: Beverage
    container: Container
    environment: Environment
    start_c: float
    target_c: float
    target_label: str
    minutes: float | None
    range_minutes: tuple[float, float] | None
    check_at_minutes: float | None
    freezing_point: FreezingPoint
    can_freeze: bool
    bulk_freeze_minutes_fast: float | None
    wall_freeze_minutes_fast: float | None
    equivalent_tau_minutes: float | None
    warnings: tuple[ChillWarning, ...]
    curve: Curve


@dataclass(frozen=True)
class MethodTime:
    label: str
    minutes: float | None
    range_minutes: tuple[float, float] | None


@dataclass(frozen=True)
class TowelEffectRow:
    airflow: str
    without_minutes: float | None
    with_minutes: float | None
    change_pct: float | None


SUPERCOOLING_NOTE = (
    "Drinks can supercool below their freezing point and then freeze suddenly when opened or "
    "bumped, so a predicted freezing time is not a safe deadline."
)
TOWEL_NOTE = (
    "The wet-towel model is experimental. It matched Butts & Murillo's bottles in still and low "
    "airflow and overstated the benefit in front of a fan."
)


def _resolve(beverage: str | Beverage, container: str | Container) -> tuple[Beverage, Container]:
    bev = get_beverage(beverage) if isinstance(beverage, str) else beverage
    cont = get_container(container) if isinstance(container, str) else container
    return bev, cont


def _target(bev: Beverage, target_c: float | None) -> tuple[float, str, bool]:
    """Target °C, its label, and whether it came from an assumed serving range."""
    if target_c is not None:
        return target_c, "your target", False
    value, label = default_target_c(bev)
    return value, label, bev.serving_is_assumption


def _check_start(start_c: float, fp: FreezingPoint) -> None:
    if start_c <= fp.celsius:
        raise ValueError(
            f"start temperature {start_c:.1f} °C is at or below the drink's freezing point "
            f"({fp.celsius:.1f} °C)"
        )


def _towel(towel: Towel | bool | None) -> Towel | None:
    if towel is True:
        return Towel()
    if towel is False or towel is None:
        return None
    return towel


def _range_setups(setup: Setup) -> tuple[Setup, Setup]:
    """(fast, slow) setups at the ends of the sensitivity range."""
    env = setup.environment
    if isinstance(env, AirEnvironment) and env.kind == "freezer" and env.airflow == "unknown":
        # Span the fan and restricted presets, scaled by any factor the caller set in place of
        # the typical preset's.
        presets = load_presets()
        scale = env.placement_factor / presets["typical"].placement_factor
        fast_env: Environment = replace(
            freezer(env.air_temp_c, "fan", presets["fan"].placement_factor * scale),
            relative_humidity=env.relative_humidity,
        )
        slow_env: Environment = replace(
            freezer(env.air_temp_c, "restricted", presets["restricted"].placement_factor * scale),
            relative_humidity=env.relative_humidity,
        )
    else:
        f, spread = env.placement_factor, env.range_factor
        fast_env = replace(env, placement_factor=f * (1.0 + spread))
        slow_env = replace(env, placement_factor=f * (1.0 - spread))
    return replace(setup, environment=fast_env), replace(setup, environment=slow_env)


def _minutes(seconds: float | None) -> float | None:
    return None if seconds is None else seconds / 60.0


def _check_at(low_minutes: float) -> float:
    """The fast end of the range rounded down: to 5 min from 10 min, to 1 min from 1 min, else to
    0.1 min. Never later than ``low_minutes``."""
    if low_minutes >= 10.0:
        step = 5.0
    elif low_minutes >= 1.0:
        step = 1.0
    else:
        step = 0.1
    value = round(math.floor(low_minutes / step + 1e-9) * step, 1)
    if value > low_minutes:
        value -= step
    return value if value > 0.0 else low_minutes


def _time_range(setup: Setup, target_c: float) -> tuple[float | None, float | None]:
    fast, slow = _range_setups(setup)
    return (
        _minutes(time_to_target_s(fast, target_c)),
        _minutes(time_to_target_s(slow, target_c)),
    )


def estimate(
    beverage: str | Beverage,
    container: str | Container,
    start_c: float,
    *,
    target_c: float | None = None,
    environment: Environment | None = None,
    towel: Towel | bool = False,
    orientation: str = "upright",
) -> ChillEstimate:
    """How long until the drink reaches ``target_c`` (default: bottom of its serving range)."""
    bev, cont = _resolve(beverage, container)
    env = freezer() if environment is None else environment
    fp = freezing_point(bev)
    _check_start(start_c, fp)
    target, target_label, assumed = _target(bev, target_c)
    setup = Setup(bev, cont, env, start_c, towel=_towel(towel), orientation=orientation)
    medium = medium_temp_c(env)
    can_freeze = medium < fp.celsius
    warnings: list[ChillWarning] = []
    if assumed:
        warnings.append(
            ChillWarning(
                "assumed_serving_range",
                f"No published serving temperature for {bev.label}; the default target is an "
                "assumption. Give a target to override it.",
            )
        )
    if setup.towel is not None:
        warnings.append(ChillWarning("towel_experimental", TOWEL_NOTE))
    below_freezing = can_freeze and target <= fp.celsius
    if fp.celsius < target < fp.celsius + FREEZE_MARGIN_C:
        warnings.append(
            ChillWarning(
                "target_near_freezing",
                "The target is within 1 °C of the drink's freezing point.",
            )
        )
    if can_freeze:
        warnings.append(
            ChillWarning(
                "can_freeze",
                "This environment is colder than the drink's freezing point, so the drink can "
                f"freeze if left too long. {SUPERCOOLING_NOTE}",
            )
        )

    minutes: float | None
    range_minutes: tuple[float, float] | None = None
    low: float | None = None
    tau: float | None = None
    if start_c <= target:
        minutes = 0.0
        warnings.append(
            ChillWarning("already_cold", "The drink is already at or below the target.")
        )
        curve = Curve((0.0,), (start_c,), (start_c,))
    elif below_freezing:
        minutes = None
        warnings.append(
            ChillWarning(
                "below_freezing",
                "The target is at or below the drink's freezing point, so the drink would start "
                "to freeze before reaching it. The model does not follow a freezing drink.",
            )
        )
        curve = simulate(setup, freezing_point_c=fp.celsius, t_end_s=DEFAULT_T_END_S).curve
    elif target <= medium:
        minutes = None
        warnings.append(
            ChillWarning(
                "unreachable",
                "The target is at or below the temperature of the cooling medium, so the drink "
                "approaches it but never reaches it.",
            )
        )
        curve = simulate(setup, t_end_s=DEFAULT_T_END_S).curve
    else:
        run = simulate(setup, target_c=target, t_end_s=DEFAULT_T_END_S)
        curve = run.curve
        minutes = _minutes(run.events.get("target"))
        if minutes is None:
            warnings.append(
                ChillWarning(
                    "not_reached",
                    f"The drink does not reach the target within {DEFAULT_T_END_S / 3600:.0f} "
                    "hours.",
                )
            )
        else:
            tau = equivalent_tau_s(minutes * 60.0, start_c, target, medium) / 60.0
        low, high = _time_range(setup, target)
        if low is not None and high is not None:
            range_minutes = (low, high)

    bulk_fast = wall_fast = None
    if can_freeze:
        fast, _ = _range_setups(setup)
        run_fast = simulate(fast, freezing_point_c=fp.celsius, t_end_s=DEFAULT_T_END_S)
        bulk_fast = _minutes(run_fast.events.get("bulk_freeze"))
        wall_fast = _minutes(run_fast.events.get("wall_freeze"))
        reference = low if low is not None else minutes
        if (
            not below_freezing
            and wall_fast is not None
            and (reference is None or wall_fast < reference)
        ):
            warnings.append(
                ChillWarning(
                    "wall_ice",
                    "Ice can start forming on the inside wall before the drink reaches the "
                    "target (fast end of the range).",
                )
            )

    return ChillEstimate(
        beverage=bev,
        container=cont,
        environment=env,
        start_c=start_c,
        target_c=target,
        target_label=target_label,
        minutes=minutes,
        range_minutes=range_minutes,
        check_at_minutes=None if low is None else _check_at(low),
        freezing_point=fp,
        can_freeze=can_freeze,
        bulk_freeze_minutes_fast=bulk_fast,
        wall_freeze_minutes_fast=wall_fast,
        equivalent_tau_minutes=tau,
        warnings=tuple(warnings),
        curve=curve,
    )


def compare_methods(
    beverage: str | Beverage,
    container: str | Container,
    start_c: float,
    *,
    target_c: float | None = None,
    freezer_temp_c: float = -18.0,
) -> list[MethodTime]:
    """Time to target in a freezer (airflow unknown), a 4 °C fridge, ice water and salt-ice."""
    bev, cont = _resolve(beverage, container)
    fp = freezing_point(bev)
    _check_start(start_c, fp)
    target, _, _ = _target(bev, target_c)
    methods: list[tuple[str, Environment]] = [
        ("Freezer", freezer(freezer_temp_c)),
        ("Fridge", fridge()),
        ("Ice water", ice_bath()),
        ("Salt-ice bath", salt_ice_bath()),
    ]
    out: list[MethodTime] = []
    for label, env in methods:
        if target <= fp.celsius:
            # Any method that gets there has frozen the drink first.
            out.append(MethodTime(label, None, None))
            continue
        setup = Setup(bev, cont, env, start_c)
        minutes = _minutes(time_to_target_s(setup, target))
        low, high = _time_range(setup, target) if minutes else (None, None)
        span = (low, high) if low is not None and high is not None else None
        out.append(MethodTime(label, minutes, span))
    return out


def towel_effect(
    beverage: str | Beverage,
    container: str | Container,
    start_c: float,
    *,
    target_c: float | None = None,
    freezer_temp_c: float = -18.0,
    towel: Towel | None = None,
) -> list[TowelEffectRow]:
    """Freezer time with and without a wet towel at each airflow preset (experimental)."""
    bev, cont = _resolve(beverage, container)
    _check_start(start_c, freezing_point(bev))
    target, _, _ = _target(bev, target_c)
    wrap = Towel() if towel is None else towel
    rows: list[TowelEffectRow] = []
    for airflow in ("restricted", "typical", "fan"):
        setup = Setup(bev, cont, freezer(freezer_temp_c, airflow), start_c)
        without = _minutes(time_to_target_s(setup, target))
        with_towel = _minutes(time_to_target_s(replace(setup, towel=wrap), target))
        change = (
            100.0 * (with_towel - without) / without if without and with_towel is not None else None
        )
        rows.append(TowelEffectRow(airflow, without, with_towel, change))
    return rows
