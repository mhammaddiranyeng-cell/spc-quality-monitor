import numpy as np
import pytest

from spcmon.rules import RuleTracker, evaluate


def rules_hit(z, rules=range(1, 9)):
    return {v.rule for v in evaluate(z, 0.0, 1.0, rules)}


def test_rule1_beyond_3_sigma():
    hits = evaluate([0, 0.5, 3.4, -3.2, 0], 0.0, 1.0, rules=[1])
    assert [(v.index, v.direction) for v in hits] == [(2, "up"), (3, "down")]


def test_rule2_nine_same_side_reported_once():
    z = [0.3] * 15
    hits = evaluate(z, 0.0, 1.0, rules=[2])
    assert [v.index for v in hits] == [8]


def test_rule3_trend():
    z = [-1.0, -0.6, -0.2, 0.2, 0.6, 1.0]
    assert 3 in rules_hit(z, [3])
    assert 3 not in rules_hit(z[:5], [3])


def test_rule4_alternating():
    z = [0.5 if i % 2 else -0.5 for i in range(14)]
    assert rules_hit(z, [4]) == {4}
    assert rules_hit(z[:13], [4]) == set()


def test_rule5_two_of_three_beyond_2_sigma():
    assert rules_hit([0, 2.4, 0.1, 2.5], [5]) == {5}
    assert rules_hit([0, 2.4, -2.5, 0], [5]) == set()  # opposite sides


def test_rule6_four_of_five_beyond_1_sigma():
    assert rules_hit([1.2, 1.3, 0.2, 1.5, 1.1], [6]) == {6}
    assert rules_hit([1.2, 0.3, 0.2, 1.5, 1.1], [6]) == set()


def test_rule7_stratification():
    z = [0.2, -0.3] * 8
    assert 7 in rules_hit(z, [7])


def test_rule8_mixture():
    z = [1.5, -1.6] * 4
    assert rules_hit(z, [8]) == {8}
    assert rules_hit([1.5] * 8, [8]) == set()  # one side only is not a mixture


def test_in_control_noise_is_mostly_quiet():
    rng = np.random.default_rng(0)
    z = rng.standard_normal(1000)
    hits = evaluate(z, 0.0, 1.0, rules=[1])
    assert len(hits) < 10  # expected ~2.7


def test_streaming_equals_batch():
    rng = np.random.default_rng(5)
    z = rng.standard_normal(300) + np.r_[np.zeros(150), np.full(150, 1.0)]
    batch = evaluate(z, 0.0, 1.0)
    tr = RuleTracker()
    stream = [v for x in z for v in tr.update(x)]
    assert batch == stream


def test_unknown_rule():
    with pytest.raises(ValueError):
        RuleTracker([9])
