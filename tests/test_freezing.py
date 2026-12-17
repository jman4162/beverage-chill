from dataclasses import replace

import pytest

from beverage_chill.beverages import get_beverage, list_beverages
from beverage_chill.freezing import (
    beer_rule_freezing_c,
    colligative_freezing_c,
    ethanol_water_freezing_c,
    freezing_point,
    sucrose_depression_c,
)
from beverage_chill.units import c_to_f


def test_tables() -> None:
    assert ethanol_water_freezing_c(0) == 0
    assert ethanol_water_freezing_c(4.8) == -2
    assert ethanol_water_freezing_c(3.65) == pytest.approx(-1.5)
    assert sucrose_depression_c(0) == 0
    assert sucrose_depression_c(12) == pytest.approx(0.72)
    assert sucrose_depression_c(30) > sucrose_depression_c(24)


def test_spirits_rejected() -> None:
    with pytest.raises(ValueError, match="spirits"):
        ethanol_water_freezing_c(30)
    vodka = replace(get_beverage("water"), abv_pct=40.0)
    with pytest.raises(ValueError, match="spirits"):
        freezing_point(vodka)


def test_beer_rule_matches_patent_table() -> None:  # US 9,903,644 Table 1
    assert c_to_f(beer_rule_freezing_c(4.0, 11.5)) == pytest.approx(27.6, abs=0.5)
    assert c_to_f(beer_rule_freezing_c(5.5, 16.5)) == pytest.approx(26.5, abs=0.5)


def test_methods_agree_for_every_beer_style() -> None:
    for b in list_beverages():
        oe = b.original_extract_plato()
        if b.category == "beer" and oe is not None:
            rule = beer_rule_freezing_c(b.abw_pct(), oe)
            assert abs(rule - colligative_freezing_c(b)) <= 0.5, b.id


def test_beer_uses_brewing_rule() -> None:
    fp = freezing_point(get_beverage("pilsner"))
    assert fp.method == "brewing-rule"
    assert -2.6 < fp.celsius < -2.0


@pytest.mark.parametrize(("abv", "purdue_f"), [(10, 25), (12, 23), (14, 21)])
def test_wine_against_purdue(abv: float, purdue_f: float) -> None:
    wine = replace(get_beverage("wine-white"), abv_pct=abv)
    assert c_to_f(freezing_point(wine).celsius) == pytest.approx(purdue_f, abs=2.0)


def test_water_and_cola() -> None:
    assert freezing_point(get_beverage("water")).celsius == 0.0
    cola = freezing_point(get_beverage("cola")).celsius
    assert c_to_f(cola) == pytest.approx(30.0, abs=1.0)  # patent "fizzy orange" 30.0 °F
