"""Beverages: composition (alcohol, extract or sugar) and serving temperatures."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from beverage_chill._data import UnknownIdError, load_json

ETHANOL_DENSITY = 789.24  # kg/m³ at 20 °C


@dataclass(frozen=True)
class Beverage:
    """A drink. ``abv_pct`` is % by volume. ``solids_pct`` is °Brix for non-beer drinks.

    For beer, dissolved solids come from the original gravity and alcohol (Balling), so
    ``solids_pct`` is ignored when ``original_gravity`` is set.
    """

    id: str
    label: str
    category: str
    abv_pct: float
    original_gravity: float | None
    solids_pct: float
    sweetener: str | None
    carbonated: bool
    serving_f: tuple[float, float] | None
    serving_source: str | None
    serving_is_assumption: bool
    sources: tuple[str, ...] = ()

    def original_extract_plato(self) -> float | None:
        """Original extract (°P) from original gravity, standard cubic fit."""
        sg = self.original_gravity
        if sg is None:
            return None
        return -616.868 + 1111.14 * sg - 630.272 * sg**2 + 135.997 * sg**3

    def abw_pct(self) -> float:
        """Alcohol by weight (%), using a density estimate from ABV alone."""
        rho0 = 998.0 - 1.3 * self.abv_pct
        return self.abv_pct * ETHANOL_DENSITY / rho0

    def dissolved_solids_pct(self) -> float:
        """Dissolved solids (% w/w): beer real extract (Balling) or the stated °Brix."""
        oe = self.original_extract_plato()
        if oe is None:
            return self.solids_pct
        return max(0.0, oe - 2.0665 * self.abw_pct())

    def density(self) -> float:
        """Density (kg/m³): water, less for ethanol, more for dissolved solids."""
        return 998.0 - 1.3 * self.abv_pct + 3.9 * self.dissolved_solids_pct()

    def cp(self) -> float:
        """Specific heat (J/(kg K)), mass-weighted water and solids. Ethanol below 15 % w/w
        changes cp by about 2 % and is ignored."""
        w = self.dissolved_solids_pct() / 100.0
        return 4186.0 * (1.0 - w) + 1250.0 * w

    def mass_kg(self, volume_ml: float) -> float:
        return volume_ml * 1e-6 * self.density()


@cache
def _beverages() -> dict[str, Beverage]:
    out: dict[str, Beverage] = {}
    for entry in load_json("beverages.json")["beverages"]:
        data = dict(entry)
        serving = data["serving_f"]
        data["serving_f"] = (float(serving[0]), float(serving[1])) if serving else None
        data["sources"] = tuple(data["sources"])
        out[data["id"]] = Beverage(**data)
    return out


def get_beverage(beverage_id: str) -> Beverage:
    try:
        return _beverages()[beverage_id]
    except KeyError:
        raise UnknownIdError("style", beverage_id, _beverages()) from None


def list_beverages() -> list[Beverage]:
    return list(_beverages().values())
