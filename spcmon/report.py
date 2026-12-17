"""Reports: dependency-free SVG control charts, Markdown report and terminal sparklines."""

from __future__ import annotations

from html import escape

import numpy as np

from .monitor import Analysis

_BLOCKS = "▁▂▃▄▅▆▇█"


def sparkline(values) -> str:
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    if v.size == 0:
        return ""
    lo, hi = v.min(), v.max()
    if hi == lo:
        return _BLOCKS[3] * v.size
    idx = ((v - lo) / (hi - lo) * (len(_BLOCKS) - 1)).round().astype(int)
    return "".join(_BLOCKS[i] for i in idx)


def _panel(values, limits, name, alarm_idx, zones, k, x0, y0, w, h, phase1, fault_start) -> list[str]:
    vals = np.asarray(values, dtype=float)
    finite = vals[~np.isnan(vals)]
    lo = min(finite.min(), limits.lcl)
    hi = max(finite.max(), limits.ucl)
    pad = (hi - lo) * 0.08 or 1.0
    lo, hi = lo - pad, hi + pad

    def X(i):
        return x0 + w * i / max(k - 1, 1)

    def Y(v):
        return y0 + h * (hi - v) / (hi - lo)

    out = [f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="#ffffff" stroke="#d0d7de"/>']
    out.append(f'<rect x="{x0}" y="{y0}" width="{X(phase1 - 0.5) - x0:.1f}" height="{h}" fill="#f2f4f7"/>')
    out.append(f'<text x="{x0 + 6}" y="{y0 + 14}" font-size="11" fill="#57606a">Phase I (limits)</text>')
    if zones:
        s = limits.sigma
        for m, op in ((2, 0.10), (1, 0.12)):
            top, bot = Y(limits.center + m * s), Y(limits.center - m * s)
            out.append(f'<rect x="{x0}" y="{top:.1f}" width="{w}" height="{bot - top:.1f}" '
                       f'fill="#2da44e" fill-opacity="{op}"/>')
    for val, label, style in ((limits.ucl, "UCL", 'stroke="#cf222e" stroke-dasharray="6 4"'),
                              (limits.center, "CL", 'stroke="#24292f"'),
                              (limits.lcl, "LCL", 'stroke="#cf222e" stroke-dasharray="6 4"')):
        y = Y(val)
        out.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x0 + w}" y2="{y:.1f}" {style} stroke-width="1"/>')
        out.append(f'<text x="{x0 + w + 4}" y="{y + 4:.1f}" font-size="11" fill="#57606a">{label} {val:.3g}</text>')
    if fault_start is not None:
        xf = X(fault_start)
        out.append(f'<line x1="{xf:.1f}" y1="{y0}" x2="{xf:.1f}" y2="{y0 + h}" stroke="#bf8700" '
                   f'stroke-dasharray="3 3" stroke-width="1.5"/>')
        out.append(f'<text x="{xf + 4:.1f}" y="{y0 + h - 6}" font-size="11" fill="#9a6700">fault injected</text>')

    seg: list[str] = []
    for i, v in enumerate(vals):
        if np.isnan(v):
            if len(seg) > 1:
                out.append(f'<polyline fill="none" stroke="#0969da" stroke-width="1.4" points="{" ".join(seg)}"/>')
            seg = []
            continue
        seg.append(f"{X(i):.1f},{Y(v):.1f}")
    if len(seg) > 1:
        out.append(f'<polyline fill="none" stroke="#0969da" stroke-width="1.4" points="{" ".join(seg)}"/>')
    for i, v in enumerate(vals):
        if np.isnan(v):
            continue
        if i in alarm_idx:
            out.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="4.2" fill="#cf222e"/>')
        else:
            out.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="2.4" fill="#0969da"/>')
    out.append(f'<text x="{x0 - 8}" y="{y0 + h / 2:.1f}" font-size="13" text-anchor="end" '
               f'fill="#24292f" font-weight="600">{escape(name)}</text>')
    step = 10 if k > 30 else 5
    for i in range(0, k, step):
        out.append(f'<text x="{X(i):.1f}" y="{y0 + h + 14}" font-size="10" text-anchor="middle" '
                   f'fill="#57606a">{i}</text>')
    return out


def render_svg(analysis: Analysis, title: str = "Control chart", fault_start: int | None = None,
               width: int = 960) -> str:
    lim = analysis.limits
    k = analysis.n_subgroups
    x0, w, ph = 70, width - 70 - 110, 230
    mean_alarms = {a.index for a in analysis.alarms if a.detector in ("mean", "cusum", "ewma")}
    spread_alarms = {a.index for a in analysis.alarms if a.detector == "spread"}
    height = 40 + ph + 40 + ph + 40
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="Helvetica, Arial, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="{x0}" y="24" font-size="15" font-weight="700" fill="#24292f">{escape(title)}</text>',
        f'<text x="{x0 + w}" y="24" font-size="11" text-anchor="end" fill="#57606a">'
        f'red = alarm (run rules, CUSUM, EWMA) · green bands = ±1σ/±2σ zones</text>',
    ]
    parts += _panel(analysis.means, lim.mean, lim.mean_name, mean_alarms, True, k, x0, 40, w, ph,
                    analysis.phase1, fault_start)
    parts += _panel(analysis.spreads, lim.spread, lim.spread_name, spread_alarms, False, k, x0,
                    40 + ph + 40, w, ph, analysis.phase1, fault_start)
    parts.append(f'<text x="{x0 + w / 2}" y="{height - 6}" font-size="11" text-anchor="middle" '
                 f'fill="#57606a">subgroup</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def _fmt(v, digits=3):
    return "-" if v is None else f"{v:.{digits}f}"


def markdown_report(analysis: Analysis, title: str, unit: str = "", svg_name: str | None = None,
                    briefing: str | None = None, briefing_source: str = "offline",
                    fault_start: int | None = None, max_alarms: int = 30) -> str:
    lim = analysis.limits
    u = f" {unit}" if unit else ""
    s = analysis.summary()
    lines = [f"# SPC report - {title}", ""]
    lines.append(f"- Chart: **{lim.mean_name}-{lim.spread_name}**, subgroup size {lim.n}, "
                 f"{analysis.n_subgroups} subgroups ({analysis.phase1} Phase I, "
                 f"{analysis.n_subgroups - analysis.phase1} monitored)")
    if lim.excluded:
        lines.append(f"- Phase I subgroups excluded while revising limits: {', '.join(map(str, lim.excluded))}")
    if fault_start is not None:
        lines.append(f"- Simulated fault injected at subgroup **{fault_start}**")
    lines.append(f"- Alarms in monitoring window: **{len(analysis.alarms)}**")
    lines.append("")
    if svg_name:
        lines += [f"![{lim.mean_name}-{lim.spread_name} chart]({svg_name})", ""]

    lines += ["## Control limits", "", "| Chart | LCL | CL | UCL |", "|---|---:|---:|---:|"]
    lines.append(f"| {lim.mean_name} | {lim.mean.lcl:.3f} | {lim.mean.center:.3f} | {lim.mean.ucl:.3f} |")
    lines.append(f"| {lim.spread_name} | {lim.spread.lcl:.3f} | {lim.spread.center:.3f} | {lim.spread.ucl:.3f} |")
    lines += ["", f"Within-subgroup σ̂ = {lim.sigma_within:.4f}{u}", ""]

    cap = analysis.capability
    if cap is not None:
        lines += ["## Capability (Phase I, in-control data)", "",
                  "| LSL | USL | Mean | Cp | Cpk (95% CI) | Pp | Ppk | Expected ppm | Verdict |",
                  "|---:|---:|---:|---:|---|---:|---:|---:|---|"]
        lines.append(f"| {_fmt(cap.lsl, 2)} | {_fmt(cap.usl, 2)} | {cap.mean:.3f} | {_fmt(cap.cp, 2)} | "
                     f"{cap.cpk:.2f} ({cap.cpk_ci[0]:.2f}-{cap.cpk_ci[1]:.2f}) | {_fmt(cap.pp, 2)} | "
                     f"{cap.ppk:.2f} | {cap.ppm_expected:.0f} | {cap.verdict} |")
        lines.append("")

    lines += ["## First alarm per detector", "", "| Detector | First alarm (subgroup) | Delay after fault |",
              "|---|---:|---:|"]
    names = {"mean": f"{lim.mean_name} chart + run rules", "spread": f"{lim.spread_name} chart",
             "cusum": "CUSUM", "ewma": "EWMA"}
    for d, idx in s["first_alarm"].items():
        delay = "-" if idx is None or fault_start is None or idx < fault_start else str(idx - fault_start + 1)
        lines.append(f"| {names[d]} | {'-' if idx is None else idx} | {delay} |")
    lines.append("")

    if analysis.alarms:
        lines += ["## Alarms", "", "| Subgroup | Detector | Rule | Direction | Value | Message |",
                  "|---:|---|---:|---|---:|---|"]
        for a in analysis.alarms[:max_alarms]:
            lines.append(f"| {a.index} | {a.detector} | {a.rule or '-'} | {a.direction} | {a.value:.3f} | {a.message} |")
        if len(analysis.alarms) > max_alarms:
            lines.append(f"\n_{len(analysis.alarms) - max_alarms} more alarms not shown._")
        lines.append("")

    if briefing:
        src = "Claude (claude-opus-5-5)" if briefing_source == "claude" else "offline rules"
        lines += [f"## Supervisor briefing ({src})", "", briefing, ""]
    return "\n".join(lines)
