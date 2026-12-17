"""Adaptive Dormand-Prince 5(4) integrator with event location, in pure Python.

Kept dependency-free and deterministic so that a port to another language can reproduce the
results step for step.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

RHS = Callable[[float, Sequence[float]], list[float]]

_C = (0.0, 1 / 5, 3 / 10, 4 / 5, 8 / 9, 1.0, 1.0)
_A = (
    (),
    (1 / 5,),
    (3 / 40, 9 / 40),
    (44 / 45, -56 / 15, 32 / 9),
    (19372 / 6561, -25360 / 2187, 64448 / 6561, -212 / 729),
    (9017 / 3168, -355 / 33, 46732 / 5247, 49 / 176, -5103 / 18656),
    (35 / 384, 0.0, 500 / 1113, 125 / 192, -2187 / 6784, 11 / 84),
)
_B = _A[6]
_E = (
    71 / 57600,
    0.0,
    -71 / 16695,
    71 / 1920,
    -17253 / 339200,
    22 / 525,
    -1 / 40,
)


@dataclass(frozen=True)
class Event:
    """Root of ``func(t, y)``. direction −1 catches a + → − crossing, +1 the reverse, 0 both.

    A direction −1 event whose function is already ≤ 0 at the start is recorded at t = 0.
    """

    name: str
    func: Callable[[float, Sequence[float]], float]
    direction: int = -1
    terminal: bool = False


@dataclass(frozen=True)
class Solution:
    t: tuple[float, ...]
    y: tuple[tuple[float, ...], ...]
    events: dict[str, float] = field(default_factory=dict)
    terminated_by: str | None = None


def _total(values: Iterable[float]) -> float:
    """Left-to-right float addition. From Python 3.12 the built-in sum is compensated, so results
    would differ by version; plain addition gives the same bits everywhere and is easy to port."""
    acc = 0.0
    for v in values:
        acc += v
    return acc


def _step(
    rhs: RHS, t: float, y: Sequence[float], h: float, k1: list[float]
) -> tuple[list[float], list[float], list[float]]:
    """One Dormand-Prince step. Returns (y_new, error estimate, derivative at the new point)."""
    n = len(y)
    ks = [k1]
    for stage in range(1, 7):
        coeffs = _A[stage]
        yi = [y[i] + h * _total(a * ks[j][i] for j, a in enumerate(coeffs)) for i in range(n)]
        if stage == 6:
            y_new = yi
        ks.append(rhs(t + _C[stage] * h, yi))
    err = [h * _total(e * ks[j][i] for j, e in enumerate(_E)) for i in range(n)]
    return y_new, err, ks[6]


def _crossed(direction: int, g0: float, g1: float) -> bool:
    if direction < 0:
        return g0 > 0.0 >= g1
    if direction > 0:
        return g0 < 0.0 <= g1
    return (g0 > 0.0 >= g1) or (g0 < 0.0 <= g1)


def _locate(
    rhs: RHS,
    event: Event,
    t0: float,
    y0: Sequence[float],
    k1: list[float],
    h: float,
) -> tuple[float, list[float]]:
    """Bisection on the step length from (t0, y0) for the event's root."""
    lo, hi = 0.0, h
    y_hi = _step(rhs, t0, y0, hi, k1)[0]
    g0 = event.func(t0, y0)
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        y_mid = _step(rhs, t0, y0, mid, k1)[0]
        if _crossed(event.direction, g0, event.func(t0 + mid, y_mid)):
            hi, y_hi = mid, y_mid
        else:
            lo = mid
        if hi - lo < 1e-6:
            break
    return t0 + hi, y_hi


def solve(
    rhs: RHS,
    y0: Sequence[float],
    t_end: float,
    *,
    events: Sequence[Event] = (),
    rtol: float = 1e-6,
    atol: float | Sequence[float] = 1e-6,
    first_step: float = 1.0,
    max_step: float = 60.0,
    max_steps: int = 1_000_000,
) -> Solution:
    """Integrate y' = rhs(t, y) from t = 0 to ``t_end`` or the first terminal event."""
    n = len(y0)
    atols = [float(atol)] * n if isinstance(atol, int | float) else [float(a) for a in atol]
    if len(atols) != n:
        raise ValueError(f"atol has {len(atols)} entries for {n} state variables")

    if not math.isfinite(t_end) or t_end < 0:
        raise ValueError(f"t_end must be finite and non-negative, got {t_end}")
    t = 0.0
    y = [float(v) for v in y0]
    if not all(math.isfinite(v) for v in y):
        raise ValueError("integration failed: non-finite initial state")
    ts: list[float] = [t]
    ys: list[tuple[float, ...]] = [tuple(y)]
    found: dict[str, float] = {}
    for event in events:
        if event.direction < 0 and event.func(t, y) <= 0.0:
            # A falling event that is already at or below zero has happened at t = 0.
            found[event.name] = 0.0
            if event.terminal:
                return Solution(tuple(ts), tuple(ys), found, event.name)
    k1 = rhs(t, y)
    if not all(math.isfinite(v) for v in k1):
        raise ValueError("integration failed: the model produced a non-finite value at t = 0")
    h = min(first_step, max_step, t_end)

    for _ in range(max_steps):
        if t >= t_end:
            return Solution(tuple(ts), tuple(ys), found, None)
        h = min(h, max_step, t_end - t)
        y_new, err, k7 = _step(rhs, t, y, h, k1)
        norm = math.sqrt(
            _total(
                (err[i] / (atols[i] + rtol * max(abs(y[i]), abs(y_new[i])))) ** 2 for i in range(n)
            )
            / n
        )
        if not (math.isfinite(norm) and all(math.isfinite(v) for v in k7)):
            # A stage left the physical range; retry with a much shorter step.
            h *= 0.25
            if h < 1e-8:
                raise ValueError(
                    f"integration failed: the model produced a non-finite value at t = {t}"
                )
            continue
        if norm > 1.0:
            h *= max(0.2, 0.9 * norm**-0.2)
            if h < 1e-10:
                raise RuntimeError(f"step size underflow at t = {t}")
            continue

        t_new = t + h
        hits: list[tuple[float, Event, list[float]]] = []
        for event in events:
            if event.name in found:
                continue
            if _crossed(event.direction, event.func(t, y), event.func(t_new, y_new)):
                t_hit, y_hit = _locate(rhs, event, t, y, k1, h)
                hits.append((t_hit, event, y_hit))
        hits.sort(key=lambda item: item[0])
        for t_hit, event, y_hit in hits:
            found[event.name] = t_hit
            if event.terminal:
                ts.append(t_hit)
                ys.append(tuple(y_hit))
                return Solution(tuple(ts), tuple(ys), found, event.name)

        t, y, k1 = t_new, y_new, k7
        ts.append(t)
        ys.append(tuple(y))
        factor = 5.0 if norm == 0.0 else min(5.0, max(0.2, 0.9 * norm**-0.2))
        h *= factor

    raise RuntimeError(f"no solution within {max_steps} steps")
