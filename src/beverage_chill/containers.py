"""Drink containers and their wall materials.

Geometry is a cylinder of the container's outer diameter. The liquid fills it to the height
that holds the stated volume; the neck and shoulder of a bottle hold no liquid in this model.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cache
from typing import Any

from beverage_chill._data import UnknownIdError, load_json


@dataclass(frozen=True)
class Material:
    """Wall material: conductivity k (W/(m K)) and specific heat cp (J/(kg K))."""

    id: str
    k: float
    cp: float
    source: str


@dataclass(frozen=True)
class Container:
    """A can or bottle. Dimensions in mm, mass in g, as published by manufacturers."""

    id: str
    label: str
    volume_ml: float
    material: str
    outer_diameter_mm: float
    height_mm: float
    empty_mass_g: float
    wall_thickness_mm: float
    emissivity: float
    metal_lid: bool
    sources: tuple[str, ...] = ()
    assumptions: tuple[str, ...] = ()

    def outer_diameter_m(self) -> float:
        return self.outer_diameter_mm / 1000.0

    def inner_diameter_m(self) -> float:
        return (self.outer_diameter_mm - 2.0 * self.wall_thickness_mm) / 1000.0

    def liquid_height_m(self) -> float:
        """Height of the liquid column, V / (π r_i²)."""
        r = self.inner_diameter_m() / 2.0
        return self.volume_ml * 1e-6 / (math.pi * r * r)

    def side_area_m2(self) -> float:
        """Outer side area wetted by the liquid inside, π·D_o·H_liquid."""
        return math.pi * self.outer_diameter_m() * self.liquid_height_m()

    def end_area_m2(self) -> float:
        return math.pi * self.outer_diameter_m() ** 2 / 4.0

    def heat_transfer_area_m2(self) -> float:
        """Side plus base, plus the lid for cans (thin metal over a small headspace)."""
        ends = 2 if self.metal_lid else 1
        return self.side_area_m2() + ends * self.end_area_m2()

    def wall_resistance_area(self) -> float:
        """Conduction resistance of the wall per unit area, t/k (m² K/W)."""
        return self.wall_thickness_mm / 1000.0 / get_material(self.material).k

    def wall_heat_capacity_j_k(self) -> float:
        return self.empty_mass_g / 1000.0 * get_material(self.material).cp


@cache
def _materials() -> dict[str, Material]:
    return {m["id"]: Material(**m) for m in load_json("materials.json")["materials"]}


@cache
def _containers() -> dict[str, Container]:
    out: dict[str, Container] = {}
    for entry in load_json("containers.json")["containers"]:
        out[entry["id"]] = container_from_dict(entry)
    return out


def container_from_dict(entry: dict[str, Any]) -> Container:
    """Build a Container from a JSON object (catalog or inline in published data)."""
    data = dict(entry)
    data["sources"] = tuple(data.get("sources", ()))
    data["assumptions"] = tuple(data.get("assumptions", ()))
    return Container(**data)


def get_material(material_id: str) -> Material:
    try:
        return _materials()[material_id]
    except KeyError:
        raise UnknownIdError("material", material_id, _materials()) from None


def get_container(container_id: str) -> Container:
    try:
        return _containers()[container_id]
    except KeyError:
        raise UnknownIdError("container", container_id, _containers()) from None


def list_containers() -> list[Container]:
    return list(_containers().values())
