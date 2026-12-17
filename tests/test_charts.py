import numpy as np
import pytest

from spcmon.charts import (estimate_limits, limits_from_standard, phase1_limits, subgroup_stats)
from spcmon.constants import factors


def test_xbar_r_hand_example():
    data = [[1, 2, 3], [2, 3, 4], [3, 4, 5]]
    lim = estimate_limits(data, "xbar_r")
    f = factors(3)
    assert lim.mean.center == pytest.approx(3.0)
    assert lim.spread.center == pytest.approx(2.0)
    assert lim.mean.ucl == pytest.approx(3.0 + f.A2 * 2.0)
    assert lim.spread.ucl == pytest.approx(f.D4 * 2.0)
    assert lim.sigma_within == pytest.approx(2.0 / f.d2)


def test_limits_recover_true_sigma():
    rng = np.random.default_rng(1)
    data = 10 + 2 * rng.standard_normal((400, 5))
    for chart in ("xbar_r", "xbar_s"):
        lim = estimate_limits(data, chart)
        assert lim.sigma_within == pytest.approx(2.0, rel=0.05)
        assert lim.mean.sigma == pytest.approx(2.0 / np.sqrt(5), rel=0.05)


def test_imr_limits():
    rng = np.random.default_rng(2)
    x = 50 + 3 * rng.standard_normal(2000)
    lim = estimate_limits(x, "imr")
    assert lim.n == 1 and lim.spread_name == "MR"
    assert lim.sigma_within == pytest.approx(3.0, rel=0.05)
    means, mr = subgroup_stats(x, "imr")
    assert np.isnan(mr[0]) and mr[1] == pytest.approx(abs(x[1] - x[0]))


def test_phase1_revision_drops_outliers():
    rng = np.random.default_rng(3)
    data = 100 + rng.standard_normal((25, 5))
    data[7] += 6  # gross special cause in the reference data
    data[15, 0] += 12  # one wild reading -> huge range
    lim = phase1_limits(data)
    assert 7 in lim.excluded and 15 in lim.excluded
    assert lim.subgroups_used == 25 - len(lim.excluded)
    raw = estimate_limits(data)
    assert lim.mean.ucl - lim.mean.lcl < raw.mean.ucl - raw.mean.lcl


def test_limits_from_standard():
    lim = limits_from_standard(10.0, 2.0, 4)
    assert lim.mean.ucl == pytest.approx(13.0)
    assert lim.spread.center == pytest.approx(factors(4).d2 * 2.0)


@pytest.mark.parametrize("bad", [[[1.0], [2.0]], [[1, np.nan], [2, 3]]])
def test_bad_input(bad):
    with pytest.raises(ValueError):
        estimate_limits(bad)


def test_unknown_chart():
    with pytest.raises(ValueError):
        estimate_limits([[1, 2], [3, 4]], "p_chart")
