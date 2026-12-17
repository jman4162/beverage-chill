"""Cooling environments: still or moving air (freezer, fridge, room) and liquid baths."""

from __future__ import annotations

import math
from dataclasses import dataclass

from beverage_chill._data import load_json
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
    (1.0 by default; used for the reported range)."""

    kind: str
    temp_c: float
    liquid: str
    stirred_m_s: float = 0.0
    placement_factor: float = 1.0
    range_factor: float = 0.2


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


def ice_bath() -> LiquidBath:
    """Ice and water at 0 °C, unstirred."""
    return LiquidBath("ice-water", 0.0, "water")


def salt_ice_bath(temp_c: float = -10.0) -> LiquidBath:
    """Ice, water and salt. The temperature depends on how much salt; −10 °C is an assumption."""
    return LiquidBath("salt-ice", temp_c, "brine")


def medium_temp_c(env: Environment) -> float:
    return env.air_temp_c if isinstance(env, AirEnvironment) else env.temp_c


def describe(env: Environment, units: str = "F") -> str:
    temp = format_temperature(medium_temp_c(env), units)
    if isinstance(env, LiquidBath):
        names = {"ice-water": "ice water", "salt-ice": "salt-ice bath"}
        return f"{names.get(env.kind, 'water bath')} {temp}"
    if env.kind == "freezer":
        return f"freezer {temp}, airflow {env.airflow}"
    return f"{env.kind} {temp}"
