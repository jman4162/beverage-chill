"""Published cooling measurements used to fit and check the model."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from beverage_chill._data import load_json
from beverage_chill.beverages import Beverage, get_beverage
from beverage_chill.containers import Container, container_from_dict, get_container
from beverage_chill.environments import (
    Environment,
    LiquidBath,
    finite_bath,
    freezer,
    fridge,
    ice_bath,
    salt_ice_bath,
)
from beverage_chill.model import DEFAULT_T_END_S, Setup, Towel, time_to_target_s


@dataclass(frozen=True)
class PublishedCase:
    """One measured cooling time. ``role`` is ``fit``, ``out_of_sample`` or ``no_fit``."""

    id: str
    source: str
    role: str
    description: str
    setup: Setup
    target_c: float
    measured_s: float
    note: str


def build_environment(spec: dict[str, Any]) -> Environment:
    kind = spec["kind"]
    if kind == "freezer":
        return freezer(spec["air_temp_c"], spec.get("airflow", "unknown"))
    if kind == "fridge":
        return fridge(spec["air_temp_c"])
    if "ice_kg" in spec:
        # Stated amounts: the bath starts at their equilibrium temperature and warms as it works.
        return finite_bath(kind, spec["water_kg"], spec["ice_kg"], spec.get("salt_kg", 0.0))
    if kind == "ice-water":
        return ice_bath()
    if kind == "salt-ice":
        return salt_ice_bath(spec["temp_c"])
    if kind == "water-bath":
        return LiquidBath("water-bath", spec["temp_c"], "water")
    raise ValueError(f"unknown environment kind {kind!r}")


def _beverage(spec: str | dict[str, Any]) -> Beverage:
    if isinstance(spec, str):
        return get_beverage(spec)
    overrides = {k: v for k, v in spec.items() if k != "id"}
    return replace(get_beverage(spec["id"]), **overrides)


def _container(spec: str | dict[str, Any]) -> Container:
    return get_container(spec) if isinstance(spec, str) else container_from_dict(spec)


def load_published_cases(include_towel: bool = True) -> list[PublishedCase]:
    """All cases in ``data/published_results.json``."""
    out: list[PublishedCase] = []
    for entry in load_json("published_results.json")["cases"]:
        if entry["towel"] and not include_towel:
            continue
        setup = Setup(
            beverage=_beverage(entry["beverage"]),
            container=_container(entry["container"]),
            environment=build_environment(entry["environment"]),
            start_c=entry["start_c"],
            towel=Towel() if entry["towel"] else None,
        )
        out.append(
            PublishedCase(
                id=entry["id"],
                source=entry["source"],
                role=entry["role"],
                description=entry["description"],
                setup=setup,
                target_c=entry["target_c"],
                measured_s=entry["measured_s"],
                note=entry["note"],
            )
        )
    return out


def predicted_s(case: PublishedCase) -> float | None:
    """Model time to the case's target, allowing at least twice the measured time."""
    t_end = max(DEFAULT_T_END_S, 2.0 * case.measured_s)
    return time_to_target_s(case.setup, case.target_c, t_end_s=t_end)
