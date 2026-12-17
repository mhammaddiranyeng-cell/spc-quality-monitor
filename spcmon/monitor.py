"""Streaming SPC monitor (Phase II) and one-call batch analysis.

``SPCMonitor`` is built for edge use: fit it once on in-control reference data, then
call ``update(subgroup)`` every time a new subgroup arrives (from a PLC, MQTT, a CSV
tail ...). It runs the mean chart with run rules, the spread chart, CUSUM and EWMA
side by side and returns any new alarms.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np

from .capability import Capability, capability
from .charts import ControlLimits, as_subgroups, phase1_limits, subgroup_stats
from .detectors import CUSUM_H, CUSUM_K, EWMA_L, EWMA_LAMBDA, Cusum, Ewma
from .rules import ALL_RULES, RuleTracker

DETECTORS = ("mean", "spread", "cusum", "ewma")


@dataclass(frozen=True)
class Alarm:
    index: int
    detector: str  # mean | spread | cusum | ewma
    rule: int | None
    direction: str
    value: float
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


class SPCMonitor:
    def __init__(self, limits: ControlLimits, rules=ALL_RULES, cusum_k: float = CUSUM_K,
                 cusum_h: float = CUSUM_H, ewma_lambda: float = EWMA_LAMBDA, ewma_L: float = EWMA_L,
                 start_index: int = 0, last_value: float | None = None):
        self.limits = limits
        s = limits.mean.sigma
        self.rules = RuleTracker(rules)
        self.cusum = Cusum(limits.mean.center, s, cusum_k, cusum_h)
        self.ewma = Ewma(limits.mean.center, s, ewma_lambda, ewma_L)
        self.next_index = start_index
        self._last_x = last_value
        self.means: list[float] = []
        self.spreads: list[float] = []

    @classmethod
    def fit(cls, phase1_samples, chart: str = "xbar_r", **kw) -> "SPCMonitor":
        arr = as_subgroups(phase1_samples, chart)
        limits = phase1_limits(arr, chart)
        last = float(arr[-1]) if chart == "imr" else None
        return cls(limits, start_index=len(arr), last_value=last, **kw)

    def _stats(self, subgroup) -> tuple[float, float | None]:
        lim = self.limits
        arr = np.asarray(subgroup, dtype=float).reshape(-1)
        if lim.chart == "imr":
            if arr.size != 1:
                raise ValueError("I-MR monitor expects one value per update")
            x = float(arr[0])
            spread = abs(x - self._last_x) if self._last_x is not None else None
            self._last_x = x
            return x, spread
        if arr.size != lim.n:
            raise ValueError(f"expected subgroup of {lim.n} values, got {arr.size}")
        if np.isnan(arr).any():
            raise ValueError("subgroup contains missing values")
        spread = float(arr.max() - arr.min()) if lim.chart == "xbar_r" else float(arr.std(ddof=1))
        return float(arr.mean()), spread

    def update(self, subgroup) -> list[Alarm]:
        lim = self.limits
        mean, spread = self._stats(subgroup)
        i = self.next_index
        self.next_index += 1
        alarms: list[Alarm] = []

        for v in self.rules.update((mean - lim.mean.center) / lim.mean.sigma):
            alarms.append(Alarm(i, "mean", v.rule, v.direction, mean, f"{lim.mean_name} chart: {v.message}"))

        if spread is not None:
            if spread > lim.spread.ucl:
                alarms.append(Alarm(i, "spread", 1, "up", spread,
                                    f"{lim.spread_name} chart: point above UCL ({lim.spread.ucl:.3g})"))
            elif lim.spread.lcl > 0 and spread < lim.spread.lcl:
                alarms.append(Alarm(i, "spread", 1, "down", spread,
                                    f"{lim.spread_name} chart: point below LCL ({lim.spread.lcl:.3g})"))

        sig = self.cusum.update(mean)
        if sig:
            alarms.append(Alarm(i, "cusum", None, sig, mean,
                                f"CUSUM signal: sustained {'upward' if sig == 'up' else 'downward'} shift"))
        sig = self.ewma.update(mean)
        if sig:
            alarms.append(Alarm(i, "ewma", None, sig, mean,
                                f"EWMA crossed its {'upper' if sig == 'up' else 'lower'} limit"))

        self.means.append(mean)
        self.spreads.append(np.nan if spread is None else spread)
        return alarms


@dataclass
class Analysis:
    limits: ControlLimits
    means: np.ndarray
    spreads: np.ndarray
    phase1: int
    alarms: list[Alarm]
    capability: Capability | None
    cusum: np.ndarray = field(repr=False)  # (phase II, 2): C+, C-
    ewma: np.ndarray = field(repr=False)  # (phase II, 3): z, lcl, ucl

    @property
    def n_subgroups(self) -> int:
        return len(self.means)

    def first_alarm(self, detectors=DETECTORS, after: int = 0) -> Alarm | None:
        hits = [a for a in self.alarms if a.detector in detectors and a.index >= after]
        return min(hits, key=lambda a: a.index) if hits else None

    def summary(self) -> dict:
        firsts = {d: (a.index if (a := self.first_alarm((d,))) else None) for d in DETECTORS}
        return {
            "chart": self.limits.chart,
            "subgroups": self.n_subgroups,
            "phase1": self.phase1,
            "phase1_excluded": list(self.limits.excluded),
            "alarms": len(self.alarms),
            "first_alarm": firsts,
            "cpk": None if self.capability is None else round(self.capability.cpk, 3),
        }


def analyze(samples, *, chart: str = "xbar_r", phase1: int = 25, lsl: float | None = None,
            usl: float | None = None, **monitor_kw) -> Analysis:
    """Fit limits on the first ``phase1`` subgroups, then monitor the rest."""
    arr = as_subgroups(samples, chart)
    if not 3 <= phase1 < len(arr):
        raise ValueError(f"phase1 must be between 3 and {len(arr) - 1}")
    mon = SPCMonitor.fit(arr[:phase1], chart, **monitor_kw)
    alarms: list[Alarm] = []
    for row in arr[phase1:]:
        alarms.extend(mon.update(row))
    means, spreads = subgroup_stats(arr, chart)

    cap = None
    if lsl is not None or usl is not None:
        keep = np.setdiff1d(np.arange(phase1), mon.limits.excluded)
        cap = capability(arr[keep], lsl, usl, sigma_within=mon.limits.sigma_within)

    return Analysis(
        limits=mon.limits, means=means, spreads=spreads, phase1=phase1, alarms=alarms,
        capability=cap,
        cusum=np.asarray(mon.cusum.history).reshape(-1, 2),
        ewma=np.asarray(mon.ewma.history).reshape(-1, 3),
    )
