"""Detection benchmark: which detector finds which fault, how fast, at what false-alarm cost."""

from __future__ import annotations

import numpy as np

from .monitor import Alarm, analyze
from .simulate import SCENARIOS, simulate

GROUPS = {
    "Shewhart (rule 1 on X̄ and R)": lambda a: a.detector in ("mean", "spread") and a.rule == 1,
    "Western Electric (rules 1-8)": lambda a: a.detector in ("mean", "spread"),
    "CUSUM": lambda a: a.detector == "cusum",
    "EWMA": lambda a: a.detector == "ewma",
}


def detection_benchmark(scenarios=None, seeds: int = 30, n_subgroups: int = 100, phase1: int = 25,
                        fault_start: int = 40) -> list[dict]:
    scenarios = scenarios or [s for s in SCENARIOS if s != "stable"] + ["stable"]
    rows = []
    for sc in scenarios:
        per: dict[str, dict[str, list]] = {g: {"delay": [], "false": [], "rate": []} for g in GROUPS}
        for seed in range(seeds):
            sim = simulate(sc, n_subgroups=n_subgroups, fault_start=fault_start, seed=seed)
            an = analyze(sim.samples, phase1=phase1)
            for g, pred in GROUPS.items():
                hits: list[Alarm] = [a for a in an.alarms if pred(a)]
                if sc == "stable":
                    per[g]["rate"].append(len(hits) / (n_subgroups - phase1) * 100)
                    continue
                per[g]["false"].append(any(a.index < fault_start for a in hits))
                after = [a.index for a in hits if a.index >= fault_start]
                per[g]["delay"].append(min(after) - fault_start + 1 if after else None)
        for g, d in per.items():
            if sc == "stable":
                rows.append({"scenario": sc, "detector": g, "false_alarms_per_100": float(np.mean(d["rate"]))})
                continue
            found = [x for x in d["delay"] if x is not None]
            rows.append({
                "scenario": sc,
                "detector": g,
                "detection_rate": len(found) / seeds,
                "median_delay": float(np.median(found)) if found else None,
                "prefault_false_alarm_rate": float(np.mean(d["false"])),
            })
    return rows


def format_benchmark(rows: list[dict]) -> str:
    dets = list(GROUPS)
    faults = [r for r in rows if r["scenario"] != "stable"]
    stable = [r for r in rows if r["scenario"] == "stable"]
    head = "| Fault | " + " | ".join(dets) + " |"
    lines = ["Median subgroups to detect (detection rate):", "", head,
             "|---|" + "---:|" * len(dets)]
    for sc in dict.fromkeys(r["scenario"] for r in faults):
        cells = []
        sub = {r["detector"]: r for r in faults if r["scenario"] == sc}
        best = min((sub[d]["median_delay"] for d in dets if sub[d]["median_delay"] is not None
                    and sub[d]["detection_rate"] >= 0.9), default=None)
        for d in dets:
            r = sub[d]
            if r["median_delay"] is None:
                cells.append("missed")
                continue
            txt = f"{r['median_delay']:.0f} ({r['detection_rate']:.0%})"
            cells.append(f"**{txt}**" if r["median_delay"] == best and r["detection_rate"] >= 0.9 else txt)
        lines.append(f"| {sc} | " + " | ".join(cells) + " |")
    if stable:
        lines += ["", "False alarms per 100 in-control subgroups (stable process, estimated limits):", "",
                  "| " + " | ".join(dets) + " |", "|" + "---:|" * len(dets)]
        s = {r["detector"]: r for r in stable}
        lines.append("| " + " | ".join(f"{s[d]['false_alarms_per_100']:.2f}" for d in dets) + " |")
    return "\n".join(lines)
