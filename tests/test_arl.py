import pytest

from spcmon.arl import arl_table, format_arl_table, run_lengths, shewhart_arl


def test_shewhart_exact_values():
    assert shewhart_arl(0.0) == pytest.approx(370.4, abs=0.2)
    assert shewhart_arl(1.0) == pytest.approx(43.9, abs=0.1)


def test_monte_carlo_matches_exact_shewhart():
    rl = run_lengths("shewhart", 1.0, runs=3000, seed=1)
    assert rl.mean() == pytest.approx(43.9, rel=0.08)


@pytest.mark.parametrize("det", ["cusum", "ewma"])
def test_calibrated_in_control_arl_near_370(det):
    rl = run_lengths(det, 0.0, runs=1500, seed=2)
    assert rl.mean() == pytest.approx(370, rel=0.15)


@pytest.mark.parametrize("det", ["cusum", "ewma"])
def test_memory_detectors_beat_shewhart_on_small_shifts(det):
    assert run_lengths(det, 1.0, runs=1500, seed=3).mean() < shewhart_arl(1.0) / 3


def test_table_format():
    rows = arl_table((0.0, 1.0), runs=200)
    md = format_arl_table(rows)
    assert md.count("\n") == 3 and "CUSUM" in md


def test_unknown_detector():
    with pytest.raises(ValueError):
        run_lengths("magic", 0.0)
