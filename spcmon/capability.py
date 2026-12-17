"""Process capability (Cp, Cpk) and performance (Pp, Ppk) indices with a Cpk confidence interval."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from statistics import NormalDist

import numpy as np

from .constants import factors

_N = NormalDist()


@dataclass(frozen=True)
class Capability:
    n_obs: int
    mean: float
    sigma_within: float
    sigma_overall: float
    lsl: float | None
    usl: float | None
    cp: float | None
    cpk: float
    pp: float | None
    ppk: float
    cpk_ci: tuple[float, float]
    ppm_expected: float
    ppm_observed: float
    verdict: str

    def to_dict(self) -> dict:
        return asdict(self)


def verdict_for(cpk: float) -> str:
    if cpk >= 1.67:
        return "excellent"
    if cpk >= 1.33:
        return "capable"
    if cpk >= 1.0:
        return "marginal"
    return "not capable"


def _indices(mean, sigma, lsl, usl):
    cpu = (usl - mean) / (3 * sigma) if usl is not None else None
    cpl = (mean - lsl) / (3 * sigma) if lsl is not None else None
    cp = (usl - lsl) / (6 * sigma) if (usl is not None and lsl is not None) else None
    cpk = min(v for v in (cpu, cpl) if v is not None)
    return cp, cpk


def within_sigma(data) -> float:
    """Short-term sigma: R̄/d2 for subgrouped data, MR̄/1.128 for individuals."""
    x = np.asarray(data, dtype=float)
    if x.ndim == 2 and x.shape[1] >= 2:
        return float((x.max(axis=1) - x.min(axis=1)).mean() / factors(x.shape[1]).d2)
    flat = x.reshape(-1)
    if flat.size < 2:
        raise ValueError("need at least 2 observations")
    return float(np.abs(np.diff(flat)).mean() / factors(2).d2)


def capability(data, lsl: float | None = None, usl: float | None = None,
               sigma_within: float | None = None, confidence: float = 0.95) -> Capability:
    """Capability study. ``data`` is (subgroups x n) or 1-D individuals; one-sided specs allowed."""
    if lsl is None and usl is None:
        raise ValueError("give at least one specification limit")
    if lsl is not None and usl is not None and lsl >= usl:
        raise ValueError("LSL must be below USL")
    x = np.asarray(data, dtype=float)
    flat = x.reshape(-1)
    n = flat.size
    if n < 2:
        raise ValueError("need at least 2 observations")
    mean = float(flat.mean())
    s_overall = float(flat.std(ddof=1))
    s_within = float(sigma_within) if sigma_within is not None else within_sigma(x)
    if s_within <= 0 or s_overall <= 0:
        raise ValueError("data has zero variation")

    cp, cpk = _indices(mean, s_within, lsl, usl)
    pp, ppk = _indices(mean, s_overall, lsl, usl)

    z = _N.inv_cdf(0.5 + confidence / 2)
    se = math.sqrt(1.0 / (9 * n) + cpk * cpk / (2 * (n - 1)))  # Bissell (1990)
    ci = (cpk - z * se, cpk + z * se)

    p_out = 0.0
    if lsl is not None:
        p_out += _N.cdf((lsl - mean) / s_within)
    if usl is not None:
        p_out += 1 - _N.cdf((usl - mean) / s_within)
    out_obs = 0
    if lsl is not None:
        out_obs += int((flat < lsl).sum())
    if usl is not None:
        out_obs += int((flat > usl).sum())

    return Capability(
        n_obs=n, mean=mean, sigma_within=s_within, sigma_overall=s_overall, lsl=lsl, usl=usl,
        cp=cp, cpk=cpk, pp=pp, ppk=ppk, cpk_ci=ci, ppm_expected=p_out * 1e6,
        ppm_observed=out_obs / n * 1e6, verdict=verdict_for(cpk),
    )
