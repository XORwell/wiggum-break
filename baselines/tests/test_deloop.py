"""The port of DeLoop's definition (arXiv 2610.19376, Section 3.1): step t is a
looping action when its canonical call and its observation appeared earlier."""

from helpers import calls

from wiggum_baselines.detectors import DeLoopRepeat
from wiggum_baselines.trace import Step, Trace


def test_first_repeat_of_call_and_observation():
    f = DeLoopRepeat().first_fire(calls([("a", "x"), ("b", "y"), ("a", "x")]))
    assert (f.step, f.iteration, f.pattern) == (2, 3, "looping_action")


def test_a_repeated_call_with_a_new_observation_is_not_a_looping_action():
    assert DeLoopRepeat().first_fire(calls([("a", "x"), ("a", "y"), ("a", "z")])) is None


def test_the_same_observation_from_another_call_is_not_a_looping_action():
    assert DeLoopRepeat().first_fire(calls([("a", "x"), ("b", "x")])) is None


def test_the_repeat_need_not_be_the_step_before():
    f = DeLoopRepeat().first_fire(calls([("a", "x"), ("b", "y"), ("c", "z"), ("a", "x")]))
    assert f.iteration == 4


def test_whitespace_in_the_call_does_not_count_and_the_observation_is_exact():
    assert DeLoopRepeat().first_fire(calls([("ls  -a", "x"), ("ls -a ", "x")])).iteration == 2
    assert DeLoopRepeat().first_fire(calls([("ls -a", "x"), ("ls -a", "x ")])) is None


def test_the_tool_is_part_of_the_call():
    t = Trace("t", [Step("call", 1, "shell", "a", "x"), Step("call", 2, "search", "a", "x")])
    assert DeLoopRepeat().first_fire(t) is None


def test_a_new_run_is_a_new_episode():
    t = Trace("t", [Step("call", 1, "t", "a", "x"), Step("prompt", 2),
                    Step("call", 2, "t", "a", "x")])
    assert DeLoopRepeat().first_fire(t) is None


def test_more_repeats_can_be_asked_for():
    assert DeLoopRepeat(repeats=2).first_fire(calls([("a", "x")] * 3)).iteration == 3
