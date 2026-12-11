import pytest

from wiggum_baselines.measure import clopper_pearson, judge


@pytest.mark.parametrize("k,n,lo,hi", [
    # reference values of the exact interval (e.g. R: binom.test(k, n)$conf.int)
    (0, 10, 0.0, 0.3084971),
    (10, 10, 0.6915029, 1.0),
    (5, 10, 0.1870860, 0.8129140),
    (1, 20, 0.0012651, 0.2487328),
    (28, 30, 0.7792646, 0.9918219),
])
def test_clopper_pearson(k, n, lo, hi):
    a, b = clopper_pearson(k, n)
    assert a == pytest.approx(lo, abs=1e-6)
    assert b == pytest.approx(hi, abs=1e-6)


def test_clopper_pearson_without_trials():
    assert clopper_pearson(0, 0) == (0.0, 1.0)


def test_judge_as_wiggum_replay_does():
    assert judge(8, None, 3) == ("saved", 5)
    assert judge(8, None, 8) == ("none", 0)      # a stop at the end changes nothing
    assert judge(8, None, None) == ("none", 0)
    assert judge(6, 5, 3) == ("cut_off", 0)
    assert judge(6, 5, 5) == ("none", 0)         # the check had passed
    assert judge(6, 2, 4) == ("none", 0)
