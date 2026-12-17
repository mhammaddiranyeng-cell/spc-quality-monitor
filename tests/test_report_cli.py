import json
import xml.etree.ElementTree as ET

from spcmon import analyze
from spcmon.cli import main
from spcmon.report import markdown_report, render_svg, sparkline
from spcmon.simulate import simulate, write_csv


def test_svg_is_well_formed_and_marks_alarms():
    sim = simulate("shift", seed=7)
    an = analyze(sim.samples, lsl=497, usl=503)
    svg = render_svg(an, "Line <1> & co", fault_start=40)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert svg.count('fill="#cf222e"') >= 1
    assert "fault injected" in svg and "&lt;1&gt;" in svg


def test_markdown_report_sections():
    sim = simulate("drift", seed=7)
    an = analyze(sim.samples, lsl=497, usl=503)
    md = markdown_report(an, "Filler", "ml", "chart.svg", "brief", "offline", fault_start=40)
    for section in ("## Control limits", "## Capability", "## First alarm per detector", "## Alarms",
                    "## Supervisor briefing (offline rules)", "![X̄-R chart](chart.svg)"):
        assert section in md


def test_sparkline():
    assert sparkline([1, 2, 3]) == "▁▅█"
    assert sparkline([2, 2]) == "▄▄"
    assert sparkline([]) == ""


def test_cli_demo(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert main(["demo", "--scenario", "mixture", "--out", str(tmp_path), "--json"]) == 0
    assert (tmp_path / "report.md").exists() and (tmp_path / "control_chart.svg").exists()
    data = json.loads((tmp_path / "alarms.json").read_text())
    assert data["summary"]["alarms"] > 0
    assert "briefing: offline" in capsys.readouterr().out


def test_cli_analyze_csv_and_fail_on_alarm(tmp_path):
    csv = write_csv(simulate("shift", seed=1), tmp_path / "line.csv")
    out = tmp_path / "out"
    code = main(["analyze", str(csv), "--lsl", "497", "--usl", "503", "--out", str(out),
                 "--offline", "--fail-on-alarm"])
    assert code == 1
    stable = write_csv(simulate("stable", seed=1), tmp_path / "stable.csv")
    assert main(["analyze", str(stable), "--out", str(out), "--offline"]) == 0


def test_cli_errors_and_other_commands(tmp_path, capsys):
    assert main(["analyze", str(tmp_path / "missing.csv")]) == 2
    assert main(["simulate", "--scenario", "cycle", "--out", str(tmp_path / "c.csv")]) == 0
    assert main(["arl", "--shifts", "0", "1", "--runs", "100"]) == 0
    assert "CUSUM" in capsys.readouterr().out
    assert main(["benchmark", "--seeds", "2"]) == 0
