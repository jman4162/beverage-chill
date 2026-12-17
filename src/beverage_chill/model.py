"""Thermal model: a well-mixed beverage, a massless container wall, an optional wet towel.

Heat flows from the beverage through an inside liquid film, the wall, and an outside film (air
convection plus radiation, or bath convection) to the cooling medium. The wall stores no heat of
its own (its heat capacity is lumped with the beverage); its inner and outer temperatures are
solved each step from the flux balance. MODEL.md gives the equations and their sources.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from beverage_chill.beverages import Beverage
from beverage_chill.containers import Container
from beverage_chill.correlations import (
    combine_h,
    h_radiation,
    nu_crossflow,
    nu_horizontal_cylinder,
    nu_vertical,
    rayleigh,
)
from beverage_chill.environments import AirEnvironment, Environment, medium_temp_c
from beverage_chill.integrate import Event, solve
from beverage_chill.properties import FluidProps, air_props, brine_props, water_props

DEFAULT_T_END_S = 6 * 3600.0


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
    """Liquid-side natural convection coefficient, water properties at the film temperature."""
    props = water_props(0.5 * (beverage_c + inner_wall_c))
    return _natural_h(setup, props, beverage_c - inner_wall_c, inside=True)


def outside_convection_h(setup: Setup, surface_c: float) -> float:
    """Outside convection (natural blended with forced), before the placement factor."""
    env = setup.environment
    medium = medium_temp_c(env)
    film = 0.5 * (surface_c + medium)
    if isinstance(env, AirEnvironment):
        props, speed = air_props(film), env.air_speed_m_s
    else:
        props = water_props(film) if env.liquid == "water" else brine_props(film)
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


def solve_wall(setup: Setup, beverage_c: float, outer_fixed_c: float | None = None) -> WallSolution:
    """Steady flux through the inside film, the wall and (without a towel) the outside film.

    With ``outer_fixed_c`` the outer wall sits at that temperature (a towel in perfect contact)
    and there is no outside film.
    """
    c = setup.container
    area = c.heat_transfer_area_m2()
    r_wall = c.wall_resistance_area() / area
    medium = medium_temp_c(setup.environment) if outer_fixed_c is None else outer_fixed_c
    if beverage_c == medium:
        return WallSolution(0.0, beverage_c, beverage_c, math.nan, math.nan)
    t_wi = beverage_c - 0.1 * (beverage_c - medium)
    t_wo = medium + 0.5 * (beverage_c - medium)
    h_i = h_o = math.nan
    q = 0.0
    for _ in range(80):
        h_i = inside_h(setup, beverage_c, t_wi)
        if outer_fixed_c is None:
            h_o = outside_h(setup, t_wo, c.emissivity)
            resistance = 1.0 / (h_i * area) + r_wall + 1.0 / (h_o * area)
        else:
            resistance = 1.0 / (h_i * area) + r_wall
        q = (beverage_c - medium) / resistance
        new_wi = beverage_c - q / (h_i * area)
        new_wo = medium + q / (h_o * area) if outer_fixed_c is None else outer_fixed_c
        change = max(abs(new_wi - t_wi), abs(new_wo - t_wo))
        t_wi = 0.5 * (t_wi + new_wi)
        t_wo = 0.5 * (t_wo + new_wo)
        if change < 1e-7:
            break
    return WallSolution(q, t_wi, t_wo, h_i, h_o)


def simulate(
    setup: Setup,
    *,
    target_c: float | None = None,
    freezing_point_c: float | None = None,
    t_end_s: float = DEFAULT_T_END_S,
) -> SimulationResult:
    """Integrate the beverage temperature until the target, bulk freezing, or ``t_end_s``."""
    if setup.towel is not None:
        raise NotImplementedError("the wet-towel node is not implemented yet")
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


def time_to_target_s(
    setup: Setup, target_c: float, t_end_s: float = DEFAULT_T_END_S
) -> float | None:
    """Seconds to reach ``target_c``; 0 if already there; None if unreachable or not reached."""
    if setup.start_c <= target_c:
        return 0.0
    if target_c <= medium_temp_c(setup.environment):
        return None
    return simulate(setup, target_c=target_c, t_end_s=t_end_s).events.get("target")
