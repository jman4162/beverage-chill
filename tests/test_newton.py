import math

import pytest

from beverage_chill.newton import (
    equivalent_tau_s,
    newton_temperature_c,
    newton_time_s,
    tau_from_reading,
)


def test_newton_edges() -> None:
    assert newton_time_s(4, 5, -18, 3000) == 0
    assert newton_time_s(21, 0, 0, 3000) == math.inf
    assert newton_time_s(21, -20, -18, 3000) == math.inf


def test_round_trip() -> None:
    measured = newton_temperature_c(1800, 21, -18, 2500)
    assert tau_from_reading(21, -18, 1800, measured) == pytest.approx(2500)
    t = newton_time_s(21, 5, -18, 2500)
    assert newton_temperature_c(t, 21, -18, 2500) == pytest.approx(5)
    assert equivalent_tau_s(t, 21, 5, -18) == pytest.approx(2500)


@pytest.mark.parametrize("measured", [-20.0, 21.0, 25.0])
def test_bad_reading(measured: float) -> None:
    with pytest.raises(ValueError):
        tau_from_reading(21, -18, 1800, measured)
