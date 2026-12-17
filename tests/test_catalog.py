import pytest

from beverage_chill._data import UnknownIdError
from beverage_chill.beverages import get_beverage, list_beverages
from beverage_chill.containers import get_container, get_material, list_containers
from beverage_chill.serving import default_target_c, serving_range_c
from beverage_chill.units import f_to_c


def test_every_entry_is_sourced() -> None:
    for c in list_containers():
        assert c.sources or c.assumptions, c.id
    for b in list_beverages():
        assert b.sources or b.serving_is_assumption, b.id
        if b.serving_f is not None:
            assert b.serving_source or b.serving_is_assumption, b.id


def test_can_geometry() -> None:
    c = get_container("can-12oz")
    assert c.liquid_height_m() == pytest.approx(0.104, rel=0.03)
    assert c.heat_transfer_area_m2() == pytest.approx(0.0284, rel=0.05)
    for c in list_containers():
        assert c.liquid_height_m() < c.height_mm / 1000, c.id


def test_bottle_has_no_metal_lid_area() -> None:
    b = get_container("bottle-12oz")
    assert not b.metal_lid
    expected = b.side_area_m2() + 3.141592653589793 * (b.outer_diameter_mm / 1000) ** 2 / 4
    assert b.heat_transfer_area_m2() == pytest.approx(expected)


def test_glass_wall_resistance_exceeds_aluminum() -> None:
    assert (
        get_container("bottle-12oz").wall_resistance_area()
        > 100 * get_container("can-12oz").wall_resistance_area()
    )
    assert get_material("glass").k == pytest.approx(1.0)


def test_unknown_id_suggests() -> None:
    with pytest.raises(UnknownIdError, match="can-12oz"):
        get_container("can-12-oz")
    with pytest.raises(UnknownIdError, match="did you mean"):
        get_beverage("ipaa")


def test_beer_composition() -> None:
    p = get_beverage("pilsner")
    assert p.original_extract_plato() == pytest.approx(11.7, abs=0.2)
    assert p.dissolved_solids_pct() == pytest.approx(3.9, abs=0.3)
    assert 1003 < p.density() < 1012
    assert 4000 < p.cp() < 4120
    assert p.mass_kg(355) == pytest.approx(0.355 * p.density() / 1000)


def test_sweet_drink_composition() -> None:
    cola = get_beverage("cola")
    assert cola.original_extract_plato() is None
    assert cola.dissolved_solids_pct() == pytest.approx(10.6)
    assert cola.density() == pytest.approx(1039, abs=3)


def test_default_target_is_lower_bound() -> None:
    t, label = default_target_c(get_beverage("ipa"))
    assert t == pytest.approx(f_to_c(45))
    assert "AHA" in label
    assert "assum" in default_target_c(get_beverage("cider"))[1]
    lo, hi = serving_range_c(get_beverage("wine-red")) or (0.0, 0.0)
    assert (lo, hi) == (pytest.approx(f_to_c(60)), pytest.approx(f_to_c(65)))


def test_hazy_ipa_uses_bjcp_21c_midpoints() -> None:
    from beverage_chill.freezing import freezing_point

    hazy = get_beverage("hazy-ipa")
    assert hazy.abv_pct == 7.5
    assert hazy.original_gravity == 1.0725
    assert hazy.serving_f == (45, 50)
    assert any("21C" in s for s in hazy.sources)
    assert -4.0 < freezing_point(hazy).celsius < freezing_point(get_beverage("ipa")).celsius
