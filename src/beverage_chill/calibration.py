"""Fitting the placement factor to measured cooling, and saved freezer profiles."""

from __future__ import annotations

import datetime
import json
import math
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from beverage_chill.beverages import get_beverage
from beverage_chill.containers import Container, get_container
from beverage_chill.environments import AirEnvironment, freezer, load_presets
from beverage_chill.model import DEFAULT_T_END_S, Setup, simulate, time_to_target_s

DEFAULT_PROFILES_PATH = Path.home() / ".config" / "beverage-chill" / "profiles.json"
PROFILE_RANGE_FACTOR = 0.15
"""Spread on a calibrated placement factor (assumption: one reading, typical probe error)."""

_ITERATIONS = 80
_REL_WIDTH = 1e-6


def _with_factor(setup: Setup, factor: float) -> Setup:
    return replace(setup, environment=replace(setup.environment, placement_factor=factor))


def _bisect_log(residual: Callable[[float], float], lo: float, hi: float, what: str) -> float:
    """Root of a residual that decreases with the factor, bisecting on log(factor)."""
    r_lo, r_hi = residual(lo), residual(hi)
    if not (r_lo > 0.0 > r_hi):
        raise ValueError(
            f"no placement factor between {lo} and {hi} reproduces the {what}; check the inputs"
        )
    a, b = math.log(lo), math.log(hi)
    for _ in range(_ITERATIONS):
        mid = 0.5 * (a + b)
        if residual(math.exp(mid)) > 0.0:
            a = mid
        else:
            b = mid
        if b - a < _REL_WIDTH:
            break
    return math.exp(0.5 * (a + b))


def fit_placement_for_time(
    setup: Setup, target_c: float, measured_s: float, lo: float = 0.05, hi: float = 20.0
) -> float:
    """Placement factor that makes the model reach ``target_c`` at ``measured_s``."""
    t_end = max(DEFAULT_T_END_S, 4.0 * measured_s)

    def residual(factor: float) -> float:
        t = time_to_target_s(_with_factor(setup, factor), target_c, t_end_s=t_end)
        return math.inf if t is None else t - measured_s

    return _bisect_log(residual, lo, hi, "measured time")


def fit_placement_for_reading(
    setup: Setup, elapsed_s: float, measured_c: float, lo: float = 0.05, hi: float = 20.0
) -> float:
    """Placement factor that makes the model read ``measured_c`` after ``elapsed_s``."""

    def residual(factor: float) -> float:
        return simulate(_with_factor(setup, factor), t_end_s=elapsed_s).final_c - measured_c

    return _bisect_log(residual, lo, hi, "measured reading")


@dataclass(frozen=True)
class FreezerProfile:
    """A placement factor fitted to one reading in the user's own freezer."""

    name: str
    air_temp_c: float
    air_speed_m_s: float
    placement_factor: float
    container_id: str
    created: str


def calibrate(
    container: str | Container,
    start_c: float,
    freezer_temp_c: float,
    elapsed_s: float,
    measured_c: float,
    *,
    beverage: str = "american-lager",
    name: str = "default",
) -> FreezerProfile:
    """Fit the placement factor to one reading: ``measured_c`` after ``elapsed_s`` seconds."""
    if not freezer_temp_c < measured_c < start_c:
        raise ValueError(
            "the reading must be colder than the start and warmer than the freezer "
            f"(got start {start_c:.1f} °C, reading {measured_c:.1f} °C, freezer "
            f"{freezer_temp_c:.1f} °C)"
        )
    if not math.isfinite(elapsed_s) or elapsed_s <= 0:
        raise ValueError("elapsed time must be a finite, positive number of seconds")
    cont = get_container(container) if isinstance(container, str) else container
    speed = load_presets()["typical"].air_speed_m_s
    setup = Setup(get_beverage(beverage), cont, freezer(freezer_temp_c, speed), start_c)
    factor = fit_placement_for_reading(setup, elapsed_s, measured_c)
    return FreezerProfile(
        name=name,
        air_temp_c=freezer_temp_c,
        air_speed_m_s=speed,
        placement_factor=factor,
        container_id=cont.id,
        created=datetime.date.today().isoformat(),
    )


def _read_profiles(path: Path) -> dict[str, dict[str, object]]:
    if not path.exists():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        profiles = doc["profiles"]
        if not isinstance(profiles, dict):
            raise TypeError("profiles must be an object")
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise ValueError(f"cannot read profiles from {path}: {exc}") from exc
    return profiles


def save_profile(profile: FreezerProfile, path: Path | None = None) -> Path:
    """Add or replace ``profile`` (by name) in the profiles file; returns the path."""
    target = DEFAULT_PROFILES_PATH if path is None else path
    profiles = _read_profiles(target)
    profiles[profile.name] = asdict(profile)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"profiles": profiles}, indent=2) + "\n", encoding="utf-8")
    return target


def load_profile(name: str, path: Path | None = None) -> FreezerProfile:
    """A saved profile by name. ``KeyError`` lists the saved names when it is missing."""
    source = DEFAULT_PROFILES_PATH if path is None else path
    profiles = _read_profiles(source)
    if not profiles:
        raise KeyError(f"no saved profiles in {source}; run calibrate first")
    if name not in profiles:
        raise KeyError(f"no profile named {name!r}; saved: {', '.join(sorted(profiles))}")
    entry = profiles[name]
    try:
        return FreezerProfile(**entry)  # type: ignore[arg-type]
    except TypeError as exc:
        raise ValueError(f"profile {name!r} in {source} is malformed: {exc}") from exc


def profile_environment(profile: FreezerProfile) -> AirEnvironment:
    """The freezer described by a calibration profile."""
    return AirEnvironment(
        kind="freezer",
        air_temp_c=profile.air_temp_c,
        air_speed_m_s=profile.air_speed_m_s,
        placement_factor=profile.placement_factor,
        airflow="calibrated",
        range_factor=PROFILE_RANGE_FACTOR,
    )
