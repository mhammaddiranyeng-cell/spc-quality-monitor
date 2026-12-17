import numpy as np
import pytest

from spcmon.simulate import SCENARIOS, load_csv, simulate, write_csv


def test_reproducible_and_shaped():
    a, b = simulate("drift", seed=9), simulate("drift", seed=9)
    assert a.samples.shape == (100, 5)
    assert np.array_equal(a.samples, b.samples)
    assert a.fault_start == 40 and simulate("stable").fault_start is None


def test_shift_changes_mean_only_after_start():
    sim = simulate("shift", n_subgroups=400, fault_start=200, seed=1)
    before, after = sim.samples[:200].mean(), sim.samples[200:].mean()
    assert after - before == pytest.approx(sim.spec.sigma, rel=0.15)


def test_variance_fault_inflates_spread():
    sim = simulate("variance", n_subgroups=400, fault_start=200, seed=1)
    assert sim.samples[200:].std() / sim.samples[:200].std() == pytest.approx(1.8, rel=0.1)


def test_unknown_scenario():
    with pytest.raises(ValueError):
        simulate("meteor")


def test_csv_round_trip_wide(tmp_path):
    sim = simulate("cycle", seed=2)
    path = write_csv(sim, tmp_path / "line.csv")
    assert np.allclose(load_csv(path), sim.samples)


def test_csv_long_formats(tmp_path):
    p = tmp_path / "long.csv"
    p.write_text("subgroup,value\n1,1.0\n1,2.0\n2,3.0\n2,4.0\n")
    assert load_csv(p).tolist() == [[1.0, 2.0], [3.0, 4.0]]
    q = tmp_path / "ind.csv"
    q.write_text("value\n1\n2\n3\n4\n5\n")
    assert load_csv(q).shape == (5,)
    assert load_csv(q, subgroup_size=2).shape == (2, 2)


def test_csv_errors(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("temp\n1\n")
    with pytest.raises(ValueError):
        load_csv(p)


def test_all_scenarios_documented():
    assert {"stable", "shift", "drift", "variance", "cycle", "mixture"} == set(SCENARIOS)
