import json
from pathlib import Path

import pytest

from beverage_chill._golden import SAMPLE_TIMES_S, compute_case

CASES = json.loads((Path(__file__).parent / "golden" / "cases.json").read_text(encoding="utf-8"))


def test_enough_cases() -> None:
    assert len(CASES["cases"]) >= 8
    assert CASES["sample_times_s"] == list(SAMPLE_TIMES_S)


# Tolerances keep at least 10x headroom over a one-ulp input change (checked by the test at the
# bottom), so a platform whose math library differs in the last bit still passes. The salt-ice
# bottle crosses water's density maximum, where the wall balance has two nearby roots (MODEL.md),
# and one ulp moves it by about 1e-6; every other case moves by under 1e-8.
REL = 1e-6
REL_NEAR_FOLD = {"lager-bottle-salt-ice": 1e-4}


def _rel(case_id: str) -> float:
    return REL_NEAR_FOLD.get(case_id, REL)


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["id"])
def test_golden_case(case: dict) -> None:  # type: ignore[type-arg]
    got = compute_case(case["inputs"])
    want = case["outputs"]
    assert got["freezing_point_c"] == pytest.approx(want["freezing_point_c"], rel=_rel(case["id"]))
    if want["minutes"] is None:
        assert got["minutes"] is None
    else:
        assert got["minutes"] == pytest.approx(want["minutes"], rel=_rel(case["id"]))
    if want["range_minutes"] is None:
        assert got["range_minutes"] is None
    else:
        assert got["range_minutes"] == pytest.approx(want["range_minutes"], rel=_rel(case["id"]))
    assert got["beverage_c_at"] == pytest.approx(want["beverage_c_at"], rel=_rel(case["id"]))


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["id"])
def test_golden_tolerance_absorbs_one_ulp(case: dict) -> None:  # type: ignore[type-arg]
    # Another platform's math library can differ from the one that wrote the golden file in the
    # last bit. A one-ulp change in the start temperature stands in for that and must still pass.
    import copy
    import math

    nudged = copy.deepcopy(case["inputs"])
    nudged["start_c"] = math.nextafter(nudged["start_c"], -math.inf)
    got = compute_case(nudged)
    want = case["outputs"]
    rel = _rel(case["id"])
    if want["minutes"] is not None:
        assert got["minutes"] == pytest.approx(want["minutes"], rel=rel / 10)
    assert got["beverage_c_at"] == pytest.approx(want["beverage_c_at"], rel=rel / 10)
