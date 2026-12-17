import json
from pathlib import Path

import pytest

from beverage_chill.validation import render_markdown, validation_rows

LOCKED = Path(__file__).parent / "golden" / "validation_errors.json"


@pytest.fixture(scope="module")
def rows() -> list:  # type: ignore[type-arg]
    return validation_rows(include_towel=True)


def test_fit_cases_reproduce(rows: list) -> None:  # type: ignore[type-arg]
    fit = [r for r in rows if r.role == "fit"]
    assert len(fit) == 3
    for r in fit:
        assert abs(r.rel_error) < 1e-3, r.case_id


def test_errors_are_locked(rows: list) -> None:  # type: ignore[type-arg]
    locked = json.loads(LOCKED.read_text(encoding="utf-8"))
    assert {r.case_id for r in rows} == set(locked)
    for r in rows:
        assert r.rel_error == pytest.approx(locked[r.case_id], abs=0.02), r.case_id


def test_markdown_lists_every_case(rows: list) -> None:  # type: ignore[type-arg]
    text = render_markdown(rows)
    for r in rows:
        assert r.case_id in text
    assert "Median absolute error" in text
    assert "placement factor" in text


def test_towel_comparison_rows() -> None:
    from beverage_chill.validation import towel_comparison

    rows = towel_comparison()
    assert [r.airflow for r in rows] == ["restricted", "typical", "fan"]
    for r in rows:
        assert r.measured_plain_min > r.measured_towel_min
        assert r.model_plain_min == pytest.approx(r.measured_plain_min, rel=1e-3)
        assert r.model_towel_min < r.model_plain_min
        assert r.evaporated_g > 0
    unscaled = towel_comparison(h_m_uses_placement=False)
    assert all(u.model_towel_min <= s.model_towel_min for u, s in zip(unscaled, rows, strict=True))
