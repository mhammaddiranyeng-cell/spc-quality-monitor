import numpy as np
import pytest

from spcmon import SPCMonitor, analyze
from spcmon.simulate import simulate


@pytest.mark.parametrize("scenario", ["shift", "drift", "variance", "cycle", "mixture"])
def test_every_fault_is_detected_after_it_starts(scenario):
    sim = simulate(scenario, seed=11)
    an = analyze(sim.samples, phase1=25, lsl=sim.spec.lsl, usl=sim.spec.usl)
    first = an.first_alarm(after=sim.fault_start)
    assert first is not None and first.index - sim.fault_start < 25


def test_variance_fault_is_caught_by_the_range_chart():
    sim = simulate("variance", seed=4)
    an = analyze(sim.samples)
    assert an.first_alarm(("spread",), after=40) is not None


def test_stable_process_has_few_alarms():
    sim = simulate("stable", seed=3)
    an = analyze(sim.samples, rules=[1])
    assert len(an.alarms) <= 3
    assert an.capability is None


def test_streaming_matches_batch():
    sim = simulate("drift", seed=5)
    an = analyze(sim.samples, phase1=25)
    mon = SPCMonitor.fit(sim.samples[:25])
    stream = [a for row in sim.samples[25:] for a in mon.update(row)]
    assert stream == an.alarms
    assert all(a.index >= 25 for a in stream)


def test_imr_monitoring():
    rng = np.random.default_rng(0)
    x = np.r_[20 + rng.standard_normal(60), 23 + rng.standard_normal(20)]
    an = analyze(x, chart="imr", phase1=40, lsl=15, usl=25)
    assert an.limits.chart == "imr"
    assert an.first_alarm(after=60).index < 66
    assert an.capability.cpk > 1.0


def test_subgroup_size_is_checked():
    mon = SPCMonitor.fit(simulate("stable").samples[:25])
    with pytest.raises(ValueError):
        mon.update([1, 2, 3])


def test_phase1_bounds():
    with pytest.raises(ValueError):
        analyze(simulate("stable").samples, phase1=100)


def test_summary_and_traces():
    sim = simulate("shift", seed=2)
    an = analyze(sim.samples, lsl=sim.spec.lsl, usl=sim.spec.usl)
    s = an.summary()
    assert s["subgroups"] == 100 and s["phase1"] == 25 and s["cpk"] > 1
    assert an.cusum.shape == (75, 2) and an.ewma.shape == (75, 3)
