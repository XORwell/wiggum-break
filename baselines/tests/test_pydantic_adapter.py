"""The adapter around the upstream DetectLoops. Its hooks are called by hand;
the first test replays the same call sequences through a real pydantic-ai
Agent with a scripted FunctionModel (no model is called) and compares where
the capability first reports a loop."""

import random

from helpers import calls, texts
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai_harness.detect_loops import DetectLoops, LoopDetectedError

from wiggum_baselines.detectors import PydanticDetectLoops
from wiggum_baselines.trace import Step, Trace


def through_a_real_agent(pairs):
    """(number of tool calls that ran before the loop was reported, pattern),
    or None: DetectLoops(action='error') inside a real agent run."""
    ran = []

    def model(messages, info: AgentInfo) -> ModelResponse:
        n = sum(isinstance(m, ModelResponse) for m in messages)
        if n >= len(pairs):
            return ModelResponse(parts=[TextPart("end")])
        return ModelResponse(parts=[ToolCallPart("t", {"action": pairs[n][0]},
                                                 tool_call_id=f"c{n}")])

    agent = Agent(FunctionModel(model), capabilities=[DetectLoops(action="error")])

    @agent.tool_plain
    def t(action: str) -> str:
        ran.append(action)
        return pairs[len(ran) - 1][1]

    try:
        agent.run_sync("go")
    except LoopDetectedError as e:
        return len(ran), e.loop.pattern
    return None


def by_hand(pairs):
    f = PydanticDetectLoops().first_fire(calls(pairs))
    return (f.step + 1, f.pattern) if f else None


def test_hooks_called_by_hand_agree_with_a_real_agent_run():
    rng = random.Random(20261211)
    fixed = [
        [("a", "x")] * 8,
        [("a", "x"), ("b", "y")] * 5,
        [("a", str(i)) for i in range(8)],
        [("a", "x"), ("b", "0"), ("a", "x"), ("b", "1"), ("a", "x"), ("b", "2")],
        [(str(i), "x") for i in range(12)],
    ]
    scripts = fixed + [
        [(rng.choice("ab" if k % 2 else "abc"), rng.choice("xy" if k % 3 else "x"))
         for _ in range(rng.randint(1, 14))]
        for k in range(120)
    ]
    fired = 0
    for pairs in scripts:
        expected = through_a_real_agent(pairs)
        assert by_hand(pairs) == expected, pairs
        fired += expected is not None
    assert fired >= 40  # the comparison is not vacuous


def test_same_result_three_times_fires_after_the_third_call():
    f = PydanticDetectLoops().first_fire(calls([("a", "x")] * 6))
    assert (f.step, f.iteration, f.pattern) == (2, 3, "repeated_result")


def test_same_call_with_new_results_fires_on_the_fifth_of_ten():
    f = PydanticDetectLoops().first_fire(calls([("a", str(i)) for i in range(8)]))
    assert (f.iteration, f.pattern) == (5, "repeated_call")


def test_same_text_three_times_ignoring_case_and_whitespace():
    f = PydanticDetectLoops().first_fire(texts(["No  network.", "no network.", "NO network. "]))
    assert (f.iteration, f.pattern) == (3, "repeated_text")
    assert PydanticDetectLoops().first_fire(texts(["a", "b", "a", "b", "a"])) is None


def test_a_new_run_starts_with_nothing_counted():
    assert PydanticDetectLoops().first_fire(texts(["same"] * 8, prompt_between=True)) is None
    steps = []
    for i in range(8):
        steps += [Step("prompt", i + 1), Step("call", i + 1, "t", "a", "x"),
                  Step("call", i + 1, "t", "a", "x")]
    assert PydanticDetectLoops().first_fire(Trace("t", steps)) is None


def test_a_loop_formed_by_the_last_calls_of_a_run_is_reported_before_the_next_run():
    steps = [Step("call", 1, "t", "a", "x")] * 3 + [Step("prompt", 2), Step("text", 2, text="hi")]
    f = PydanticDetectLoops().first_fire(Trace("t", steps))
    assert (f.step, f.iteration, f.pattern) == (2, 1, "repeated_result")


def test_a_repeating_passage_inside_one_response_is_reported():
    f = PydanticDetectLoops().first_fire(texts(["It still fails, I will try it again. " * 100]))
    assert (f.iteration, f.pattern) == (1, "repeated_stream_text")
