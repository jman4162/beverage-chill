import json
from pathlib import Path

import pytest

from beverage_chill.cli import main, rewrite_negative_values


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = main(list(args))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_default_time(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "can-12oz", "--style", "ipa", "--from", "70F", "--freezer", "0F")
    assert code == 0
    assert "Ready in about" in out
    assert "First check at" in out
    assert "70°F → 45°F" in out
    assert "Freezes near" in out


def test_negative_values_rewritten() -> None:
    assert rewrite_negative_values(["--freezer", "-6F", "--to", "-2.5"]) == [
        "--freezer=-6F",
        "--to=-2.5",
    ]
    assert rewrite_negative_values(["--freezer", "-h"]) == ["--freezer", "-h"]


def test_negative_freezer_temperature(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "time", "bottle-12oz", "--freezer", "-6F")[0] == 0
    assert run(capsys, "can-12oz", "--salt-ice", "-12C")[0] == 0


def test_celsius_units(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "can-12oz", "--units", "c", "--from", "21", "--to", "6", "--ice")
    assert code == 0
    assert "21.0°C → 6.0°C" in out


def test_json(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "can-12oz", "--json")
    assert code == 0
    d = json.loads(out)
    assert {"minutes", "range_minutes", "freezing_point_c", "warnings"} <= d.keys()


def test_unknown_container(capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = run(capsys, "can-12-oz")
    assert code == 2
    assert "did you mean" in err


def test_start_below_freezing_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    code, _, err = run(capsys, "can-12oz", "--from", "20F")
    assert code == 2
    assert "freezing point" in err


def test_unreachable_message(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "can-12oz", "--ice", "--to", "32F")
    assert code == 0
    assert "never reaches" in out


def test_calibrate_then_profile(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    f = str(tmp_path / "p.json")
    code, out, _ = run(
        capsys,
        "calibrate",
        "can-12oz",
        "--from",
        "70F",
        "--freezer",
        "0F",
        "--after",
        "30m",
        "--measured",
        "50F",
        "--save",
        "home",
        "--profiles-file",
        f,
    )
    assert code == 0
    assert "home" in out
    code, out, _ = run(capsys, "can-12oz", "--profile", "home", "--profiles-file", f)
    assert code == 0
    assert "calibrated" in out
    code, _, err = run(capsys, "can-12oz", "--profile", "away", "--profiles-file", f)
    assert code == 2
    assert "home" in err


def test_compare(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "compare", "can-12oz", "--to", "45F")
    assert code == 0
    for label in ("Freezer", "Fridge", "Ice water", "Salt-ice bath"):
        assert label in out


def test_towel_and_lists(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(capsys, "towel", "bottle-12oz", "--freezer", "-6F")
    assert code == 0
    assert "experimental" in out
    assert "Butts & Murillo" in out
    assert "ipa" in run(capsys, "styles")[1]
    assert "can-12oz" in run(capsys, "containers")[1]


@pytest.mark.parametrize(
    "args",
    [
        ("can-12oz", "--airflow", "nan"),
        ("can-12oz", "--airflow", "inf"),
        ("calibrate", "can-12oz", "--after", "nan", "--measured", "50F"),
        ("calibrate", "can-12oz", "--after", "inf", "--measured", "50F"),
    ],
)
def test_non_finite_inputs_exit_2(
    capsys: pytest.CaptureFixture[str], args: tuple[str, ...]
) -> None:
    code, _, err = run(capsys, *args)
    assert code == 2
    assert "error" in err
