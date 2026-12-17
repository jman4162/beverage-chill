import json
from pathlib import Path

import pytest

from beverage_chill._golden import SAMPLE_TIMES_S, compute_case

CASES = json.loads((Path(__file__).parent / "golden" / "cases.json").read_text(encoding="utf-8"))


def test_enough_cases() -> None:
    assert len(CASES["cases"]) >= 8
    assert CASES["sample_times_s"] == list(SAMPLE_TIMES_S)


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["id"])
def test_golden_case(case: dict) -> None:  # type: ignore[type-arg]
    got = compute_case(case["inputs"])
    want = case["outputs"]
    assert got["freezing_point_c"] == pytest.approx(want["freezing_point_c"], rel=1e-9)
    if want["minutes"] is None:
        assert got["minutes"] is None
    else:
        assert got["minutes"] == pytest.approx(want["minutes"], rel=1e-9)
    if want["range_minutes"] is None:
        assert got["range_minutes"] is None
    else:
        assert got["range_minutes"] == pytest.approx(want["range_minutes"], rel=1e-9)
    assert got["beverage_c_at"] == pytest.approx(want["beverage_c_at"], rel=1e-9)
