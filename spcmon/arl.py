"""Average run length (ARL): how many subgroups until a detector signals.

ARL0 (no shift) measures the false-alarm rate; ARL1 (with a shift) measures detection
speed. Shifts are in units of the plotted statistic's sigma (sigma/sqrt(n) on an X̄ chart).
Shewhart ARL has a closed form; CUSUM and EWMA are estimated by vectorised Monte Carlo.
"""

from __future__ import annotations

import math
from statistics import NormalDist

import numpy as np

from .detectors import CUSUM_H, CUSUM_K, EWMA_L, EWMA_LAMBDA

DETECTORS = ("shewhart", "cusum", "ewma")
_N = NormalDist()


def shewhart_arl(shift: float, L: float = 3.0) -> float:
    """Exact ARL of a Shewhart chart with ±L sigma limits for a mean shift of ``shift`` sigma."""
    p = _N.cdf(-L - shift) + (1.0 - _N.cdf(L - shift))
    return 1.0 / p


def run_lengths(detector: str, shift: float, runs: int = 2000, max_len: int = 5000, seed: int = 0,
                k: float = CUSUM_K, h: float = CUSUM_H, lam: float = EWMA_LAMBDA,
                L_ewma: float = EWMA_L, L_shewhart: float = 3.0) -> np.ndarray:
    """Simulate ``runs`` independent run lengths (censored at ``max_len``)."""
    if detector not in DETECTORS:
        raise ValueError(f"detector must be one of {DETECTORS}")
    rng = np.random.default_rng(seed)
    rl = np.full(runs, max_len, dtype=np.int64)
    alive = np.ones(runs, dtype=bool)
    cp = np.zeros(runs)
    cm = np.zeros(runs)
    z = np.zeros(runs)
    for t in range(1, max_len + 1):
        x = rng.standard_normal(runs) + shift
        if detector == "shewhart":
            sig = np.abs(x) > L_shewhart
        elif detector == "cusum":
            cp = np.maximum(0.0, cp + x - k)
            cm = np.maximum(0.0, cm - x - k)
            sig = (cp > h) | (cm > h)
        else:
            z = lam * x + (1 - lam) * z
            w = L_ewma * math.sqrt(lam / (2 - lam) * (1 - (1 - lam) ** (2 * t)))
            sig = np.abs(z) > w
        new = sig & alive
        rl[new] = t
        alive &= ~sig
        if not alive.any():
            break
    return rl


def arl_table(shifts=(0.0, 0.5, 1.0, 1.5, 2.0, 3.0), runs: int = 2000, seed: int = 0) -> list[dict]:
    rows = []
    for s in shifts:
        row = {"shift": s, "shewhart_exact": shewhart_arl(s)}
        for d in DETECTORS:
            row[d] = float(run_lengths(d, s, runs=runs, seed=seed).mean())
        rows.append(row)
    return rows


def format_arl_table(rows: list[dict]) -> str:
    lines = [
        "| Shift (σ of X̄) | Shewhart (exact) | Shewhart (MC) | CUSUM k=0.5 h=4.77 | EWMA λ=0.2 L=2.86 |",
        "|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        best = min(r["shewhart"], r["cusum"], r["ewma"])

        def cell(v):
            return f"**{v:.1f}**" if r["shift"] > 0 and v == best else f"{v:.1f}"

        lines.append(
            f"| {r['shift']:.1f} | {r['shewhart_exact']:.1f} | {cell(r['shewhart'])} | "
            f"{cell(r['cusum'])} | {cell(r['ewma'])} |"
        )
    return "\n".join(lines)
