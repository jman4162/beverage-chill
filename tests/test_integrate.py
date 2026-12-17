import math
from collections.abc import Sequence

import pytest

from beverage_chill.integrate import Event, solve
from beverage_chill.newton import newton_temperature_c, newton_time_s


def newton_rhs(t: float, y: Sequence[float]) -> list[float]:
    return [-(y[0] + 18.0) / 3000.0]


def test_matches_closed_form() -> None:
    sol = solve(newton_rhs, [21.0], 3600.0)
    assert sol.t[-1] == pytest.approx(3600.0)
    assert sol.y[-1][0] == pytest.approx(newton_temperature_c(3600, 21, -18, 3000), rel=1e-6)
    assert sol.terminated_by is None


def test_event_location() -> None:
    ev = Event("target", lambda t, y: y[0] - 5.0, terminal=True)
    sol = solve(newton_rhs, [21.0], 1e5, events=[ev])
    assert sol.events["target"] == pytest.approx(newton_time_s(21, 5, -18, 3000), abs=0.01)
    assert sol.terminated_by == "target"
    assert sol.y[-1][0] == pytest.approx(5.0, abs=1e-6)


def test_non_terminal_event_and_direction() -> None:
    rising = Event("rising", lambda t, y: y[0] - 5.0, direction=+1)
    falling = Event("falling", lambda t, y: y[0] - 5.0, direction=-1)
    sol = solve(newton_rhs, [21.0], 7200.0, events=[rising, falling])
    assert "rising" not in sol.events
    assert "falling" in sol.events
    assert sol.t[-1] == pytest.approx(7200.0)


def test_oscillator() -> None:
    sol = solve(lambda t, y: [y[1], -y[0]], [1.0, 0.0], 10.0, rtol=1e-9, atol=1e-12, max_step=0.5)
    assert sol.y[-1][0] == pytest.approx(math.cos(10.0), abs=1e-6)


def test_vector_atol_length_checked() -> None:
    with pytest.raises(ValueError):
        solve(newton_rhs, [21.0], 10.0, atol=[1e-6, 1e-6])


def test_nan_rhs_raises_instead_of_hanging() -> None:
    import math

    with pytest.raises(ValueError, match="non-finite"):
        solve(lambda t, y: [math.nan], [1.0], 10.0)


def test_non_finite_end_time_rejected() -> None:
    import math

    for bad in (math.nan, math.inf):
        with pytest.raises(ValueError, match="t_end"):
            solve(lambda t, y: [-y[0]], [1.0], bad)


def test_event_already_past_at_start_is_recorded_at_zero() -> None:
    ev = Event("below", lambda t, y: y[0] - 2.0)
    sol = solve(lambda t, y: [-y[0]], [1.0], 1.0, events=[ev])
    assert sol.events["below"] == 0.0


def test_summation_is_plain_left_to_right() -> None:
    # Python 3.12 made sum() of floats compensated, so results differed from 3.11. The integrator
    # adds left to right so every Python version (and a port) gets the same bits.
    from beverage_chill.integrate import _total

    values = [1e16, 1.0, -1e16]
    assert _total(values) == (1e16 + 1.0) + -1e16
