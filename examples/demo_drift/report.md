# SPC report - Bottle filling line - fill volume (drift)

- Chart: **X̄-R**, subgroup size 5, 100 subgroups (25 Phase I, 75 monitored)
- Simulated fault injected at subgroup **40**
- Alarms in monitoring window: **84**

![X̄-R chart](control_chart.svg)

## Control limits

| Chart | LCL | CL | UCL |
|---|---:|---:|---:|
| X̄ | 499.225 | 500.081 | 500.936 |
| R | 0.000 | 1.483 | 3.135 |

Within-subgroup σ̂ = 0.6375 ml

## Capability (Phase I, in-control data)

| LSL | USL | Mean | Cp | Cpk (95% CI) | Pp | Ppk | Expected ppm | Verdict |
|---:|---:|---:|---:|---|---:|---:|---:|---|
| 497.00 | 503.00 | 500.081 | 1.57 | 1.53 (1.33-1.73) | 1.64 | 1.60 | 3 | capable |

## First alarm per detector

| Detector | First alarm (subgroup) | Delay after fault |
|---|---:|---:|
| X̄ chart + run rules | 52 | 13 |
| R chart | 50 | 11 |
| CUSUM | 51 | 12 |
| EWMA | 40 | 1 |

## Alarms

| Subgroup | Detector | Rule | Direction | Value | Message |
|---:|---|---:|---|---:|---|
| 40 | ewma | - | up | 500.643 | EWMA crossed its upper limit |
| 50 | spread | 1 | up | 3.209 | R chart: point above UCL (3.14) |
| 51 | cusum | - | up | 500.752 | CUSUM signal: sustained upward shift |
| 51 | ewma | - | up | 500.752 | EWMA crossed its upper limit |
| 52 | mean | 5 | up | 500.826 | X̄ chart: 2 of 3 points beyond 2σ on the same side |
| 54 | mean | 1 | up | 501.024 | X̄ chart: 1 point beyond 3σ |
| 54 | mean | 2 | up | 501.024 | X̄ chart: 9 points in a row on the same side of the center line |
| 54 | mean | 6 | up | 501.024 | X̄ chart: 4 of 5 points beyond 1σ on the same side |
| 54 | cusum | - | up | 501.024 | CUSUM signal: sustained upward shift |
| 57 | mean | 1 | up | 501.084 | X̄ chart: 1 point beyond 3σ |
| 57 | cusum | - | up | 501.084 | CUSUM signal: sustained upward shift |
| 58 | mean | 1 | up | 501.320 | X̄ chart: 1 point beyond 3σ |
| 59 | mean | 1 | up | 501.029 | X̄ chart: 1 point beyond 3σ |
| 59 | cusum | - | up | 501.029 | CUSUM signal: sustained upward shift |
| 60 | mean | 1 | up | 501.193 | X̄ chart: 1 point beyond 3σ |
| 61 | mean | 1 | up | 501.225 | X̄ chart: 1 point beyond 3σ |
| 61 | cusum | - | up | 501.225 | CUSUM signal: sustained upward shift |
| 62 | mean | 1 | up | 501.161 | X̄ chart: 1 point beyond 3σ |
| 63 | mean | 1 | up | 500.972 | X̄ chart: 1 point beyond 3σ |
| 63 | cusum | - | up | 500.972 | CUSUM signal: sustained upward shift |
| 64 | mean | 1 | up | 501.308 | X̄ chart: 1 point beyond 3σ |
| 65 | mean | 1 | up | 501.526 | X̄ chart: 1 point beyond 3σ |
| 65 | cusum | - | up | 501.526 | CUSUM signal: sustained upward shift |
| 66 | mean | 1 | up | 500.993 | X̄ chart: 1 point beyond 3σ |
| 67 | mean | 1 | up | 501.638 | X̄ chart: 1 point beyond 3σ |
| 67 | cusum | - | up | 501.638 | CUSUM signal: sustained upward shift |
| 68 | mean | 1 | up | 501.695 | X̄ chart: 1 point beyond 3σ |
| 68 | cusum | - | up | 501.695 | CUSUM signal: sustained upward shift |
| 69 | mean | 1 | up | 501.486 | X̄ chart: 1 point beyond 3σ |
| 70 | mean | 1 | up | 501.354 | X̄ chart: 1 point beyond 3σ |

_54 more alarms not shown._

## Supervisor briefing (offline rules)

**Bottle filling line - fill volume (drift)**

**Small sustained shift (caught by memory-based detectors)**, first at subgroup 40 (37 alarms; cusum, ewma, mean)
- Likely causes: slow change in raw-material property; ambient temperature or supply pressure change; minor mis-adjustment after maintenance
- Next actions: look for anything that changed a few subgroups before the alarm; trend the upstream process variables (temperature, pressure) for the same window

**Increased within-subgroup variation**, first at subgroup 50 (1 alarm; spread)
- Likely causes: worn seals, bearings or loose fixtures; inconsistent material; untrained operator; gauge repeatability problem
- Next actions: inspect mechanical wear on the affected station; run a quick gauge R&R; check whether the variation comes from one head/position

**Sudden shift in the process level**, first at subgroup 52 (46 alarms; mean)
- Likely causes: new material lot or supplier; changeover / set-point entered wrongly; partially blocked nozzle or valve; gauge recalibrated or replaced
- Next actions: compare the alarm time with the changeover and lot-change log; verify the gauge against a reference standard; check the set-point on the HMI / PLC

Capability (Phase I): Cpk = 1.53 (capable), expected 3 ppm out of spec.
