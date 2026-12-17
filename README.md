# spc-quality-monitor

[![CI](https://github.com/mhammaddiranyeng-cell/spc-quality-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/mhammaddiranyeng-cell/spc-quality-monitor/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**Statistical Process Control (SPC) for production lines:** Shewhart X̄-R / X̄-S / I-MR charts, all 8 Western Electric / Nelson run rules, CUSUM and EWMA, plus Cp/Cpk capability. It runs as a streaming monitor you can put on an edge device next to the PLC, and it writes a report a shift supervisor can act on: likely causes and first checks, from offline rules or Claude.

Everything runs offline. NumPy is the only hard dependency. A seeded line simulator injects faults with known start times, so every detector is scored on real numbers instead of anecdotes.

![X̄-R chart of a drifting filling line](docs/control_chart_drift.svg)

*Simulated bottle-filling line (5 bottles every 15 min). A slow drift (+0.06σ per subgroup, e.g. valve wear) starts at subgroup 40. EWMA flags it on the first drifted subgroup; the plain 3σ rule needs 15.*

---

## The problem

On most small and mid-size lines, quality data is a spreadsheet someone looks at after a customer complaint. Operators react to single readings: they tweak the set-point after every high bottle, which *adds* variation. Slow problems such as valve wear, temperature drift or a second filling head that is slightly off go unnoticed until parts fail inspection.

SPC is the standard fix, but it is easy to get wrong in practice:

- Control limits computed from data that already contains special causes (no Phase I revision).
- Using only the "point beyond 3σ" rule, which is slow for small sustained shifts.
- Turning on every run rule at once without knowing what that does to the false-alarm rate.
- Alarms with no guidance on what to check first.

## How it works

```
 sensor / PLC / CSV ──► subgroup (n=5) ──► SPCMonitor.update()
                                              │
         Phase I (25 subgroups)               ├─► X̄ chart + Western Electric rules 1-8
         ─ trial limits                       ├─► R / S / MR chart
         ─ drop out-of-control subgroups      ├─► tabular CUSUM  (k=0.5, h=4.77)
         ─ recompute → final limits, Cpk      └─► EWMA           (λ=0.2, L=2.86, exact limits)
                                                         │
                                            alarms ──► advisor (offline rules | Claude)
                                                         │
                                       report.md + control_chart.svg + alarms.json
```

| Module | What it does |
|---|---|
| `constants.py` | d2/d3 tables for n = 2..25. A2, D3, D4, A3, B3, B4 are *derived* from them and c4 has a closed form, so the factors can't disagree (tests check them against published tables). |
| `charts.py` | X̄-R, X̄-S and I-MR limits, limits from a known standard, and **Phase I revision** that iteratively drops out-of-control subgroups. |
| `rules.py` | All 8 Western Electric / Nelson rules, evaluated causally (only past points), with de-duplication so a 20-point run is reported once. |
| `detectors.py` | Two-sided tabular CUSUM and EWMA with exact time-varying limits, **calibrated to the same ARL₀ ≈ 370** as a 3σ chart, so the comparison is fair. |
| `monitor.py` | `SPCMonitor`: fit once, then `update(subgroup)` returns new alarms. Built for streaming. Batch `analyze()` uses the same code path (a test asserts they are identical). |
| `capability.py` | Cp, Cpk, Pp, Ppk, one-sided specs, **Bissell 95% CI for Cpk**, expected and observed ppm. |
| `arl.py` | Exact Shewhart ARL and vectorised Monte Carlo ARL for CUSUM and EWMA. |
| `advisor.py` | Maps alarm patterns (shift, trend, oscillation, mixture, stratification, variation) to likely causes and first checks. Optional Claude briefing. |
| `report.py` | Dependency-free SVG control charts (zones, alarms, Phase I, fault marker), Markdown report and terminal sparklines. |
| `simulate.py` | Seeded line simulator with `shift`, `drift`, `variance`, `cycle`, `mixture` and `stable` scenarios, plus CSV I/O. |

## Results

### Average run length (`python -m spcmon arl`)

Subgroups until a signal, for a mean shift measured in σ of X̄. All three detectors are calibrated to roughly the same false-alarm rate (row 0.0).

| Shift (σ of X̄) | Shewhart (exact) | Shewhart (MC) | CUSUM k=0.5 h=4.77 | EWMA λ=0.2 L=2.86 |
|---:|---:|---:|---:|---:|
| 0.0 | 370.4 | 363.1 | 363.0 | 351.5 |
| 0.5 | 155.2 | 156.3 | 35.5 | **35.3** |
| 1.0 | 43.9 | 42.4 | 9.8 | **8.7** |
| 1.5 | 15.0 | 15.1 | 5.5 | **4.3** |
| 2.0 | 6.3 | 6.2 | 3.8 | **2.7** |
| 3.0 | 2.0 | 2.0 | 2.5 | **1.5** |

At the same false-alarm rate, CUSUM and EWMA catch a 1σ shift **about 4-5× faster** than the 3σ rule. The Monte Carlo Shewhart column matches the closed form, which validates the simulator. EWMA's edge on large shifts comes from its exact (narrower at start-up) limits.

### Detection benchmark (`python -m spcmon benchmark`, 30 seeds per fault)

Median subgroups from fault start to first alarm (detection rate). Limits are *estimated* from 25 Phase I subgroups, as they would be on a real line.

| Fault | Shewhart (rule 1 on X̄ and R) | Western Electric (rules 1-8) | CUSUM | EWMA |
|---|---:|---:|---:|---:|
| shift (+1σ step) | 4 (100%) | **2 (100%)** | 3 (100%) | 3 (100%) |
| drift (+0.06σ/subgroup) | 14 (100%) | **10 (100%)** | 11 (100%) | 11 (100%) |
| variance (σ ×1.8) | **2 (100%)** | **2 (100%)** | 11 (100%) | 13 (93%) |
| cycle (±1.2σ, period 8) | 5 (100%) | **2 (100%)** | 6 (100%) | 6 (100%) |
| mixture (two heads ±1.5σ) | 2 (100%) | **1 (100%)** | 7 (97%) | 11 (83%) |

False alarms per 100 in-control subgroups (stable process):

| Shewhart (rule 1 on X̄ and R) | Western Electric (rules 1-8) | CUSUM | EWMA |
|---:|---:|---:|---:|
| 1.29 | 2.67 | 0.62 | 0.89 |

**Takeaways:**

- No single detector wins. Variance faults are invisible to CUSUM/EWMA on the mean and need the R chart.
- All 8 run rules are fastest, but they double the false alarms of the 3σ rule.
- CUSUM/EWMA give the best speed per false alarm for sustained shifts.
- The monitor runs all of them side by side and the report says which one fired.

## Quick start

```bash
git clone https://github.com/mhammaddiranyeng-cell/spc-quality-monitor
cd spc-quality-monitor
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# simulate a filling line with a fault and analyse it -> reports/demo/
python -m spcmon demo --scenario drift          # shift | drift | variance | cycle | mixture | stable

# analyse your own data (wide CSV x1..xn, or long CSV with a 'value' column)
python -m spcmon analyze examples/filling_line_drift.csv --lsl 497 --usl 503 --unit ml --out reports/filler2

# use as a CI/cron gate: exit code 1 if any alarm
python -m spcmon analyze line.csv --lsl 497 --usl 503 --fail-on-alarm

# individuals data (one reading at a time) -> I-MR chart
python -m spcmon analyze temps.csv --subgroup-size 1

python -m spcmon arl         # ARL comparison table
python -m spcmon benchmark   # detection benchmark
pytest -q                    # 79 tests
```

### Streaming use (edge device / PLC gateway)

```python
from spcmon import SPCMonitor

monitor = SPCMonitor.fit(reference_subgroups)        # Phase I: in-control history, shape (k, n)
for subgroup in read_from_plc():                      # e.g. 5 fill weights every 15 min over Modbus/MQTT
    for alarm in monitor.update(subgroup):
        print(alarm.index, alarm.detector, alarm.rule, alarm.message)
```

### Optional Claude briefing

If `ANTHROPIC_API_KEY` is set, the report's supervisor briefing is written by Claude (`claude-opus-5-5`, official `anthropic` SDK) from the SPC results only. Without a key, or on any error, the offline rule-based advisor is used. Use `--offline` to never call the API, or `--llm` to force it.

Example offline briefing (drift demo):

> **Small sustained shift (caught by memory-based detectors)**, first at subgroup 40 (cusum, ewma, mean)
> - Likely causes: slow change in raw-material property; ambient temperature or supply pressure change; minor mis-adjustment after maintenance
> - Next actions: look for anything that changed a few subgroups before the alarm; trend the upstream process variables for the same window

The full example report is in [`examples/demo_drift/report.md`](examples/demo_drift/report.md).

## Design notes

- **Causal rule evaluation.** Every rule is checked using only points up to the current one, so the streaming monitor and the batch report give exactly the same alarms.
- **De-duplication.** A run that keeps violating rule 2 is reported when it first completes, not on every point. Rule 1 is reported per point.
- **EWMA alarms on crossing.** The EWMA alarms when it crosses a limit, not on every point while it is outside.
- **CUSUM resets after each signal.** Repeated CUSUM signals therefore mean the shift is still there.
- **Fair comparisons.** Detector parameters are matched on ARL₀, and the benchmark uses limits estimated from 25 subgroups rather than the true process parameters, which is why its false-alarm rates are higher than the textbook 0.27%.

## Tech

Python 3.12 · NumPy · pytest · GitHub Actions · optional Anthropic Claude API (`claude-opus-5-5`) · pure-SVG charting (no matplotlib)

**Topics:** statistical process control, Western Electric rules, CUSUM, EWMA, process capability (Cpk), quality engineering, Industry 4.0, edge monitoring.

## License

MIT © Mhammad Ali Dirany
