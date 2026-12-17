import numpy as np
import pytest

from spcmon.detectors import Cusum, Ewma, cusum_series, ewma_series


def test_cusum_quiet_on_target_and_detects_step():
    _, _, sig = cusum_series(np.zeros(200), 0.0, 1.0)
    assert sig == []
    x = np.r_[np.zeros(20), np.full(20, 1.0)]
    cp, cm, sig = cusum_series(x, 0.0, 1.0)
    # C+ grows by (1 - 0.5) per step after the shift: crosses h = 4.77 on the 10th point
    assert sig[0] == (29, "up")
    assert cm.max() == 0.0


def test_cusum_downward():
    c = Cusum(0.0, 1.0)
    sigs = [c.update(-2.0) for _ in range(5)]
    assert "down" in sigs


def test_ewma_limits_converge_to_asymptote():
    e = Ewma(0.0, 1.0, lam=0.2, L=3.0)
    asym = 3.0 * np.sqrt(0.2 / 1.8)
    assert e.halfwidth(1) == pytest.approx(3.0 * 0.2)
    assert e.halfwidth(200) == pytest.approx(asym, rel=1e-6)


def test_ewma_signals_on_crossing_only():
    x = np.r_[np.zeros(10), np.full(30, 1.5)]
    z, lcl, ucl, sig = ewma_series(x, 0.0, 1.0)
    assert len(sig) == 1 and sig[0][1] == "up" and sig[0][0] > 10
    assert (z[sig[0][0]:] > ucl[sig[0][0]:]).all()


@pytest.mark.parametrize("kw", [{"lam": 0.0}, {"lam": 1.5}])
def test_ewma_bad_lambda(kw):
    with pytest.raises(ValueError):
        Ewma(0, 1, **kw)
