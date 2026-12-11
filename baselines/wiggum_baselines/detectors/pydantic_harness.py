"""Pydantic AI Harness `DetectLoops`: the published code, run on our traces.

The capability class is imported from the installed `pydantic-ai-harness`
(pinned, see upstream/PINS.json) and nothing of it is re-implemented. Its
hooks are called in the order the agent graph of pydantic-ai calls them
around a model request:

    before_model_request   reads the results of the previous response's tool
                           calls and checks the run so far for the four
                           patterns across responses
    wrap_model_request     checks the response on its own (a repeating
                           passage, the same call many times in one response)
    after_model_request    records the response (called from inside the
                           wrapped request, as the graph does)

and once more `before_model_request` after the last step, for the request
that would follow it. The messages are pydantic-ai's own classes.
tests/test_pydantic_adapter.py runs the same call sequences through a real
`pydantic_ai.Agent` with a scripted `FunctionModel` (no model is called) and
compares the step of the first detection.

The `action` is a handler that records the loop: `DetectLoops` then neither
nudges nor raises, and the first recorded loop is where it would have acted.
With the default `nudge` the run goes on and the model may ignore the nudge,
so "fires" is the earliest point at which this detector says anything; it is
a stop only with `action='error'`.

How a step becomes messages:

call    a ModelResponse with one ToolCallPart (the tool; arguments
        {"action": ...}), then a ModelRequest with its ToolReturnPart
text    a ModelResponse with one TextPart
prompt  a new run: `for_run()` gives a fresh instance, as upstream does for
        every run ("a run that continues an earlier conversation starts with
        nothing counted"), and the message history starts again
"""

from __future__ import annotations

import asyncio
from dataclasses import fields
from datetime import UTC, datetime, timedelta

from pydantic_ai import RunContext
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import ModelRequestContext, ModelRequestParameters
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage
from pydantic_ai_harness.detect_loops import DetectedLoop, DetectLoops

from ..trace import Trace
from .base import Fire

_T0 = datetime(2026, 1, 1, tzinfo=UTC)


def default_thresholds() -> dict[str, int | None]:
    """The thresholds the pinned upstream source ships with."""
    d = DetectLoops()
    return {f.name: getattr(d, f.name) for f in fields(d)
            if f.name == "window" or f.name.endswith("_threshold")}


class PydanticDetectLoops:
    origin = "upstream"

    def __init__(self, **settings):
        self.settings = settings
        d = DetectLoops(**settings)
        self.id = "pydantic"
        self.label = (f"Pydantic AI Harness DetectLoops ({d.repeated_call_threshold}/"
                      f"{d.repeated_result_threshold}/{d.alternating_calls_threshold}/"
                      f"{d.repeated_text_threshold})")

    def first_fire(self, trace: Trace) -> Fire | None:
        return asyncio.run(self._replay(trace))

    async def _replay(self, trace: Trace) -> Fire | None:
        found: list[DetectedLoop] = []

        def handler(ctx: RunContext[None], loop: DetectedLoop) -> None:
            found.append(loop)

        template = DetectLoops(action=handler, **self.settings)
        model = TestModel()  # never asked; the hooks need a model object
        ctx = RunContext(deps=None, model=model, usage=RunUsage())
        parameters = ModelRequestParameters()

        def request(messages: list[ModelMessage]) -> ModelRequestContext:
            return ModelRequestContext(model=model, messages=messages, model_settings=None,
                                       model_request_parameters=parameters)

        capability = await template.for_run(ctx)
        messages: list[ModelMessage] = [ModelRequest(parts=[UserPromptPart("(the loop's prompt)")])]
        last: tuple[int, int] | None = None  # (step index, iteration) of the last response

        for i, s in enumerate(trace.steps):
            if s.kind == "prompt":
                # the request that would have followed the last response of the old run
                if last is not None:
                    await capability.before_model_request(ctx, request(messages))
                    if found:
                        return Fire(step=last[0], iteration=last[1], pattern=found[0].pattern)
                capability = await template.for_run(ctx)
                messages = [ModelRequest(parts=[UserPromptPart("(the loop's prompt)")])]
                last = None
                continue

            rc = request(messages)
            await capability.before_model_request(ctx, rc)
            if found:  # a loop the earlier responses formed
                assert last is not None
                return Fire(step=last[0], iteration=last[1], pattern=found[0].pattern)

            stamp = _T0 + timedelta(seconds=i)
            call_id = f"call_{i}"
            if s.kind == "call":
                response = ModelResponse(
                    parts=[ToolCallPart(s.tool, {"action": s.action}, tool_call_id=call_id)],
                    timestamp=stamp)
            else:
                response = ModelResponse(parts=[TextPart(s.text)], timestamp=stamp)

            async def run_request(request_context: ModelRequestContext,
                                  response: ModelResponse = response,
                                  capability: DetectLoops = capability) -> ModelResponse:
                return await capability.after_model_request(
                    ctx, request_context=request_context, response=response)

            await capability.wrap_model_request(ctx, request_context=rc, handler=run_request)
            if found:  # a loop inside this response
                return Fire(step=i, iteration=s.iteration, pattern=found[0].pattern)

            messages.append(response)
            if s.kind == "call":
                messages.append(ModelRequest(parts=[
                    ToolReturnPart(s.tool, s.observation, tool_call_id=call_id)]))
            else:
                messages.append(ModelRequest(parts=[UserPromptPart("(continue)")]))
            last = (i, s.iteration)

        if last is not None:
            await capability.before_model_request(ctx, request(messages))
            if found:
                return Fire(step=last[0], iteration=last[1], pattern=found[0].pattern)
        return None
