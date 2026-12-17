"""Western Electric / Nelson run rules for detecting non-random patterns.

Rules are evaluated on the standardised statistic z = (x - center) / sigma, where sigma
is the standard deviation of the plotted statistic (e.g. sigma / sqrt(n) on an X̄ chart).
Each rule is checked "at index i", i.e. using only points up to and including i, so the
same code works for streaming (online) and batch evaluation.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

RULES: dict[int, str] = {
    1: "1 point beyond 3σ",
    2: "9 points in a row on the same side of the center line",
    3: "6 points in a row steadily increasing or decreasing",
    4: "14 points in a row alternating up and down",
    5: "2 of 3 points beyond 2σ on the same side",
    6: "4 of 5 points beyond 1σ on the same side",
    7: "15 points in a row within 1σ of the center line",
    8: "8 points in a row beyond 1σ on both sides",
}

WINDOW = {1: 1, 2: 9, 3: 6, 4: 14, 5: 3, 6: 5, 7: 15, 8: 8}
ALL_RULES = tuple(RULES)
MAX_WINDOW = max(WINDOW.values())


@dataclass(frozen=True)
class Violation:
    rule: int
    index: int
    direction: str
    z: float
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


def check_rule(rule: int, z: np.ndarray, i: int) -> bool:
    """True if ``rule`` is violated by the pattern ending at index ``i`` of ``z``."""
    w = WINDOW[rule]
    if i < w - 1:
        return False
    win = z[i - w + 1 : i + 1]
    if rule == 1:
        return bool(abs(win[0]) > 3)
    if rule == 2:
        return bool((win > 0).all() or (win < 0).all())
    if rule == 3:
        d = np.diff(win)
        return bool((d > 0).all() or (d < 0).all())
    if rule == 4:
        d = np.diff(win)
        return bool((d != 0).all() and (d[:-1] * d[1:] < 0).all())
    if rule == 5:
        cur = win[-1]
        if cur > 2:
            return bool((win > 2).sum() >= 2)
        if cur < -2:
            return bool((win < -2).sum() >= 2)
        return False
    if rule == 6:
        cur = win[-1]
        if cur > 1:
            return bool((win > 1).sum() >= 4)
        if cur < -1:
            return bool((win < -1).sum() >= 4)
        return False
    if rule == 7:
        return bool((np.abs(win) < 1).all())
    if rule == 8:
        return bool((np.abs(win) > 1).all() and (win > 0).any() and (win < 0).any())
    raise ValueError(f"unknown rule {rule}")


def rule_direction(rule: int, z: np.ndarray, i: int) -> str:
    if rule == 3:
        return "up" if z[i] > z[i - 1] else "down"
    if rule == 4:
        return "alternating"
    if rule == 7:
        return "inside"
    if rule == 8:
        return "both"
    return "up" if z[i] > 0 else "down"


class RuleTracker:
    """Online rule evaluation with de-duplication.

    A run that keeps violating the same rule (e.g. 12 points above the center line) is
    reported once, when it first completes; rule 1 is reported for every point beyond 3σ.
    """

    def __init__(self, rules=ALL_RULES):
        bad = set(rules) - set(RULES)
        if bad:
            raise ValueError(f"unknown rules: {sorted(bad)}")
        self.rules = tuple(sorted(set(rules)))
        self._z: list[float] = []
        self._active: set[int] = set()
        self.count = 0

    def update(self, z: float) -> list[Violation]:
        self._z.append(float(z))
        if len(self._z) > MAX_WINDOW:
            self._z.pop(0)
        zs = np.asarray(self._z)
        i = len(zs) - 1
        out, active = [], set()
        for r in self.rules:
            if check_rule(r, zs, i):
                active.add(r)
                if r == 1 or r not in self._active:
                    out.append(Violation(r, self.count, rule_direction(r, zs, i), float(z), RULES[r]))
        self._active = active
        self.count += 1
        return out


def evaluate(values, center: float, sigma: float, rules=ALL_RULES) -> list[Violation]:
    """Batch evaluation of run rules over a whole series."""
    if sigma <= 0:
        raise ValueError("sigma must be positive")
    tracker = RuleTracker(rules)
    out: list[Violation] = []
    for v in np.asarray(values, dtype=float):
        out.extend(tracker.update((v - center) / sigma))
    return out
