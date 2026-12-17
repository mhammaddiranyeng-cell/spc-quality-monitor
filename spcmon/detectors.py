"""Memory-based detectors for small sustained shifts: tabular CUSUM and EWMA.

Default parameters are calibrated so that, like a 3-sigma Shewhart chart, each has an
in-control average run length (ARL0) of about 370 subgroups:

* CUSUM  k = 0.5, h = 4.77  (tuned for a 1σ shift)
* EWMA   λ = 0.2, L = 2.86
"""

from __future__ import annotations

import math

import numpy as np

CUSUM_K, CUSUM_H = 0.5, 4.77
EWMA_LAMBDA, EWMA_L = 0.2, 2.86


class Cusum:
    """Two-sided tabular CUSUM on a statistic with known target and standard deviation."""

    def __init__(self, target: float, sigma: float, k: float = CUSUM_K, h: float = CUSUM_H,
                 reset_on_signal: bool = True):
        if sigma <= 0:
            raise ValueError("sigma must be positive")
        self.target, self.sigma, self.k, self.h = target, sigma, k, h
        self.reset_on_signal = reset_on_signal
        self.cplus = self.cminus = 0.0
        self.history: list[tuple[float, float]] = []

    def update(self, x: float) -> str | None:
        z = (x - self.target) / self.sigma
        self.cplus = max(0.0, self.cplus + z - self.k)
        self.cminus = max(0.0, self.cminus - z - self.k)
        self.history.append((self.cplus, self.cminus))
        signal = "up" if self.cplus > self.h else "down" if self.cminus > self.h else None
        if signal and self.reset_on_signal:
            self.cplus = self.cminus = 0.0
        return signal


class Ewma:
    """EWMA chart with exact (time-varying) control limits."""

    def __init__(self, target: float, sigma: float, lam: float = EWMA_LAMBDA, L: float = EWMA_L):
        if not 0 < lam <= 1:
            raise ValueError("lambda must be in (0, 1]")
        if sigma <= 0:
            raise ValueError("sigma must be positive")
        self.target, self.sigma, self.lam, self.L = target, sigma, lam, L
        self.z = target
        self.t = 0
        self._state: str | None = None
        self.history: list[tuple[float, float, float]] = []

    def halfwidth(self, t: int) -> float:
        lam = self.lam
        return self.L * self.sigma * math.sqrt(lam / (2 - lam) * (1 - (1 - lam) ** (2 * t)))

    def update(self, x: float) -> str | None:
        """Return 'up'/'down' when the EWMA *crosses* a limit (not on every point outside)."""
        self.t += 1
        self.z = self.lam * x + (1 - self.lam) * self.z
        w = self.halfwidth(self.t)
        lo, hi = self.target - w, self.target + w
        self.history.append((self.z, lo, hi))
        state = "up" if self.z > hi else "down" if self.z < lo else None
        signal = state if state and state != self._state else None
        self._state = state
        return signal


def cusum_series(values, target: float, sigma: float, k: float = CUSUM_K, h: float = CUSUM_H,
                 reset_on_signal: bool = True):
    """Batch CUSUM. Returns (cplus, cminus, signals) where signals is [(index, direction)]."""
    c = Cusum(target, sigma, k, h, reset_on_signal)
    signals = []
    for i, v in enumerate(np.asarray(values, dtype=float)):
        s = c.update(v)
        if s:
            signals.append((i, s))
    hist = np.asarray(c.history).reshape(-1, 2)
    return hist[:, 0], hist[:, 1], signals


def ewma_series(values, target: float, sigma: float, lam: float = EWMA_LAMBDA, L: float = EWMA_L):
    """Batch EWMA. Returns (z, lcl, ucl, signals)."""
    e = Ewma(target, sigma, lam, L)
    signals = []
    for i, v in enumerate(np.asarray(values, dtype=float)):
        s = e.update(v)
        if s:
            signals.append((i, s))
    hist = np.asarray(e.history).reshape(-1, 3)
    return hist[:, 0], hist[:, 1], hist[:, 2], signals
