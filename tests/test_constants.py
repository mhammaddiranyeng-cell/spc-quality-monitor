import math

import pytest

from spcmon.constants import c4, factors


@pytest.mark.parametrize("n,A2,D4,A3,B4", [
    (2, 1.880, 3.267, 2.659, 3.267),
    (5, 0.577, 2.114, 1.427, 2.089),
    (10, 0.308, 1.777, 0.975, 1.716),
])
def test_factors_match_published_tables(n, A2, D4, A3, B4):
    f = factors(n)
    assert f.A2 == pytest.approx(A2, abs=2e-3)
    assert f.D4 == pytest.approx(D4, abs=2e-3)
    assert f.A3 == pytest.approx(A3, abs=2e-3)
    assert f.B4 == pytest.approx(B4, abs=2e-3)


def test_lower_factors_are_zero_for_small_subgroups_and_positive_later():
    assert factors(5).D3 == 0.0 and factors(5).B3 == 0.0
    assert factors(7).D3 == pytest.approx(0.076, abs=2e-3)
    assert factors(10).B3 == pytest.approx(0.284, abs=2e-3)


def test_c4_closed_form():
    assert c4(2) == pytest.approx(math.sqrt(2 / math.pi), rel=1e-9)
    assert c4(25) == pytest.approx(0.9896, abs=1e-4)


@pytest.mark.parametrize("n", [1, 26])
def test_out_of_range_subgroup_size(n):
    with pytest.raises(ValueError):
        factors(n)
