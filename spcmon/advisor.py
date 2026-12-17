"""Turn alarms into likely causes and next actions for the shift supervisor.

The offline advisor maps each alarm pattern to the classic SPC interpretation (shift,
trend, mixture, stratification, over-adjustment, increased variation). If
ANTHROPIC_API_KEY is set, Claude can write the briefing instead; any failure falls back
to the offline text.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

from .monitor import Alarm, Analysis

MODEL = "claude-opus-5-5"


@dataclass(frozen=True)
class Pattern:
    key: str
    title: str
    causes: tuple[str, ...]
    actions: tuple[str, ...]


PATTERNS: dict[str, Pattern] = {
    "shift": Pattern(
        "shift", "Sudden shift in the process level",
        ("new material lot or supplier", "changeover / set-point entered wrongly",
         "partially blocked nozzle or valve", "gauge recalibrated or replaced"),
        ("compare the alarm time with the changeover and lot-change log",
         "verify the gauge against a reference standard",
         "check the set-point on the HMI / PLC"),
    ),
    "sustained": Pattern(
        "sustained", "Small sustained shift (caught by memory-based detectors)",
        ("slow change in raw-material property", "ambient temperature or supply pressure change",
         "minor mis-adjustment after maintenance"),
        ("look for anything that changed a few subgroups before the alarm",
         "trend the upstream process variables (temperature, pressure) for the same window"),
    ),
    "trend": Pattern(
        "trend", "Trend (steady drift)",
        ("tool or valve wear", "heating or cooling of product/equipment", "filter clogging",
         "sensor drift"),
        ("inspect wear parts and schedule replacement", "check product temperature",
         "plan a gauge check if no physical cause is found"),
    ),
    "oscillation": Pattern(
        "oscillation", "Oscillation (points alternate up and down)",
        ("operator over-adjustment (tampering)", "two alternating machines/heads/operators",
         "control loop hunting (PID too aggressive)"),
        ("stop manual adjustments while investigating", "check which head/machine each sample came from",
         "review the loop tuning"),
    ),
    "mixture": Pattern(
        "mixture", "Mixture (points avoid the center line)",
        ("two populations in one stream (two heads, cavities, shifts or suppliers)",),
        ("stratify the data by head/cavity/shift and chart them separately",),
    ),
    "stratification": Pattern(
        "stratification", "Stratification (points hug the center line)",
        ("each subgroup mixes several streams, inflating the range and widening the limits",
         "control limits out of date after a process improvement", "measurement resolution too coarse"),
        ("re-plan rational subgroups (one stream per subgroup)", "recalculate the control limits",
         "check gauge resolution (at least 10 distinct values across the tolerance)"),
    ),
    "variation_up": Pattern(
        "variation_up", "Increased within-subgroup variation",
        ("worn seals, bearings or loose fixtures", "inconsistent material", "untrained operator",
         "gauge repeatability problem"),
        ("inspect mechanical wear on the affected station", "run a quick gauge R&R",
         "check whether the variation comes from one head/position"),
    ),
    "variation_down": Pattern(
        "variation_down", "Reduced within-subgroup variation",
        ("a real improvement", "stuck or frozen sensor reading"),
        ("confirm the sensor is live", "if real, document the change and recalculate limits"),
    ),
}


def classify(alarm: Alarm) -> str:
    if alarm.detector == "spread":
        return "variation_up" if alarm.direction == "up" else "variation_down"
    if alarm.detector in ("cusum", "ewma"):
        return "sustained"
    return {1: "shift", 2: "sustained", 3: "trend", 4: "oscillation", 5: "shift", 6: "shift",
            7: "stratification", 8: "mixture"}[alarm.rule]


@dataclass
class Finding:
    pattern: Pattern
    first_index: int
    count: int
    detectors: tuple[str, ...]


def diagnose(analysis: Analysis) -> list[Finding]:
    groups: dict[str, list[Alarm]] = {}
    for a in analysis.alarms:
        groups.setdefault(classify(a), []).append(a)
    out = [
        Finding(PATTERNS[k], min(a.index for a in v), len(v), tuple(sorted({a.detector for a in v})))
        for k, v in groups.items()
    ]
    return sorted(out, key=lambda f: f.first_index)


def offline_briefing(analysis: Analysis, process: str = "process") -> str:
    findings = diagnose(analysis)
    lines = [f"**{process}**"]
    if not findings:
        lines.append("No special-cause signals in the monitoring window. Leave the process alone "
                     "(adjusting a stable process only adds variation).")
    for f in findings:
        lines.append(f"\n**{f.pattern.title}**, first at subgroup {f.first_index} "
                     f"({f.count} alarm{'s' if f.count != 1 else ''}; {', '.join(f.detectors)})")
        lines.append("- Likely causes: " + "; ".join(f.pattern.causes))
        lines.append("- Next actions: " + "; ".join(f.pattern.actions))
    cap = analysis.capability
    if cap is not None:
        lines.append(f"\nCapability (Phase I): Cpk = {cap.cpk:.2f} ({cap.verdict}), "
                     f"expected {cap.ppm_expected:.0f} ppm out of spec.")
    return "\n".join(lines)


def _payload(analysis: Analysis, process: str) -> dict:
    lim = analysis.limits
    return {
        "process": process,
        "chart": lim.chart,
        "limits": {"mean": vars(lim.mean), "spread": vars(lim.spread), "sigma_within": lim.sigma_within},
        "phase1_subgroups": analysis.phase1,
        "capability": None if analysis.capability is None else analysis.capability.to_dict(),
        "alarms": [a.to_dict() for a in analysis.alarms[:60]],
        "offline_findings": [
            {"pattern": f.pattern.title, "first_index": f.first_index, "count": f.count}
            for f in diagnose(analysis)
        ],
    }


def llm_briefing(analysis: Analysis, process: str = "process", client=None) -> str:
    """Ask Claude for a shift-supervisor briefing. Raises on any failure."""
    import anthropic

    client = client or anthropic.Anthropic()
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low"},
        system=(
            "You are a quality engineer on a production line. Using only the SPC results "
            "given as JSON, write a short briefing for the shift supervisor in Markdown: what "
            "happened and when (subgroup index), the most likely causes, and the 3 checks to "
            "do first. Do not invent data. Under 200 words."
        ),
        messages=[{"role": "user", "content": json.dumps(_payload(analysis, process), default=float)}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("model declined the request")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise RuntimeError("empty response")
    return text


def briefing(analysis: Analysis, process: str = "process", use_llm: bool | None = None,
             client=None) -> tuple[str, str]:
    """Return (text, source) where source is 'claude' or 'offline'."""
    if use_llm is None:
        use_llm = bool(os.environ.get("ANTHROPIC_API_KEY")) or client is not None
    if use_llm:
        try:
            return llm_briefing(analysis, process, client), "claude"
        except Exception as exc:  # noqa: BLE001 - any failure falls back to offline rules
            text = offline_briefing(analysis, process)
            return f"{text}\n\n_(Claude unavailable: {type(exc).__name__}; offline advisor used.)_", "offline"
    return offline_briefing(analysis, process), "offline"
