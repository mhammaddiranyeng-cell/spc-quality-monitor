"""Seeded production-line simulator with injectable special-cause faults.

The default process is a bottle-filling line: 5 bottles are sampled every 15 minutes and
their fill volume (ml) is measured. Faults start at a known subgroup so every detector
can be scored on detection delay and false alarms.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class ProcessSpec:
    name: str = "Bottle filling line - fill volume"
    unit: str = "ml"
    mean: float = 500.2
    sigma: float = 0.7
    n: int = 5
    lsl: float | None = 497.0
    usl: float | None = 503.0
    interval_min: int = 15


SCENARIOS: dict[str, str] = {
    "stable": "No special cause: common-cause variation only.",
    "shift": "Step change of +1.0σ in the mean (e.g. new product lot with different viscosity).",
    "drift": "Linear drift of +0.06σ per subgroup (e.g. valve wear or rising product temperature).",
    "variance": "Within-subgroup σ grows ×1.8 (e.g. worn filler-valve seal).",
    "cycle": "Sinusoidal cycle of ±1.2σ, period 8 subgroups (e.g. tank level / shift-change cycle).",
    "mixture": "Subgroups alternate between two filling heads offset by ±1.5σ (mixed streams).",
}


@dataclass
class SimResult:
    samples: np.ndarray
    scenario: str
    description: str
    fault_start: int | None
    spec: ProcessSpec

    def timestamps(self, start: datetime | None = None) -> list[datetime]:
        start = start or datetime(2026, 12, 1, 6, 0)
        return [start + timedelta(minutes=self.spec.interval_min * i) for i in range(len(self.samples))]


def simulate(scenario: str = "stable", spec: ProcessSpec | None = None, n_subgroups: int = 100,
             fault_start: int = 40, seed: int = 0) -> SimResult:
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario {scenario!r}; choose one of {sorted(SCENARIOS)}")
    spec = spec or ProcessSpec()
    if not 0 < fault_start < n_subgroups:
        raise ValueError("fault_start must be inside the run")
    rng = np.random.default_rng(seed)
    k, n, s = n_subgroups, spec.n, spec.sigma
    noise_scale = np.full((k, 1), s)
    offset = np.zeros((k, 1))
    t = np.arange(k) - fault_start
    after = (t >= 0)[:, None]

    if scenario == "shift":
        offset += np.where(after, 1.0 * s, 0.0)
    elif scenario == "drift":
        offset += np.where(after, 0.06 * s * (t[:, None] + 1), 0.0)
    elif scenario == "variance":
        noise_scale = np.where(after, 1.8 * s, s)
    elif scenario == "cycle":
        offset += np.where(after, 1.2 * s * np.sin(2 * np.pi * t[:, None] / 8 + np.pi / 2), 0.0)
    elif scenario == "mixture":
        head = np.where(t % 2 == 0, 1.5, -1.5)[:, None] * s
        offset += np.where(after, head, 0.0)

    samples = spec.mean + offset + rng.standard_normal((k, n)) * noise_scale
    return SimResult(
        samples=np.round(samples, 3),
        scenario=scenario,
        description=SCENARIOS[scenario],
        fault_start=None if scenario == "stable" else fault_start,
        spec=spec,
    )


def write_csv(result: SimResult, path: str | Path) -> Path:
    """Write a wide CSV: subgroup, timestamp, x1..xn."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    n = result.samples.shape[1]
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["subgroup", "timestamp"] + [f"x{j + 1}" for j in range(n)])
        for i, (ts, row) in enumerate(zip(result.timestamps(), result.samples)):
            w.writerow([i, ts.isoformat(timespec="minutes")] + [f"{v:.3f}" for v in row])
    return path


def load_csv(path: str | Path, subgroup_size: int | None = None) -> np.ndarray:
    """Load measurements from CSV.

    * wide format: columns ``x1..xn`` (one subgroup per row)
    * long format: a ``value`` column, grouped by a ``subgroup`` column if present,
      otherwise into consecutive chunks of ``subgroup_size`` (1 = individuals, I-MR).
    """
    with Path(path).open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError("CSV is empty")
    cols = list(rows[0].keys())
    xcols = sorted((c for c in cols if c and c.lower().startswith("x") and c[1:].isdigit()),
                   key=lambda c: int(c[1:]))
    if xcols:
        return np.array([[float(r[c]) for c in xcols] for r in rows])
    if "value" not in cols:
        raise ValueError("CSV needs x1..xn columns or a 'value' column")
    values = [float(r["value"]) for r in rows]
    if "subgroup" in cols and subgroup_size is None:
        groups: dict[str, list[float]] = {}
        for r, v in zip(rows, values):
            groups.setdefault(r["subgroup"], []).append(v)
        sizes = {len(g) for g in groups.values()}
        if len(sizes) != 1:
            raise ValueError("subgroups have unequal sizes")
        return np.array(list(groups.values()))
    size = subgroup_size or 1
    usable = len(values) - len(values) % size
    arr = np.array(values[:usable])
    return arr if size == 1 else arr.reshape(-1, size)
