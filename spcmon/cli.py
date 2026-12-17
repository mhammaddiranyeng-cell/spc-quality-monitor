"""Command-line interface: ``python -m spcmon {demo,analyze,simulate,arl,benchmark}``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .advisor import briefing
from .arl import arl_table, format_arl_table
from .benchmark import detection_benchmark, format_benchmark
from .charts import CHARTS
from .monitor import Analysis, analyze
from .report import markdown_report, render_svg, sparkline
from .simulate import SCENARIOS, ProcessSpec, load_csv, simulate, write_csv


def _llm_flag(args) -> bool | None:
    if args.offline:
        return False
    return True if args.llm else None


def _write_outputs(an: Analysis, out: Path, title: str, unit: str, fault_start, use_llm, as_json: bool) -> None:
    out.mkdir(parents=True, exist_ok=True)
    svg_name = "control_chart.svg"
    (out / svg_name).write_text(render_svg(an, title, fault_start), encoding="utf-8")
    text, source = briefing(an, title, use_llm=use_llm)
    md = markdown_report(an, title, unit, svg_name, text, source, fault_start)
    (out / "report.md").write_text(md, encoding="utf-8")
    (out / "alarms.json").write_text(json.dumps({
        "summary": an.summary(),
        "limits": an.limits.to_dict(),
        "capability": None if an.capability is None else an.capability.to_dict(),
        "alarms": [a.to_dict() for a in an.alarms],
    }, indent=2, default=float), encoding="utf-8")

    lim = an.limits
    print(f"{lim.mean_name} {sparkline(an.means)}")
    print(f"{lim.spread_name} {sparkline(an.spreads)}")
    print(f"limits {lim.mean_name}: LCL {lim.mean.lcl:.3f}  CL {lim.mean.center:.3f}  UCL {lim.mean.ucl:.3f}")
    if an.capability is not None:
        c = an.capability
        print(f"capability: Cpk {c.cpk:.2f} ({c.verdict}), expected {c.ppm_expected:.0f} ppm")
    first = an.first_alarm()
    print(f"alarms: {len(an.alarms)}" + (f" (first at subgroup {first.index}: {first.message})" if first else ""))
    print(f"briefing: {source}")
    print(f"wrote {out / 'report.md'}, {out / svg_name}, {out / 'alarms.json'}")
    if as_json:
        print(json.dumps(an.summary(), indent=2))


def cmd_demo(args) -> int:
    sim = simulate(args.scenario, n_subgroups=args.subgroups, fault_start=args.fault_start, seed=args.seed)
    spec = sim.spec
    an = analyze(sim.samples, phase1=args.phase1, lsl=spec.lsl, usl=spec.usl)
    print(f"scenario '{args.scenario}': {sim.description}")
    _write_outputs(an, Path(args.out), f"{spec.name} ({args.scenario})", spec.unit, sim.fault_start,
                   _llm_flag(args), args.json)
    return 0


def cmd_analyze(args) -> int:
    data = load_csv(args.csv, args.subgroup_size)
    chart = args.chart or ("imr" if data.ndim == 1 else "xbar_r")
    an = analyze(data, chart=chart, phase1=args.phase1, lsl=args.lsl, usl=args.usl)
    _write_outputs(an, Path(args.out), args.title or Path(args.csv).stem, args.unit, None,
                   _llm_flag(args), args.json)
    return 1 if (args.fail_on_alarm and an.alarms) else 0


def cmd_simulate(args) -> int:
    sim = simulate(args.scenario, n_subgroups=args.subgroups, fault_start=args.fault_start, seed=args.seed)
    path = write_csv(sim, args.out)
    print(f"wrote {len(sim.samples)} subgroups ({args.scenario}) to {path}")
    return 0


def cmd_arl(args) -> int:
    rows = arl_table(tuple(args.shifts), runs=args.runs, seed=args.seed)
    print(format_arl_table(rows))
    return 0


def cmd_benchmark(args) -> int:
    rows = detection_benchmark(seeds=args.seeds)
    print(format_benchmark(rows))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="spcmon", description="Statistical process control for production lines.")
    p.add_argument("--version", action="version", version=f"spcmon {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def llm_opts(sp):
        g = sp.add_mutually_exclusive_group()
        g.add_argument("--llm", action="store_true", help="force the Claude briefing (needs ANTHROPIC_API_KEY)")
        g.add_argument("--offline", action="store_true", help="never call Claude")
        sp.add_argument("--json", action="store_true", help="also print a JSON summary")

    d = sub.add_parser("demo", help="simulate a filling line with a fault and analyse it")
    d.add_argument("--scenario", choices=sorted(SCENARIOS), default="shift")
    d.add_argument("--subgroups", type=int, default=100)
    d.add_argument("--fault-start", type=int, default=40)
    d.add_argument("--phase1", type=int, default=25)
    d.add_argument("--seed", type=int, default=7)
    d.add_argument("--out", default="reports/demo")
    llm_opts(d)
    d.set_defaults(func=cmd_demo)

    a = sub.add_parser("analyze", help="analyse measurements from a CSV file")
    a.add_argument("csv")
    a.add_argument("--chart", choices=CHARTS)
    a.add_argument("--subgroup-size", type=int)
    a.add_argument("--phase1", type=int, default=25)
    a.add_argument("--lsl", type=float)
    a.add_argument("--usl", type=float)
    a.add_argument("--unit", default="")
    a.add_argument("--title")
    a.add_argument("--out", default="reports/analysis")
    a.add_argument("--fail-on-alarm", action="store_true", help="exit 1 if any alarm (for CI / cron)")
    llm_opts(a)
    a.set_defaults(func=cmd_analyze)

    s = sub.add_parser("simulate", help="write simulated line data to CSV")
    s.add_argument("--scenario", choices=sorted(SCENARIOS), default="drift")
    s.add_argument("--subgroups", type=int, default=100)
    s.add_argument("--fault-start", type=int, default=40)
    s.add_argument("--seed", type=int, default=7)
    s.add_argument("--out", default="examples/filling_line.csv")
    s.set_defaults(func=cmd_simulate)

    r = sub.add_parser("arl", help="average-run-length comparison: Shewhart vs CUSUM vs EWMA")
    r.add_argument("--shifts", type=float, nargs="+", default=[0.0, 0.5, 1.0, 1.5, 2.0, 3.0])
    r.add_argument("--runs", type=int, default=2000)
    r.add_argument("--seed", type=int, default=0)
    r.set_defaults(func=cmd_arl)

    b = sub.add_parser("benchmark", help="detection delay and false alarms on every fault scenario")
    b.add_argument("--seeds", type=int, default=30)
    b.set_defaults(func=cmd_benchmark)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


__all__ = ["main", "build_parser", "ProcessSpec"]
