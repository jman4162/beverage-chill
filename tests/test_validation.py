import json
from pathlib import Path

import pytest

from beverage_chill.validation import render_markdown, validation_rows

LOCKED = Path(__file__).parent / "golden" / "validation_errors.json"


@pytest.fixture(scope="module")
def rows() -> list:  # type: ignore[type-arg]
    return validation_rows()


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
