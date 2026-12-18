"""Reference cases for regression tests and for checking a port of the model to another language.

``scripts/make_golden.py`` writes ``tests/golden/cases.json`` from :data:`GOLDEN_INPUTS`.
"""

from __future__ import annotations

from typing import Any

from beverage_chill.estimate import estimate
from beverage_chill.model import Curve, Setup, Towel, simulate
from beverage_chill.published import build_environment

SAMPLE_TIMES_S = (600.0, 1200.0, 2400.0)

GOLDEN_INPUTS: tuple[dict[str, Any], ...] = (
    {
        "id": "ipa-can-freezer-typical",
        "beverage": "ipa",
        "container": "can-12oz",
        "environment": {"kind": "freezer", "air_temp_c": -18.0, "airflow": "typical"},
        "start_c": 21.1,
        "target_c": None,
        "towel": False,
    },
    {
        "id": "lager-bottle-freezer-restricted",
        "beverage": "american-lager",
        "container": "bottle-12oz",
        "environment": {"kind": "freezer", "air_temp_c": -18.0, "airflow": "restricted"},
        "start_c": 21.1,
        "target_c": 7.0,
        "towel": False,
    },
    {
        "id": "lager-tallboy-freezer-fan",
        "beverage": "american-lager",
        "container": "can-16oz",
        "environment": {"kind": "freezer", "air_temp_c": -18.0, "airflow": "fan"},
        "start_c": 21.1,
        "target_c": 7.0,
        "towel": False,
    },
    {
        "id": "water-pet-freezer-unknown",
        "beverage": "water",
        "container": "pet-500ml",
        "environment": {"kind": "freezer", "air_temp_c": -18.0, "airflow": "unknown"},
        "start_c": 21.0,
        "target_c": 5.0,
        "towel": False,
    },
    {
        "id": "lager-can-fridge",
        "beverage": "american-lager",
        "container": "can-12oz",
        "environment": {"kind": "fridge", "air_temp_c": 4.0},
        "start_c": 21.1,
        "target_c": 7.0,
        "towel": False,
    },
    {
        "id": "lager-can-ice-water",
        "beverage": "american-lager",
        "container": "can-12oz",
        "environment": {"kind": "ice-water"},
        "start_c": 21.1,
        "target_c": None,
        "towel": False,
    },
    {
        "id": "lager-bottle-salt-ice",
        "beverage": "american-lager",
        "container": "bottle-12oz",
        "environment": {"kind": "salt-ice", "temp_c": -10.0},
        "start_c": 21.1,
        "target_c": None,
        "towel": False,
    },
    {
        "id": "pilsner-bottle-freezer-towel",
        "beverage": "pilsner",
        "container": "bottle-12oz",
        "environment": {"kind": "freezer", "air_temp_c": -21.1, "airflow": "typical"},
        "start_c": 21.1,
        "target_c": 7.2,
        "towel": True,
    },
    # Finite baths, one per branch of bath_state: on the liquidus, at the eutectic, ice melted.
    {
        "id": "lager-can-salt-ice-bowl",
        "beverage": "american-lager",
        "container": "can-12oz",
        "environment": {"kind": "salt-ice", "water_kg": 0.5, "ice_kg": 0.5, "salt_kg": 0.08},
        "start_c": 21.1,
        "target_c": None,
        "towel": False,
    },
    {
        "id": "water-bottle-salt-ice-eutectic",
        "beverage": "water",
        "container": "bottle-12oz",
        "environment": {"kind": "salt-ice", "water_kg": 0.2, "ice_kg": 0.28, "salt_kg": 0.25},
        "start_c": 20.0,
        "target_c": 8.0,
        "towel": False,
    },
    {
        "id": "cola-pet-ice-runs-out",
        "beverage": "cola",
        "container": "pet-2l",
        "environment": {"kind": "ice-water", "water_kg": 0.5, "ice_kg": 0.1, "salt_kg": 0.0},
        "start_c": 21.1,
        "target_c": None,
        "towel": False,
    },
)


def _sample(curve: Curve, t_s: float) -> float:
    """Beverage temperature at ``t_s`` by linear interpolation between integrator steps."""
    ts, ys = curve.t_s, curve.beverage_c
    for i in range(1, len(ts)):
        if ts[i] >= t_s:
            w = (t_s - ts[i - 1]) / (ts[i] - ts[i - 1])
            return ys[i - 1] + w * (ys[i] - ys[i - 1])
    return ys[-1]


def compute_case(inputs: dict[str, Any]) -> dict[str, Any]:
    """Model outputs for one golden case."""
    env = build_environment(inputs["environment"])
    e = estimate(
        inputs["beverage"],
        inputs["container"],
        inputs["start_c"],
        target_c=inputs["target_c"],
        environment=env,
        towel=bool(inputs["towel"]),
    )
    setup = Setup(
        e.beverage, e.container, env, inputs["start_c"], towel=Towel() if inputs["towel"] else None
    )
    curve = simulate(setup, t_end_s=max(SAMPLE_TIMES_S)).curve
    return {
        "minutes": e.minutes,
        "range_minutes": None if e.range_minutes is None else list(e.range_minutes),
        "freezing_point_c": e.freezing_point.celsius,
        "target_c": e.target_c,
        "beverage_c_at": [_sample(curve, t) for t in SAMPLE_TIMES_S],
    }
