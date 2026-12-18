"""Command-line interface: ``beverage-chill CONTAINER [options]`` and subcommands."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

from beverage_chill import __version__
from beverage_chill._data import UnknownIdError
from beverage_chill.beverages import get_beverage, list_beverages
from beverage_chill.calibration import (
    DEFAULT_PROFILES_PATH,
    calibrate,
    load_profile,
    profile_environment,
    save_profile,
)
from beverage_chill.containers import get_container, list_containers
from beverage_chill.environments import (
    AIRFLOW_PRESETS,
    AirEnvironment,
    Environment,
    ambient,
    describe,
    freezer,
    fridge,
    ice_bath,
    load_presets,
    salt_ice_bath,
)
from beverage_chill.estimate import (
    SUPERCOOLING_NOTE,
    ChillEstimate,
    compare_methods,
    estimate,
    towel_effect,
)
from beverage_chill.model import Setup, time_to_target_s
from beverage_chill.serving import default_target_c
from beverage_chill.units import (
    f_to_c,
    format_temperature,
    parse_duration,
    parse_temperature,
)

SUBCOMMANDS = ("time", "compare", "towel", "calibrate", "styles", "containers")
_NEGATIVE_VALUE = re.compile(r"^-\d*\.?\d+\s*°?[FfCcKk]?$")


def rewrite_negative_values(argv: list[str]) -> list[str]:
    """Join ``--flag -6F`` into ``--flag=-6F`` so argparse does not read -6F as an option."""
    out: list[str] = []
    i = 0
    while i < len(argv):
        token = argv[i]
        nxt = argv[i + 1] if i + 1 < len(argv) else None
        if token.startswith("--") and "=" not in token and nxt and _NEGATIVE_VALUE.match(nxt):
            out.append(f"{token}={nxt}")
            i += 2
            continue
        out.append(token)
        i += 1
    return out


def _display_minutes(minutes: float) -> float:
    """Round for display: 5 min from 30 min, 1 min from 10 min, else half a minute (min 0.5).

    The model's errors against measurements run from about 10 to 40 %, so finer steps would
    claim more than it knows. JSON output keeps full precision."""
    if minutes >= 29.5:
        return 5.0 * round(minutes / 5.0)
    if minutes >= 9.75:
        return float(round(minutes))
    return max(0.5, round(minutes * 2.0) / 2.0)


def _fmt_rounded(value: float) -> str:
    whole = round(value)
    if abs(value - whole) > 1e-9:
        return f"{value:.1f} min"
    if whole < 60:
        return f"{whole} min"
    hours, rest = divmod(whole, 60)
    return f"{hours} h" if rest == 0 else f"{hours} h {rest} min"


def _fmt_minutes(minutes: float) -> str:
    return _fmt_rounded(_display_minutes(minutes))


def _fmt_range(span: tuple[float, float]) -> str:
    lo, hi = (_display_minutes(m) for m in span)
    if lo == hi:
        return _fmt_rounded(lo)
    if hi < 60:
        return f"{_fmt_rounded(lo).removesuffix(' min')}-{_fmt_rounded(hi)}"
    return f"{_fmt_rounded(lo)} to {_fmt_rounded(hi)}"


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("container", help="container id; list them with `beverage-chill containers`")
    p.add_argument(
        "-s", "--style", default="american-lager", help="drink id (see `beverage-chill styles`)"
    )
    p.add_argument("--from", dest="start", default="70F", help="start temperature (default 70F)")
    p.add_argument("--to", dest="target", help="target temperature (default: serving range)")
    p.add_argument(
        "--units",
        choices=("f", "c"),
        default="f",
        help="units for output and for bare numbers (default f)",
    )
    p.add_argument("--json", action="store_true", help="print JSON")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="beverage-chill",
        description="How long to chill a drink, and when it could freeze.",
        epilog="The `time` subcommand is the default: `beverage-chill can-12oz --freezer 0F`.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    t = sub.add_parser("time", help="time to chill (default)")
    _add_common(t)
    env = t.add_mutually_exclusive_group()
    env.add_argument("--freezer", metavar="TEMP", help="freezer air temperature (default 0F)")
    env.add_argument("--fridge", metavar="TEMP", nargs="?", const="4C", help="fridge (default 4C)")
    env.add_argument("--ice", action="store_true", help="ice water bath (0 °C)")
    env.add_argument(
        "--salt-ice", metavar="TEMP", nargs="?", const="-10C", help="salt-ice bath (default -10C)"
    )
    env.add_argument("--ambient", metavar="TEMP", help="still room or outdoor air")
    t.add_argument(
        "--airflow",
        default="unknown",
        help="freezer airflow: unknown, restricted, typical, fan, or a speed in m/s",
    )
    t.add_argument("--towel", action="store_true", help="wrap in a wet paper towel (experimental)")
    t.add_argument(
        "--bath-size",
        choices=("bucket", "bowl"),
        help="ice in the bath, so it can warm: bucket (2 kg ice, 2 L water) or bowl (0.5 kg, 0.5 L)",
    )
    t.add_argument("--lying", action="store_true", help="container lying on its side")
    t.add_argument("--profile", metavar="NAME", help="use a saved freezer calibration")
    t.add_argument("--profiles-file", metavar="PATH", help=f"default {DEFAULT_PROFILES_PATH}")

    c = sub.add_parser("compare", help="freezer, fridge, ice water and salt-ice side by side")
    _add_common(c)
    c.add_argument("--freezer", metavar="TEMP", default="0F", help="freezer temperature")

    w = sub.add_parser("towel", help="with and without a wet paper towel (experimental)")
    _add_common(w)
    w.add_argument("--freezer", metavar="TEMP", default="0F", help="freezer temperature")

    k = sub.add_parser("calibrate", help="fit your freezer from one temperature reading")
    _add_common(k)
    k.add_argument("--freezer", metavar="TEMP", default="0F", help="freezer temperature")
    k.add_argument("--after", required=True, help="time of the reading, e.g. 30m or 1h15m")
    k.add_argument("--measured", required=True, help="drink temperature at that time")
    k.add_argument("--save", metavar="NAME", help="save the result as a named profile")
    k.add_argument("--profiles-file", metavar="PATH", help=f"default {DEFAULT_PROFILES_PATH}")

    sub.add_parser("styles", help="list drinks")
    sub.add_parser("containers", help="list containers")
    return parser


def _temp(args: argparse.Namespace, text: str) -> float:
    return parse_temperature(text, default_unit=args.units.upper())


def _show(args: argparse.Namespace, celsius: float) -> str:
    return format_temperature(celsius, args.units.upper())


def _target(args: argparse.Namespace) -> float | None:
    return None if args.target is None else _temp(args, args.target)


def _airflow(text: str) -> str | float:
    if text in ("unknown", *AIRFLOW_PRESETS):
        return text
    try:
        speed = float(text)
    except ValueError:
        speed = math.nan
    if not math.isfinite(speed):
        raise ValueError(
            f"airflow {text!r} must be unknown, restricted, typical, fan, or a speed in m/s"
        )
    return speed


def _profiles_path(args: argparse.Namespace) -> Path | None:
    return Path(args.profiles_file).expanduser() if args.profiles_file else None


def _environment(args: argparse.Namespace) -> Environment:
    if args.profile:
        env = profile_environment(load_profile(args.profile, _profiles_path(args)))
        if args.freezer is not None:
            env = replace(env, air_temp_c=_temp(args, args.freezer))
        return env
    if args.fridge is not None:
        return fridge(_temp(args, args.fridge))
    size = getattr(args, "bath_size", None)
    if size is not None and not (args.ice or args.salt_ice is not None):
        raise ValueError("--bath-size applies only to --ice or --salt-ice")
    if args.ice:
        return ice_bath(size)
    if args.salt_ice is not None:
        return salt_ice_bath(_temp(args, args.salt_ice), size)
    if args.ambient is not None:
        return ambient(_temp(args, args.ambient))
    temp = _temp(args, args.freezer) if args.freezer is not None else _temp(args, "0F")
    return freezer(temp, _airflow(args.airflow))


def _estimate_json(e: ChillEstimate) -> dict[str, Any]:
    return {
        "beverage": e.beverage.id,
        "container": e.container.id,
        "environment": describe(e.environment, "C"),
        "start_c": e.start_c,
        "target_c": e.target_c,
        "target_label": e.target_label,
        "minutes": e.minutes,
        "range_minutes": list(e.range_minutes) if e.range_minutes else None,
        "check_at_minutes": e.check_at_minutes,
        "freezing_point_c": e.freezing_point.celsius,
        "freezing_point_method": e.freezing_point.method,
        "can_freeze": e.can_freeze,
        "bulk_freeze_minutes_fast": e.bulk_freeze_minutes_fast,
        "wall_freeze_minutes_fast": e.wall_freeze_minutes_fast,
        "equivalent_tau_minutes": e.equivalent_tau_minutes,
        "warnings": [{"code": w.code, "message": w.message} for w in e.warnings],
    }


def _faster_options(args: argparse.Namespace, e: ChillEstimate) -> str | None:
    if not isinstance(e.environment, AirEnvironment) or e.minutes is None or e.minutes == 0:
        return None
    parts = []
    for label, env in (("ice water", ice_bath()), ("salt-ice", salt_ice_bath())):
        setup = Setup(e.beverage, e.container, env, e.start_c)
        seconds = time_to_target_s(setup, e.target_c)
        if seconds is not None and seconds / 60.0 < e.minutes:
            parts.append(f"{label} ~{_fmt_minutes(seconds / 60.0)}")
    return f"Faster: {', '.join(parts)}." if parts else None


def _cmd_time(args: argparse.Namespace) -> int:
    e = estimate(
        args.style,
        args.container,
        _temp(args, args.start),
        target_c=_target(args),
        environment=_environment(args),
        towel=args.towel,
        orientation="lying" if args.lying else "upright",
    )
    if args.json:
        print(json.dumps(_estimate_json(e), indent=2))
        return 0
    target_note = (
        "your target" if e.target_label == "your target" else f"bottom of the {e.target_label}"
    )
    print(f"{e.beverage.label}, {e.container.label}, {describe(e.environment, args.units.upper())}")
    print(f"  {_show(args, e.start_c)} → {_show(args, e.target_c)} ({target_note})")
    codes = {w.code for w in e.warnings}
    if "already_cold" in codes:
        print("  Already at or below the target.")
    elif "below_freezing" in codes:
        print(
            f"  It would start to freeze first: {_show(args, e.target_c)} is at or below its "
            f"freezing point of about {_show(args, e.freezing_point.celsius)}."
        )
    elif "unreachable" in codes:
        print(
            f"  It never reaches {_show(args, e.target_c)}: the target is at or below the "
            "temperature of the cooling medium."
        )
    elif e.minutes is None:
        print("  Not reached within 6 hours.")
    else:
        line = f"  Ready in about {_fmt_minutes(e.minutes)}"
        if e.range_minutes:
            line += f" (range {_fmt_range(e.range_minutes)})"
        line += "."
        if e.check_at_minutes is not None:
            # Already rounded down by estimate(); rounding again could move it past the fast end.
            line += f" First check at {_fmt_rounded(e.check_at_minutes)}."
        print(line)
    fp = e.freezing_point
    freeze = f"  Freezes near {_show(args, fp.celsius)}."
    if e.can_freeze:
        wall, bulk = e.wall_freeze_minutes_fast, e.bulk_freeze_minutes_fast
        if wall is not None and bulk is not None:
            freeze += (
                f" Ice can start at the wall after about {_fmt_minutes(wall)}, and the whole "
                f"drink reaches its freezing point after about {_fmt_minutes(bulk)}, at the fast "
                "end of the range."
            )
        elif bulk is not None:
            freeze += (
                " Left in, the whole drink can reach that in about "
                f"{_fmt_minutes(bulk)} at the fast end of the range."
            )
        else:
            freeze += " This can freeze it if left in long enough."
        if "wall_ice" in codes:
            freeze += " Ice can start at the wall before the drink reaches the target."
    print(freeze)
    if e.can_freeze:
        print(f"  {SUPERCOOLING_NOTE}")
    faster = _faster_options(args, e)
    if faster:
        print(f"  {faster}")
    shown = {
        "already_cold",
        "below_freezing",
        "unreachable",
        "not_reached",
        "can_freeze",
        "wall_ice",
    }
    for w in e.warnings:
        if w.code not in shown:
            print(f"  Note: {w.message}")
    return 0


def _cmd_compare(args: argparse.Namespace) -> int:
    start = _temp(args, args.start)
    freezer_c = _temp(args, args.freezer)
    rows = compare_methods(
        args.style, args.container, start, target_c=_target(args), freezer_temp_c=freezer_c
    )
    if args.json:
        print(json.dumps([r.__dict__ for r in rows], indent=2))
        return 0
    labels = {
        "Freezer": f"Freezer {_show(args, freezer_c)}, airflow unknown",
        "Fridge": f"Fridge {_show(args, 4.0)}",
        "Ice water": "Ice water",
        "Salt-ice bath": f"Salt-ice bath {_show(args, -10.0)}",
    }
    for r in rows:
        if r.minutes is None:
            time_text = "does not reach the target"
        else:
            time_text = _fmt_minutes(r.minutes)
            if r.range_minutes:
                time_text += f" (range {_fmt_range(r.range_minutes)})"
        print(f"  {labels.get(r.label, r.label):32s} {time_text}")
    return 0


def _cmd_towel(args: argparse.Namespace) -> int:
    from beverage_chill.validation import towel_comparison

    start = _temp(args, args.start)
    freezer_c = _temp(args, args.freezer)
    rows = towel_effect(
        args.style, args.container, start, target_c=_target(args), freezer_temp_c=freezer_c
    )
    measured = towel_comparison()
    if args.json:
        print(
            json.dumps(
                {
                    "model": [r.__dict__ for r in rows],
                    "butts_murillo": [m.__dict__ for m in measured],
                },
                indent=2,
            )
        )
        return 0
    bev, cont = get_beverage(args.style), get_container(args.container)
    target = _target(args)
    target_c = default_target_c(bev)[0] if target is None else target
    print(
        f"Wet paper towel, {bev.label}, {cont.label}, freezer {_show(args, freezer_c)}, "
        f"{_show(args, start)} → {_show(args, target_c)} (model, experimental):"
    )
    for r in rows:
        without = "not reached" if r.without_minutes is None else _fmt_minutes(r.without_minutes)
        with_t = "not reached" if r.with_minutes is None else _fmt_minutes(r.with_minutes)
        change = "" if r.change_pct is None else f"  ({r.change_pct:+.0f}%)"
        print(f"  {r.airflow:10s} without {without:>10s}   with towel {with_t:>10s}{change}")
    print(
        f"Butts & Murillo 2023, glass bottle, walk-in freezer {_show(args, -21.1)}, "
        f"{_show(args, f_to_c(70))} → {_show(args, f_to_c(45))}, measured vs model:"
    )
    for m in measured:
        print(
            f"  {m.airflow:10s} without {m.measured_plain_min:5.1f} min, with towel "
            f"{m.measured_towel_min:5.1f} min measured; model with towel {m.model_towel_min:5.1f} min"
        )
    print(
        "  The model matches the still and low-airflow runs and predicts a benefit in front of a "
        "fan that the measurements did not show."
    )
    return 0


def _cmd_calibrate(args: argparse.Namespace) -> int:
    profile = calibrate(
        args.container,
        _temp(args, args.start),
        _temp(args, args.freezer),
        parse_duration(args.after),
        _temp(args, args.measured),
        beverage=args.style,
        name=args.save or "default",
    )
    typical = load_presets()["typical"].placement_factor
    saved = save_profile(profile, _profiles_path(args)) if args.save else None
    if args.json:
        out = dict(profile.__dict__, saved_to=str(saved) if saved else None)
        print(json.dumps(out, indent=2))
        return 0
    print(
        f"Placement factor {profile.placement_factor:.2f} for this freezer and spot "
        f"(the typical preset is {typical:.2f}; higher means faster cooling)."
    )
    if saved:
        print(f"Saved as {profile.name!r} in {saved}.")
        extra = f" --profiles-file {args.profiles_file}" if args.profiles_file else ""
        print(f"Use it with: beverage-chill {args.container} --profile {profile.name}{extra}")
    return 0


def _cmd_styles() -> int:
    for b in list_beverages():
        serving = (
            f"{b.serving_f[0]:g}-{b.serving_f[1]:g}°F" if b.serving_f is not None else "no range"
        )
        mark = " (assumed)" if b.serving_is_assumption else ""
        print(f"  {b.id:22s} {b.label:32s} {b.abv_pct:4.1f}% ABV  serve {serving}{mark}")
    return 0


def _cmd_containers() -> int:
    for c in list_containers():
        print(f"  {c.id:20s} {c.label:36s} {c.volume_ml:6.0f} mL  {c.material}")
    return 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    parser = _parser()
    if not raw:
        parser.print_help()
        return 0
    if raw[0] not in SUBCOMMANDS and raw[0] not in ("-h", "--help", "--version"):
        raw.insert(0, "time")
    args = parser.parse_args(rewrite_negative_values(raw))
    try:
        if args.command == "styles":
            return _cmd_styles()
        if args.command == "containers":
            return _cmd_containers()
        handlers = {
            "time": _cmd_time,
            "compare": _cmd_compare,
            "towel": _cmd_towel,
            "calibrate": _cmd_calibrate,
        }
        return handlers[args.command](args)
    except UnknownIdError as exc:
        print(f"beverage-chill: error: {exc}", file=sys.stderr)
    except KeyError as exc:
        message = exc.args[0] if exc.args else str(exc)
        print(f"beverage-chill: error: {message}", file=sys.stderr)
    except ValueError as exc:
        print(f"beverage-chill: error: {exc}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
