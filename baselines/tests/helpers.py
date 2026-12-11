from wiggum_baselines.trace import Step, Trace


def calls(pairs, tool="t"):
    """A trace of tool calls, one per iteration."""
    return Trace("test", [Step("call", i + 1, tool, a, o) for i, (a, o) in enumerate(pairs)])


def texts(items, prompt_between=False):
    steps = []
    for i, t in enumerate(items):
        if prompt_between:
            steps.append(Step("prompt", i + 1))
        steps.append(Step("text", i + 1, text=t))
    return Trace("test", steps)
