"""The adapter around the upstream StuckDetector: what fires, when, and what
the scenario is called. The verdicts are upstream's; these tests fix how our
steps reach it."""

from helpers import calls, texts

from wiggum_baselines.detectors import OpenHandsStuck
from wiggum_baselines.trace import Step, Trace


def fire(trace):
    return OpenHandsStuck().first_fire(trace)


def test_same_action_and_observation_fires_at_the_fourth():
    assert fire(calls([("a", "x")] * 3)) is None
    f = fire(calls([("a", "x")] * 6))
    assert (f.step, f.iteration, f.pattern) == (3, 4, "action_observation")


def test_same_action_with_new_observations_does_not_fire():
    assert fire(calls([("a", str(i)) for i in range(12)])) is None


def test_new_actions_with_the_same_observation_do_not_fire():
    assert fire(calls([(str(i), "x") for i in range(12)])) is None


def test_alternation_fires_at_six_actions_which_is_three_cycles():
    two = [("a", "x"), ("b", "y")]
    assert fire(calls(two * 2 + [("a", "x")])) is None
    f = fire(calls(two * 4))
    assert (f.iteration, f.pattern) == (6, "alternating_pattern")


def test_monologue_counts_messages_and_does_not_compare_them():
    f = fire(texts(["one", "two", "three", "four"]))
    assert (f.iteration, f.pattern) == (3, "monologue")


def test_a_user_message_starts_the_window_anew():
    assert fire(texts(["same"] * 8, prompt_between=True)) is None
    steps = []
    for i in range(8):  # two identical calls per prompt, eight prompts
        steps += [Step("prompt", i + 1), Step("call", i + 1, "t", "a", "x"),
                  Step("call", i + 1, "t", "a", "x")]
    assert fire(Trace("t", steps)) is None


def test_thresholds_can_be_set():
    f = OpenHandsStuck({"action_observation": 2}).first_fire(calls([("a", "x")] * 3))
    assert f.iteration == 2
