import numpy as np
import pytest

from spcmon.capability import capability, verdict_for


def test_centered_process_known_sigma():
    rng = np.random.default_rng(0)
    data = 10 + rng.standard_normal((500, 5))
    cap = capability(data, lsl=6.0, usl=14.0)
    assert cap.cp == pytest.approx(4 / 3, rel=0.05)
    assert cap.cpk == pytest.approx(4 / 3, rel=0.06)
    assert cap.cpk_ci[0] < cap.cpk < cap.cpk_ci[1]
    assert cap.verdict in ("capable", "marginal")
    assert cap.ppm_expected == pytest.approx(63, rel=0.6)  # 2 * (1 - Phi(4))


def test_off_center_reduces_cpk_not_cp():
    rng = np.random.default_rng(1)
    base = rng.standard_normal((300, 5))
    a = capability(10 + base, 7, 13)
    b = capability(11 + base, 7, 13)
    assert b.cp == pytest.approx(a.cp)
    assert b.cpk < a.cpk


def test_one_sided_spec():
    cap = capability(np.linspace(0, 1, 50), usl=2.0)
    assert cap.cp is None and cap.lsl is None and cap.cpk > 0


def test_observed_ppm():
    data = np.array([1.0, 2.0, 3.0, 4.0, 10.0])
    cap = capability(data, lsl=0.0, usl=5.0)
    assert cap.ppm_observed == pytest.approx(200000)


def test_verdicts():
    assert [verdict_for(v) for v in (2.0, 1.4, 1.1, 0.5)] == ["excellent", "capable", "marginal", "not capable"]


@pytest.mark.parametrize("kw", [{}, {"lsl": 5, "usl": 4}])
def test_bad_specs(kw):
    with pytest.raises(ValueError):
        capability([[1, 2], [3, 4]], **kw)
