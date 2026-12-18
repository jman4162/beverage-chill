import pytest

from beverage_chill.environments import freezer, fridge, ice_bath, salt_ice_bath
from beverage_chill.estimate import compare_methods, estimate, towel_effect
from beverage_chill.units import f_to_c


def codes(e) -> set[str]:  # type: ignore[no-untyped-def]
    return {w.code for w in e.warnings}


def test_unknown_airflow_range_brackets_estimate() -> None:
    e = estimate("ipa", "can-12oz", f_to_c(70), environment=freezer(f_to_c(0)))
    assert e.minutes is not None and e.range_minutes is not None
    lo, hi = e.range_minutes
    assert lo < e.minutes < hi
    assert e.check_at_minutes is not None and e.check_at_minutes <= lo
    assert e.target_c == pytest.approx(f_to_c(45))
    assert e.can_freeze
    assert "can_freeze" in codes(e)
    assert e.equivalent_tau_minutes is not None and e.equivalent_tau_minutes > e.minutes / 2


def test_known_airflow_range_uses_range_factor() -> None:
    e = estimate("ipa", "can-12oz", 21.0, environment=freezer(-18, "typical"))
    assert e.range_minutes is not None and e.minutes is not None
    lo, hi = e.range_minutes
    assert lo < e.minutes < hi
    assert hi / lo < 2.0


def test_check_at_rounding() -> None:
    e = estimate("ipa", "can-12oz", 21.0, environment=freezer(-18))
    assert e.check_at_minutes is not None
    assert e.check_at_minutes % 5 == 0
    fast = estimate("american-lager", "can-12oz", 21.0, environment=salt_ice_bath(-10))
    assert fast.check_at_minutes is not None and fast.check_at_minutes >= 1
    assert fast.check_at_minutes == int(fast.check_at_minutes)


def test_unreachable_target() -> None:
    e = estimate("american-lager", "can-12oz", 21, target_c=0.0, environment=ice_bath())
    assert e.minutes is None
    assert "unreachable" in codes(e)


def test_already_cold() -> None:
    e = estimate("american-lager", "can-12oz", 3.0, target_c=5.0)
    assert e.minutes == 0
    assert "already_cold" in codes(e)


def test_start_below_freezing_point_rejected() -> None:
    with pytest.raises(ValueError, match="freezing point"):
        estimate("american-lager", "can-12oz", -5.0)


def test_not_reached_within_six_hours() -> None:
    e = estimate("water", "pet-2l", 21, target_c=4.5, environment=fridge(4.0))
    assert e.minutes is None
    assert "not_reached" in codes(e)


def test_fridge_cannot_freeze_and_assumed_range_warns() -> None:
    e = estimate("cider", "bottle-12oz", 21, environment=fridge())
    assert not e.can_freeze
    assert "assumed_serving_range" in codes(e)
    assert e.bulk_freeze_minutes_fast is None


def test_salt_ice_wall_ice_and_near_freezing() -> None:
    e = estimate("american-lager", "can-12oz", 21, target_c=-1.5, environment=salt_ice_bath(-16))
    assert "target_near_freezing" in codes(e)
    assert e.wall_freeze_minutes_fast is not None
    assert e.bulk_freeze_minutes_fast is not None
    assert e.wall_freeze_minutes_fast < e.bulk_freeze_minutes_fast


def test_towel_flag_warns() -> None:
    e = estimate("pilsner", "bottle-12oz", 21, towel=True, environment=freezer(-18, "typical"))
    assert "towel_experimental" in codes(e)
    plain = estimate("pilsner", "bottle-12oz", 21, environment=freezer(-18, "typical"))
    assert e.minutes is not None and plain.minutes is not None
    assert e.minutes < plain.minutes


def test_compare_and_towel_effect_shapes() -> None:
    default = compare_methods("pilsner", "can-12oz", 21)
    assert (
        default[1].label == "Fridge" and default[1].minutes is None
    )  # 38 °F is below a 4 °C fridge
    m = compare_methods("pilsner", "can-12oz", 21, target_c=7.0)
    assert len(m) == 4
    assert m[0].label.startswith("Freezer")
    assert all(x.minutes is not None for x in m)
    salt = m[-1].minutes
    assert salt is not None and all(salt <= (x.minutes or 0) for x in m)
    rows = towel_effect("pilsner", "bottle-12oz", 21)
    assert [r.airflow for r in rows] == ["restricted", "typical", "fan"]
    assert all(r.change_pct is not None and r.change_pct < 0 for r in rows)


def test_check_at_never_after_fast_end() -> None:
    e = estimate("american-lager", "can-12oz", f_to_c(36), environment=salt_ice_bath(-16))
    assert e.range_minutes is not None and e.check_at_minutes is not None
    assert e.check_at_minutes <= e.range_minutes[0]
    assert e.check_at_minutes > 0


def test_wall_ice_warning_when_wall_starts_frozen() -> None:
    e = estimate("american-lager", "can-12oz", 8.0, target_c=5.0, environment=salt_ice_bath(-10))
    assert e.wall_freeze_minutes_fast == 0.0
    assert "wall_ice" in codes(e)


def test_unknown_airflow_range_respects_placement_factor() -> None:
    e = estimate("ipa", "can-12oz", 21.1, environment=freezer(-18, "unknown", placement_factor=2.0))
    assert e.minutes is not None and e.range_minutes is not None
    lo, hi = e.range_minutes
    assert lo < e.minutes < hi
    assert e.check_at_minutes is not None and e.check_at_minutes <= lo


def test_target_below_freezing_has_no_ready_time() -> None:
    # 20°F in a 14°F salt-ice bath: the lager (freezing near 28°F) would freeze first.
    e = estimate(
        "american-lager",
        "can-12oz",
        f_to_c(70),
        target_c=f_to_c(20),
        environment=salt_ice_bath(-10),
    )
    assert e.minutes is None
    assert e.range_minutes is None
    assert e.check_at_minutes is None
    assert "below_freezing" in codes(e)
    assert "target_near_freezing" not in codes(e)
    assert "wall_ice" not in codes(e)
    assert e.bulk_freeze_minutes_fast is not None and e.wall_freeze_minutes_fast is not None


def test_target_at_freezing_point_counts_as_below() -> None:
    fp = estimate("american-lager", "can-12oz", 21.0, environment=salt_ice_bath(-10)).freezing_point
    e = estimate(
        "american-lager", "can-12oz", 21.0, target_c=fp.celsius, environment=salt_ice_bath(-10)
    )
    assert e.minutes is None and "below_freezing" in codes(e)


def test_target_just_above_freezing_keeps_time_and_note() -> None:
    fp = estimate("american-lager", "can-12oz", 21.0, environment=salt_ice_bath(-10)).freezing_point
    e = estimate(
        "american-lager",
        "can-12oz",
        21.0,
        target_c=fp.celsius + 0.5,
        environment=salt_ice_bath(-10),
    )
    assert e.minutes is not None
    assert "target_near_freezing" in codes(e)
    assert "below_freezing" not in codes(e)


def test_below_freezing_target_where_it_cannot_freeze_is_unreachable() -> None:
    e = estimate("american-lager", "can-12oz", 21.0, target_c=-5.0, environment=ice_bath())
    assert e.minutes is None
    assert "unreachable" in codes(e) and "below_freezing" not in codes(e)


def test_compare_methods_gives_no_time_below_freezing() -> None:
    rows = compare_methods("american-lager", "can-12oz", 21.0, target_c=f_to_c(20))
    assert all(r.minutes is None for r in rows)
