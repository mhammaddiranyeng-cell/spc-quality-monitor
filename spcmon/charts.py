"""Shewhart control limits: X̄-R, X̄-S and individuals/moving-range (I-MR) charts.

Phase I ("is the reference data itself in control?") is handled by ``phase1_limits``,
which repeatedly drops out-of-control subgroups and recomputes the limits - the standard
textbook procedure for establishing trial control limits.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace

import numpy as np

from .constants import factors

CHARTS = ("xbar_r", "xbar_s", "imr")


@dataclass(frozen=True)
class Limits:
    center: float
    lcl: float
    ucl: float

    @property
    def sigma(self) -> float:
        """Standard deviation of the plotted statistic implied by 3-sigma limits."""
        return (self.ucl - self.center) / 3.0

    def contains(self, value: float) -> bool:
        return self.lcl <= value <= self.ucl


@dataclass(frozen=True)
class ControlLimits:
    chart: str
    n: int
    mean: Limits
    spread: Limits
    sigma_within: float
    subgroups_used: int
    excluded: tuple[int, ...] = ()

    @property
    def mean_name(self) -> str:
        return "X" if self.chart == "imr" else "X̄"

    @property
    def spread_name(self) -> str:
        return {"xbar_r": "R", "xbar_s": "S", "imr": "MR"}[self.chart]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["excluded"] = list(self.excluded)
        return d


def _check_chart(chart: str) -> None:
    if chart not in CHARTS:
        raise ValueError(f"unknown chart {chart!r}; choose one of {CHARTS}")


def as_subgroups(samples, chart: str = "xbar_r") -> np.ndarray:
    """Validate data: 2-D (subgroups x n) for X̄ charts, 1-D for I-MR."""
    _check_chart(chart)
    arr = np.asarray(samples, dtype=float)
    if np.isnan(arr).any():
        raise ValueError("data contains missing values")
    if chart == "imr":
        return arr.reshape(-1)
    if arr.ndim != 2 or arr.shape[1] < 2:
        raise ValueError("X̄ charts need a 2-D array of shape (subgroups, n) with n >= 2")
    return arr


def subgroup_stats(samples, chart: str = "xbar_r") -> tuple[np.ndarray, np.ndarray]:
    """Return the plotted statistics (means, spreads). For I-MR the first MR is NaN."""
    arr = as_subgroups(samples, chart)
    if chart == "imr":
        mr = np.full(arr.shape, np.nan)
        mr[1:] = np.abs(np.diff(arr))
        return arr.copy(), mr
    means = arr.mean(axis=1)
    if chart == "xbar_r":
        spreads = arr.max(axis=1) - arr.min(axis=1)
    else:
        spreads = arr.std(axis=1, ddof=1)
    return means, spreads


def estimate_limits(samples, chart: str = "xbar_r") -> ControlLimits:
    """Compute 3-sigma limits from all the given data (no Phase I revision)."""
    arr = as_subgroups(samples, chart)
    if chart == "imr":
        if arr.size < 3:
            raise ValueError("I-MR chart needs at least 3 observations")
        f = factors(2)
        mrbar = float(np.abs(np.diff(arr)).mean())
        sigma = mrbar / f.d2
        center = float(arr.mean())
        return ControlLimits(
            chart="imr",
            n=1,
            mean=Limits(center, center - 3 * sigma, center + 3 * sigma),
            spread=Limits(mrbar, 0.0, f.D4 * mrbar),
            sigma_within=sigma,
            subgroups_used=int(arr.size),
        )

    k, n = arr.shape
    if k < 2:
        raise ValueError("need at least 2 subgroups")
    f = factors(n)
    means, spreads = subgroup_stats(arr, chart)
    xbarbar, sbar = float(means.mean()), float(spreads.mean())
    if chart == "xbar_r":
        sigma = sbar / f.d2
        mean_l = Limits(xbarbar, xbarbar - f.A2 * sbar, xbarbar + f.A2 * sbar)
        spread_l = Limits(sbar, f.D3 * sbar, f.D4 * sbar)
    else:
        sigma = sbar / f.c4
        mean_l = Limits(xbarbar, xbarbar - f.A3 * sbar, xbarbar + f.A3 * sbar)
        spread_l = Limits(sbar, f.B3 * sbar, f.B4 * sbar)
    return ControlLimits(chart, n, mean_l, spread_l, float(sigma), k)


def limits_from_standard(mu: float, sigma: float, n: int, chart: str = "xbar_r") -> ControlLimits:
    """Limits from a known/target process mean and sigma (no data needed)."""
    _check_chart(chart)
    if sigma <= 0:
        raise ValueError("sigma must be positive")
    if chart == "imr":
        f = factors(2)
        return ControlLimits(
            "imr", 1, Limits(mu, mu - 3 * sigma, mu + 3 * sigma),
            Limits(f.d2 * sigma, 0.0, f.D4 * f.d2 * sigma), sigma, 0,
        )
    f = factors(n)
    s_mean = sigma / np.sqrt(n)
    mean_l = Limits(mu, mu - 3 * s_mean, mu + 3 * s_mean)
    if chart == "xbar_r":
        spread_l = Limits(f.d2 * sigma, max(0.0, (f.d2 - 3 * f.d3) * sigma), (f.d2 + 3 * f.d3) * sigma)
    else:
        s_s = sigma * np.sqrt(1 - f.c4**2)
        spread_l = Limits(f.c4 * sigma, max(0.0, f.c4 * sigma - 3 * s_s), f.c4 * sigma + 3 * s_s)
    return ControlLimits(chart, n, mean_l, spread_l, float(sigma), 0)


def phase1_limits(samples, chart: str = "xbar_r", max_iter: int = 10, min_fraction: float = 0.5) -> ControlLimits:
    """Trial limits with iterative removal of out-of-control Phase I subgroups.

    ``excluded`` lists the indices (into ``samples``) that were dropped. Revision stops
    when nothing is out of control, after ``max_iter`` passes, or when removing more
    would leave less than ``min_fraction`` of the data.
    """
    arr = as_subgroups(samples, chart)
    total = len(arr)
    keep = np.ones(total, dtype=bool)
    means, spreads = subgroup_stats(arr, chart)
    for _ in range(max_iter):
        lim = estimate_limits(arr[keep], chart)
        out = keep & ((means < lim.mean.lcl) | (means > lim.mean.ucl))
        if chart != "imr":
            out |= keep & ((spreads < lim.spread.lcl) | (spreads > lim.spread.ucl))
        if not out.any():
            break
        if (keep & ~out).sum() < max(min_fraction * total, 3):
            break
        keep &= ~out
    lim = estimate_limits(arr[keep], chart)
    return replace(lim, excluded=tuple(int(i) for i in np.flatnonzero(~keep)))
