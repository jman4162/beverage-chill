"""Thermal model: a well-mixed beverage, a massless container wall, an optional wet towel.

Heat flows from the beverage through an inside liquid film, the wall, and an outside film (air
convection plus radiation, or bath convection) to the cooling medium. The wall stores no heat of
its own (its heat capacity is lumped with the beverage); its inner and outer temperatures are
solved each step from the flux balance. MODEL.md gives the equations and their sources.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from beverage_chill.bath import bath_enthalpy_j, bath_state, ice_free_enthalpy_j
from beverage_chill.beverages import Beverage
from beverage_chill.containers import Container, get_material
from beverage_chill.correlations import (
    combine_h,
    h_mass,
    h_radiation,
    nu_crossflow,
    nu_horizontal_cylinder,
    nu_vertical,
    rayleigh,
)
from beverage_chill.environments import AirEnvironment, Environment, LiquidBath, medium_temp_c
from beverage_chill.integrate import Event, solve
from beverage_chill.properties import (
    CP_ICE,
    CP_WATER,
    LATENT_FUSION,
    FluidProps,
    air_props,
    brine_props,
    latent_vaporization,
    lewis_number,
    vapor_density_ice,
    vapor_density_water,
    water_film_beta,
    water_props,
)

DEFAULT_T_END_S = 6 * 3600.0
TOWEL_CLAMP_C = (-100.0, 100.0)
"""Bounds on the towel temperature used inside the right-hand side (see ``_simulate_towel``)."""


@dataclass(frozen=True)
class Towel:
    """A wet paper towel wrapped around the container.

    ``water_g=None`` means a water layer ``layer_thickness_m`` thick over the wrapped area; 0.73 mm
    is the towel thickness in Butts & Murillo's model. Paper mass and emissivity are assumptions.
    """

    water_g: float | None = None
    paper_g: float = 3.0
    layer_thickness_m: float = 0.73e-3
    emissivity: float = 0.95

    def resolved_water_g(self, container: Container) -> float:
        if self.water_g is not None:
            return self.water_g
        return self.layer_thickness_m * wrapped_area_m2(container) * 1000.0 * 1000.0


@dataclass(frozen=True)
class Setup:
    beverage: Beverage
    container: Container
    environment: Environment
    start_c: float
    towel: Towel | None = None
    orientation: str = "upright"
    h_m_uses_placement: bool = True


@dataclass(frozen=True)
class Curve:
    t_s: tuple[float, ...]
    beverage_c: tuple[float, ...]
    inner_wall_c: tuple[float, ...]
    towel_c: tuple[float, ...] | None = None
    medium_c: tuple[float, ...] | None = None


@dataclass(frozen=True)
class SimulationResult:
    curve: Curve
    events: dict[str, float]
    terminated_by: str | None
    final_c: float
    extra: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class WallSolution:
    q_w: float
    inner_wall_c: float
    outer_wall_c: float
    h_inside: float
    h_outside: float


def wrapped_area_m2(container: Container) -> float:
    """Area a towel covers: the wetted side plus the base."""
    return container.side_area_m2() + container.end_area_m2()


def capacitance_j_k(setup: Setup) -> float:
    """Heat capacity of beverage plus container (J/K)."""
    bev = setup.beverage.mass_kg(setup.container.volume_ml) * setup.beverage.cp()
    return bev + setup.container.wall_heat_capacity_j_k()


def _natural_h(setup: Setup, props: FluidProps, delta_t: float, inside: bool) -> float:
    c = setup.container
    if setup.orientation == "lying":
        d = c.inner_diameter_m() if inside else c.outer_diameter_m()
        return (
            nu_horizontal_cylinder(rayleigh(props.beta, delta_t, d, props), props.pr) * props.k / d
        )
    length = c.liquid_height_m()
    return nu_vertical(rayleigh(props.beta, delta_t, length, props), props.pr) * props.k / length


def inside_h(setup: Setup, beverage_c: float, inner_wall_c: float) -> float:
    """Liquid-side natural convection coefficient: water properties at the film temperature,
    buoyancy from the largest density difference across the film (:func:`water_film_beta`)."""
    props = water_props(0.5 * (beverage_c + inner_wall_c))
    props = replace(props, beta=water_film_beta(beverage_c, inner_wall_c, props.rho))
    return _natural_h(setup, props, beverage_c - inner_wall_c, inside=True)


def outside_convection_h(setup: Setup, surface_c: float) -> float:
    """Outside convection (natural blended with forced), before the placement factor."""
    env = setup.environment
    medium = medium_temp_c(env)
    film = 0.5 * (surface_c + medium)
    if isinstance(env, AirEnvironment):
        props, speed = air_props(film), env.air_speed_m_s
    else:
        if env.liquid == "water":
            props = water_props(film)
            props = replace(props, beta=water_film_beta(medium, surface_c, props.rho))
        else:
            props = brine_props(film)
        speed = env.stirred_m_s
    h_nat = _natural_h(setup, props, surface_c - medium, inside=False)
    if speed <= 0:
        return h_nat
    d = setup.container.outer_diameter_m()
    h_forced = nu_crossflow(speed * d / props.nu, props.pr) * props.k / d
    return combine_h(h_nat, h_forced)


def outside_h(setup: Setup, surface_c: float, emissivity: float) -> float:
    """Total outside coefficient including radiation (air only) and the placement factor."""
    env = setup.environment
    h = outside_convection_h(setup, surface_c)
    if isinstance(env, AirEnvironment):
        h += h_radiation(surface_c, env.air_temp_c, emissivity)
    return env.placement_factor * h


def solve_wall(
    setup: Setup,
    beverage_c: float,
    outer_fixed_c: float | None = None,
    area_m2: float | None = None,
) -> WallSolution:
    """Steady flux through the inside film, the wall and (without a towel) the outside film.

    With ``outer_fixed_c`` the outer wall sits at that temperature (a towel in perfect contact)
    and there is no outside film. ``area_m2`` defaults to the container's heat-transfer area.

    The inner wall temperature is found by a bracketing root search (Illinois method) on the
    flux balance, which stays monotone even near water's density maximum where the inside film
    coefficient changes quickly.
    """
    c = setup.container
    area = c.heat_transfer_area_m2() if area_m2 is None else area_m2
    r_wall = max(c.wall_resistance_area() / area, 1e-12)
    sink = medium_temp_c(setup.environment) if outer_fixed_c is None else outer_fixed_c
    if beverage_c == sink or area <= 0.0:
        return WallSolution(0.0, beverage_c, beverage_c, math.nan, math.nan)

    def balance(t_wi: float) -> tuple[float, float, float, float, float]:
        h_i = inside_h(setup, beverage_c, t_wi)
        q_i = h_i * area * (beverage_c - t_wi)
        if outer_fixed_c is None:
            t_wo = t_wi - q_i * r_wall
            h_o = outside_h(setup, t_wo, c.emissivity)
            q_o = h_o * area * (t_wo - sink)
        else:
            t_wo, h_o = outer_fixed_c, math.nan
            q_o = (t_wi - t_wo) / r_wall
        return q_i - q_o, q_i, t_wo, h_i, h_o

    a, b = sink, beverage_c
    fa, fb = balance(a)[0], balance(b)[0]
    best = balance(b)
    x = b
    for _ in range(100):
        if fa == fb:
            break
        x_new = b - fb * (b - a) / (fb - fa)
        best = balance(x_new)
        fx = best[0]
        if fx == 0.0 or abs(x_new - x) < 1e-11 * (1.0 + abs(x_new)):
            x = x_new
            break
        x = x_new
        if fx * fb < 0.0:
            a, fa = b, fb
        else:
            fa *= 0.5
        b, fb = x_new, fx
    _, q, t_wo, h_i, h_o = best
    return WallSolution(q, x, t_wo, h_i, h_o)


def simulate(
    setup: Setup,
    *,
    target_c: float | None = None,
    freezing_point_c: float | None = None,
    t_end_s: float = DEFAULT_T_END_S,
) -> SimulationResult:
    """Integrate the beverage temperature until the target, bulk freezing, or ``t_end_s``."""
    if setup.towel is not None:
        if not isinstance(setup.environment, AirEnvironment):
            raise ValueError(
                "a wet towel only applies in air (freezer, fridge or room); remove it for a bath"
            )
        if setup.towel.paper_g > 0 or setup.towel.resolved_water_g(setup.container) > 0:
            return _simulate_towel(
                setup, setup.environment, setup.towel, target_c, freezing_point_c, t_end_s
            )
        setup = replace(setup, towel=None)
    env = setup.environment
    if isinstance(env, LiquidBath) and env.ice_kg is not None:
        return _simulate_bath(setup, env, target_c, freezing_point_c, t_end_s)
    capacitance = capacitance_j_k(setup)

    def rhs(t: float, y: Sequence[float]) -> list[float]:
        return [-solve_wall(setup, y[0]).q_w / capacitance]

    events: list[Event] = []
    if target_c is not None:
        events.append(Event("target", lambda t, y: y[0] - target_c, terminal=True))
    if freezing_point_c is not None:
        fp = freezing_point_c
        events.append(Event("wall_freeze", lambda t, y: solve_wall(setup, y[0]).inner_wall_c - fp))
        events.append(Event("bulk_freeze", lambda t, y: y[0] - fp, terminal=True))

    sol = solve(rhs, [setup.start_c], t_end_s, events=events, atol=1e-5, max_step=60.0)
    beverage = tuple(y[0] for y in sol.y)
    walls = tuple(solve_wall(setup, b).inner_wall_c for b in beverage)
    curve = Curve(t_s=sol.t, beverage_c=beverage, inner_wall_c=walls)
    return SimulationResult(curve, sol.events, sol.terminated_by, beverage[-1])


def _simulate_bath(
    setup: Setup,
    env: LiquidBath,
    target_c: float | None,
    freezing_point_c: float | None,
    t_end_s: float,
) -> SimulationResult:
    """Drink and finite bath. State: [T_b °C, H_bath J]; the bath gains what the drink loses."""
    capacitance = capacitance_j_k(setup)
    assert env.ice_kg is not None
    h_start = bath_enthalpy_j(env, env.ice_kg)
    h_melted = ice_free_enthalpy_j(env)

    def at(y: Sequence[float]) -> Setup:
        # The bath at this instant, held at its current temperature (no amounts, so no
        # equilibrium check against the starting state).
        bath_c, _ = bath_state(env, y[1])
        now = replace(env, temp_c=bath_c, water_kg=None, ice_kg=None, salt_kg=None)
        return replace(setup, environment=now)

    def rhs(t: float, y: Sequence[float]) -> list[float]:
        q = solve_wall(at(y), y[0]).q_w
        return [-q / capacitance, q]

    events: list[Event] = []
    if target_c is not None:
        events.append(Event("target", lambda t, y: y[0] - target_c, terminal=True))
    if freezing_point_c is not None:
        fp = freezing_point_c
        events.append(Event("wall_freeze", lambda t, y: solve_wall(at(y), y[0]).inner_wall_c - fp))
        events.append(Event("bulk_freeze", lambda t, y: y[0] - fp, terminal=True))
    events.append(Event("ice_melted", lambda t, y: y[1] - h_melted, direction=1))

    sol = solve(
        rhs, [setup.start_c, h_start], t_end_s, events=events, atol=[1e-5, 1e-2], max_step=60.0
    )
    beverage = tuple(y[0] for y in sol.y)
    walls = tuple(solve_wall(at(y), y[0]).inner_wall_c for y in sol.y)
    media = tuple(bath_state(env, y[1])[0] for y in sol.y)
    curve = Curve(t_s=sol.t, beverage_c=beverage, inner_wall_c=walls, medium_c=media)
    h_end = sol.y[-1][1]
    extra = {
        "bath_enthalpy_start_j": h_start,
        "bath_enthalpy_end_j": h_end,
        "bath_ice_end_kg": bath_state(env, h_end)[1],
    }
    return SimulationResult(curve, sol.events, sol.terminated_by, beverage[-1], extra)


def towel_state(
    enthalpy_j: float, water_kg: float, paper_kg: float, paper_cp: float
) -> tuple[float, float]:
    """Towel temperature (°C) and liquid fraction from its enthalpy.

    Enthalpy is relative to liquid water and paper at 0 °C, so the towel sits at 0 °C while its
    water freezes (enthalpy between −m_w·L_f and 0).
    """
    latent = water_kg * LATENT_FUSION
    if enthalpy_j >= 0.0:
        c_liquid = paper_kg * paper_cp + water_kg * CP_WATER
        return (enthalpy_j / c_liquid if c_liquid > 0 else 0.0), 1.0
    if enthalpy_j >= -latent:
        return 0.0, 1.0 + enthalpy_j / latent
    c_solid = paper_kg * paper_cp + water_kg * CP_ICE
    return (enthalpy_j + latent) / c_solid, 0.0


@dataclass(frozen=True)
class _TowelFluxes:
    wall: WallSolution
    q_lid: float
    towel_c: float
    liquid_fraction: float
    evaporation_kg_s: float
    d_enthalpy: float


def _simulate_towel(
    setup: Setup,
    env: AirEnvironment,
    towel: Towel,
    target_c: float | None,
    freezing_point_c: float | None,
    t_end_s: float,
) -> SimulationResult:
    """Beverage, wall and wet-towel enthalpy node. State: [T_b °C, H_towel J, water g]."""
    container = setup.container
    capacitance = capacitance_j_k(setup)
    paper_kg = towel.paper_g / 1000.0
    paper_cp = get_material("paper").cp
    water0_g = towel.resolved_water_g(container)
    wrapped = wrapped_area_m2(container)
    lid = container.end_area_m2() if container.metal_lid else 0.0
    t_air = env.air_temp_c
    saturated = vapor_density_ice(t_air) if t_air < 0.0 else vapor_density_water(t_air)
    air_vapor = env.relative_humidity * saturated
    f = env.placement_factor

    def fluxes(y: Sequence[float]) -> _TowelFluxes:
        beverage_c, enthalpy, water_g = y
        water_kg = max(water_g, 0.0) / 1000.0
        towel_c, phi = towel_state(enthalpy, water_kg, paper_kg, paper_cp)
        # A trial integration stage can overshoot far outside the physical range once the towel
        # has frozen and its heat capacity is small. Keep property evaluations finite; the step's
        # error estimate then rejects the stage.
        towel_c = min(max(towel_c, TOWEL_CLAMP_C[0]), TOWEL_CLAMP_C[1])
        wall = solve_wall(setup, beverage_c, outer_fixed_c=towel_c, area_m2=wrapped)
        q_lid = solve_wall(setup, beverage_c, area_m2=lid).q_w if lid > 0 else 0.0
        h_conv = outside_convection_h(setup, towel_c)
        h_out = f * (h_conv + h_radiation(towel_c, t_air, towel.emissivity))
        q_out = h_out * wrapped * (towel_c - t_air)
        evaporation = 0.0
        if water_kg > 0.0:
            film = 0.5 * (towel_c + t_air)
            h_m = h_mass(
                f * h_conv if setup.h_m_uses_placement else h_conv,
                air_props(film),
                lewis_number(film),
            )
            surface = vapor_density_water(towel_c) if phi > 0.0 else vapor_density_ice(towel_c)
            evaporation = h_m * wrapped * max(0.0, surface - air_vapor)
        latent = latent_vaporization(towel_c) + (1.0 - phi) * LATENT_FUSION
        if phi >= 1.0:
            h_removed = CP_WATER * towel_c
        elif phi <= 0.0:
            h_removed = CP_ICE * towel_c - LATENT_FUSION
        else:
            h_removed = -(1.0 - phi) * LATENT_FUSION
        d_enthalpy = wall.q_w - q_out - evaporation * (latent + h_removed)
        return _TowelFluxes(wall, q_lid, towel_c, phi, evaporation, d_enthalpy)

    def rhs(t: float, y: Sequence[float]) -> list[float]:
        fl = fluxes(y)
        return [
            -(fl.wall.q_w + fl.q_lid) / capacitance,
            fl.d_enthalpy,
            -1000.0 * fl.evaporation_kg_s,
        ]

    events: list[Event] = []
    if target_c is not None:
        events.append(Event("target", lambda t, y: y[0] - target_c, terminal=True))
    if freezing_point_c is not None:
        fp = freezing_point_c
        events.append(Event("wall_freeze", lambda t, y: fluxes(y).wall.inner_wall_c - fp))
        events.append(Event("bulk_freeze", lambda t, y: y[0] - fp, terminal=True))
    if water0_g > 0.0:
        events.append(
            Event("towel_frozen", lambda t, y: y[1] + max(y[2], 0.0) / 1000.0 * LATENT_FUSION)
        )
        events.append(Event("towel_dry", lambda t, y: y[2]))

    water0_kg = water0_g / 1000.0
    enthalpy0 = (paper_kg * paper_cp + water0_kg * CP_WATER) * setup.start_c
    sol = solve(
        rhs,
        [setup.start_c, enthalpy0, water0_g],
        t_end_s,
        events=events,
        atol=[1e-5, 1e-2, 1e-7],
        max_step=20.0,
    )
    states = [fluxes(y) for y in sol.y]
    curve = Curve(
        t_s=sol.t,
        beverage_c=tuple(y[0] for y in sol.y),
        inner_wall_c=tuple(s.wall.inner_wall_c for s in states),
        towel_c=tuple(s.towel_c for s in states),
    )
    final_water = max(sol.y[-1][2], 0.0)
    extra = {
        "towel_water_g": water0_g,
        "evaporated_g": water0_g - final_water,
        "towel_final_c": states[-1].towel_c,
    }
    return SimulationResult(curve, sol.events, sol.terminated_by, sol.y[-1][0], extra)


def time_to_target_s(
    setup: Setup, target_c: float, t_end_s: float = DEFAULT_T_END_S
) -> float | None:
    """Seconds to reach ``target_c``; 0 if already there; None if unreachable or not reached."""
    if setup.start_c <= target_c:
        return 0.0
    if target_c <= medium_temp_c(setup.environment):
        return None
    return simulate(setup, target_c=target_c, t_end_s=t_end_s).events.get("target")
