"""Physics-based beverage chilling estimates."""

from beverage_chill._data import UnknownIdError
from beverage_chill.beverages import Beverage, get_beverage, list_beverages
from beverage_chill.containers import Container, get_container, list_containers
from beverage_chill.environments import ambient, freezer, fridge, ice_bath, salt_ice_bath
from beverage_chill.estimate import (
    ChillEstimate,
    ChillWarning,
    MethodTime,
    TowelEffectRow,
    compare_methods,
    estimate,
    towel_effect,
)
from beverage_chill.freezing import FreezingPoint, freezing_point
from beverage_chill.model import Setup, SimulationResult, Towel, simulate
from beverage_chill.serving import serving_range_c

__version__ = "0.1.0"

__all__ = [
    "Beverage",
    "ChillEstimate",
    "ChillWarning",
    "Container",
    "FreezingPoint",
    "MethodTime",
    "Setup",
    "SimulationResult",
    "Towel",
    "TowelEffectRow",
    "UnknownIdError",
    "__version__",
    "ambient",
    "compare_methods",
    "estimate",
    "freezer",
    "freezing_point",
    "fridge",
    "get_beverage",
    "get_container",
    "ice_bath",
    "list_beverages",
    "list_containers",
    "salt_ice_bath",
    "serving_range_c",
    "simulate",
    "towel_effect",
]
