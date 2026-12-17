import pytest

from beverage_chill.units import (
    c_to_f,
    f_to_c,
    floz_to_ml,
    format_temperature,
    ml_to_floz,
    parse_duration,
    parse_temperature,
)


def test_conversions() -> None:
    assert f_to_c(32) == 0
    assert f_to_c(212) == pytest.approx(100)
    assert c_to_f(-40) == pytest.approx(-40)
    assert floz_to_ml(12) == pytest.approx(354.88, abs=0.01)
    assert ml_to_floz(floz_to_ml(16)) == pytest.approx(16)


@pytest.mark.parametrize(
    ("text", "unit", "expected"),
    [
        ("70F", "F", 21.111),
        ("70 °F", "C", 21.111),
        ("21c", "F", 21.0),
        ("-6F", "F", -21.111),
        ("273.15K", "F", 0.0),
        ("70", "F", 21.111),
        ("21", "C", 21.0),
    ],
)
def test_parse_temperature(text: str, unit: str, expected: float) -> None:
    assert parse_temperature(text, unit) == pytest.approx(expected, abs=1e-3)


@pytest.mark.parametrize("text", ["", "warm", "70X", "--5F"])
def test_parse_temperature_rejects(text: str) -> None:
    with pytest.raises(ValueError):
        parse_temperature(text)


@pytest.mark.parametrize(
    ("text", "seconds"),
    [("30m", 1800), ("1h", 3600), ("1h30m", 5400), ("90s", 90), ("45", 2700)],
)
def test_parse_duration(text: str, seconds: float) -> None:
    assert parse_duration(text) == seconds


@pytest.mark.parametrize("text", ["", "soon", "-5m", "1x"])
def test_parse_duration_rejects(text: str) -> None:
    with pytest.raises(ValueError):
        parse_duration(text)


def test_format() -> None:
    assert format_temperature(7.2222, "F") == "45°F"
    assert format_temperature(7.2222, "C") == "7.2°C"
