"""Fit one placement factor per freezer airflow preset to the Butts & Murillo unwrapped runs.

Writes src/beverage_chill/data/placement_presets.json. Only cases with role "fit" are used.

Usage: PYTHONPATH=src uv run python scripts/fit_placement.py
"""

from __future__ import annotations

import json
from pathlib import Path

from beverage_chill.calibration import fit_placement_for_time
from beverage_chill.environments import AirEnvironment
from beverage_chill.published import load_published_cases

PRESETS = Path(__file__).resolve().parent.parent / "src/beverage_chill/data/placement_presets.json"


def main() -> None:
    doc = json.loads(PRESETS.read_text(encoding="utf-8"))
    by_name = {p["name"]: p for p in doc["presets"]}
    for case in load_published_cases(include_towel=False):
        if case.role != "fit":
            continue
        env = case.setup.environment
        assert isinstance(env, AirEnvironment)
        preset = by_name[env.airflow]
        factor = fit_placement_for_time(case.setup, case.target_c, case.measured_s)
        preset["placement_factor"] = round(factor, 4)
        preset["fitted"] = True
        preset["fitted_to"] = f"{case.id}: {case.measured_s / 60:.1f} min ({case.source})"
        print(f"{env.airflow:10s} air {env.air_speed_m_s} m/s  f = {factor:.4f}  <- {case.id}")
    PRESETS.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
