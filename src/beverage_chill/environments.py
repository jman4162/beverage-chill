"""Cooling environments: still or moving air (freezer, fridge, room) and liquid baths."""

from __future__ import annotations

import math
from dataclasses import dataclass

from beverage_chill._data import load_json
from beverage_chill.bath import EUTECTIC_C, check_amounts, salinity_wt_pct, start_temp_c
from beverage_chill.units import format_temperature

AIRFLOW_PRESETS = ("restricted", "typical", "fan")


@dataclass(frozen=True)
class PlacementPreset:
    """Freezer airflow preset: assumed air speed plus fitted placement factor."""

    name: str
    air_speed_m_s: float
    placement_factor: float
    range_factor: float
    fitted: bool
    note: str
    fitted_to: str = ""


@dataclass(frozen=True)
class AirEnvironment:
    """Air at ``air_temp_c`` moving at ``air_speed_m_s``.

    ``placement_factor`` multiplies the outside heat-transfer coefficient (convection plus
    radiation). It stands in for shelf contact, crowding, the view to frozen goods and similar
    effects the correlations leave out. ``range_factor`` sets the ± spread on that factor used for
    the reported range.
    """

    kind: str
    air_temp_c: float
    air_speed_m_s: float
    placement_factor: float
    airflow: str
    range_factor: float
    relative_humidity: float = 1.0


@dataclass(frozen=True)
class LiquidBath:
    """Water or brine bath at ``temp_c``. ``placement_factor`` scales the outside coefficient
    (1.0 by default; used for the reported range).

    Without amounts (``ice_kg`` None) the bath holds ``temp_c`` forever. With amounts it starts at
    ``temp_c`` and warms as the drink melts its ice (see :mod:`beverage_chill.bath`).
    """

    kind: str
    temp_c: float
    liquid: str
    stirred_m_s: float = 0.0
    placement_factor: float = 1.0
    range_factor: float = 0.2
    water_kg: float | None = None
    ice_kg: float | None = None
    salt_kg: float | None = None
    size: str = ""

    def __post_init__(self) -> None:
        if self.ice_kg is None and self.water_kg is None and self.salt_kg is None:
            return
        if self.ice_kg is None or self.water_kg is None:
            raise ValueError("a bath with amounts needs water_kg and ice_kg; use finite_bath()")
        salt = 0.0 if self.salt_kg is None else self.salt_kg
        check_amounts(self.water_kg, self.ice_kg, salt)
        start = start_temp_c(self.water_kg, self.ice_kg, salt)
        liquid = "brine" if salt > 0 else "water"
        if abs(self.temp_c - start) > 1e-9 or self.liquid != liquid:
            raise ValueError(
                f"these amounts make a {liquid} bath at {start:.2f} °C, not {self.liquid} at "
                f"{self.temp_c:.2f} °C; use finite_bath()"
            )


Environment = AirEnvironment | LiquidBath


def load_presets() -> dict[str, PlacementPreset]:
    """Freezer airflow presets from ``data/placement_presets.json``."""
    return {p["name"]: PlacementPreset(**p) for p in load_json("placement_presets.json")["presets"]}


def freezer(
    air_temp_c: float = -18.0,
    airflow: str | float = "unknown",
    placement_factor: float | None = None,
) -> AirEnvironment:
    """A freezer. ``airflow`` is a preset name, ``"unknown"`` or an air speed in m/s."""
    presets = load_presets()
    if isinstance(airflow, int | float) and not isinstance(airflow, bool):
        if not math.isfinite(airflow) or airflow < 0:
            raise ValueError("air speed must be a finite, non-negative number of m/s")
        base, speed, label = presets["typical"], float(airflow), "custom"
    elif airflow == "unknown":
        base = presets["typical"]
        speed, label = base.air_speed_m_s, "unknown"
    elif airflow in presets:
        base = presets[str(airflow)]
        speed, label = base.air_speed_m_s, str(airflow)
    else:
        raise ValueError(
            f"airflow {airflow!r} must be unknown, restricted, typical, fan, or a speed in m/s"
        )
    factor = base.placement_factor if placement_factor is None else placement_factor
    if not math.isfinite(factor) or factor <= 0:
        raise ValueError("placement factor must be a finite, positive number")
    return AirEnvironment("freezer", air_temp_c, speed, factor, label, base.range_factor)


def fridge(air_temp_c: float = 4.0) -> AirEnvironment:
    """A refrigerator: still air, no fitted placement factor."""
    return AirEnvironment("fridge", air_temp_c, 0.0, 1.0, "still", 0.25)


def ambient(air_temp_c: float) -> AirEnvironment:
    """Still room or outdoor air."""
    return AirEnvironment("ambient", air_temp_c, 0.0, 1.0, "still", 0.25)


def bath_sizes() -> dict[str, dict[str, float | str]]:
    """Ice-bath size presets from ``data/bath_sizes.json`` (assumptions)."""
    return {s["name"]: s for s in load_json("bath_sizes.json")["sizes"]}


def _size(size: str) -> tuple[float, float]:
    sizes = bath_sizes()
    if size not in sizes:
        raise ValueError(f"bath size {size!r} must be one of {', '.join(sorted(sizes))}")
    return float(sizes[size]["water_kg"]), float(sizes[size]["ice_kg"])


def finite_bath(
    kind: str, water_kg: float, ice_kg: float, salt_kg: float = 0.0, size: str = ""
) -> LiquidBath:
    """A bath with stated amounts of liquid water, ice and salt, mixed and in equilibrium."""
    check_amounts(water_kg, ice_kg, salt_kg)
    return LiquidBath(
        kind,
        start_temp_c(water_kg, ice_kg, salt_kg),
        "brine" if salt_kg > 0 else "water",
        water_kg=water_kg,
        ice_kg=ice_kg,
        salt_kg=salt_kg,
        size=size,
    )


def ice_bath(size: str | None = None) -> LiquidBath:
    """Ice and water at 0 °C, unstirred. ``size`` ("bucket", "bowl") lets the ice run out."""
    if size is None:
        return LiquidBath("ice-water", 0.0, "water")
    water, ice = _size(size)
    return finite_bath("ice-water", water, ice, 0.0, size)


def salt_ice_bath(temp_c: float = -10.0, size: str | None = None) -> LiquidBath:
    """Ice, water and salt. The temperature depends on how much salt; −10 °C is an assumption.

    With ``size`` the bath holds enough salt to start at ``temp_c`` and warms as melting ice
    dilutes the brine."""
    if size is None:
        return LiquidBath("salt-ice", temp_c, "brine")
    if not EUTECTIC_C < temp_c < 0.0:
        raise ValueError(f"a salt-ice bath runs between {EUTECTIC_C} °C and 0 °C")
    water, ice = _size(size)
    w = salinity_wt_pct(-temp_c) / 100.0
    return finite_bath("salt-ice", water, ice, water * w / (1.0 - w), size)


def medium_temp_c(env: Environment) -> float:
    return env.air_temp_c if isinstance(env, AirEnvironment) else env.temp_c


def describe(env: Environment, units: str = "F") -> str:
    temp = format_temperature(medium_temp_c(env), units)
    if isinstance(env, LiquidBath):
        names = {"ice-water": "ice water", "salt-ice": "salt-ice bath"}
        size = f" ({env.size})" if env.size else ""
        return f"{names.get(env.kind, 'water bath')} {temp}{size}"
    if env.kind == "freezer":
        return f"freezer {temp}, airflow {env.airflow}"
    return f"{env.kind} {temp}"
