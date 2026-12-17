from pathlib import Path

import pytest

from beverage_chill.beverages import get_beverage
from beverage_chill.calibration import (
    FreezerProfile,
    calibrate,
    load_profile,
    profile_environment,
    save_profile,
)
from beverage_chill.containers import get_container
from beverage_chill.environments import freezer
from beverage_chill.model import Setup, simulate


def test_calibrate_round_trip(tmp_path: Path) -> None:
    env = freezer(-18, "typical", placement_factor=0.6)
    s = Setup(get_beverage("american-lager"), get_container("can-12oz"), env, 21.0)
    measured = simulate(s, t_end_s=1800).final_c
    p = calibrate("can-12oz", 21.0, -18.0, 1800, measured, name="home")
    assert p.placement_factor == pytest.approx(0.6, rel=1e-3)
    path = save_profile(p, tmp_path / "x" / "profiles.json")
    assert load_profile("home", path) == p
    env2 = profile_environment(p)
    assert env2.airflow == "calibrated" and env2.range_factor == 0.15
    assert env2.placement_factor == p.placement_factor


def test_save_merges_by_name(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    save_profile(FreezerProfile("a", -18, 0.3, 1.0, "can-12oz", "2026-12-17"), path)
    save_profile(FreezerProfile("b", -20, 0.3, 0.8, "can-12oz", "2026-12-17"), path)
    save_profile(FreezerProfile("a", -18, 0.3, 0.7, "can-12oz", "2026-12-18"), path)
    assert load_profile("a", path).placement_factor == 0.7
    assert load_profile("b", path).air_temp_c == -20


def test_bad_reading_rejected() -> None:
    with pytest.raises(ValueError):
        calibrate("can-12oz", 21.0, -18.0, 1800, 25.0)


def test_missing_profile_lists_names(tmp_path: Path) -> None:
    profile = FreezerProfile("a", -18, 0.3, 1.0, "can-12oz", "2026-12-17")
    path = save_profile(profile, tmp_path / "p.json")
    with pytest.raises(KeyError, match="a"):
        load_profile("b", path)


def test_malformed_profiles_file(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="profiles"):
        load_profile("a", path)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(KeyError, match="no saved profiles"):
        load_profile("a", tmp_path / "none.json")
