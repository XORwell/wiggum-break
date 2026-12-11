# Draft comment on microsoft/FreeHand#438

Issue: "Hook events before a turn and at the end of a turn that can refuse".
Status: POSTED 2026-12-10. Written against `main` at `ee2e106` (2026-12-09).

---

A concrete use case for this, with numbers, in case it helps the design.

I run a progress supervisor outside the harness. It calls no model and adds
nothing to a request: after each agent action it hashes the git working tree
and runs a check command the operator chose, and it stops the loop when
neither has moved for two turns, or when the same failing check output comes
back three times. The rules have been frozen since 2026-11-28 and are
evaluated by replay over 351 recorded loops from Claude Code, a plain bash
loop, Codex and Antigravity. It is model-free on purpose: the loop that is
stuck is exactly the loop whose self-assessment is wrong, so asking the model
is circular, and the meter cannot answer it either, because tokens, cost and
elapsed time move whether or not the work advances.

Freehand turned out to be the cleanest harness to attach it to. `bash` is the
only tool, so `post_bash` is a precise iteration boundary, and `pre_bash` is
the one hook that can intervene. That combination already works today, with
no change on your side.

What the hooks can and cannot do right now, for a supervisor:

- `post_bash` is the right place to record an iteration. Fine as it is.
- `pre_bash` can refuse, and a refusal reason is a good channel: it is
  evidence the model cannot get from inside the transcript, and it leaves the
  decision to the model, which reads as consistent with the design rule.
- But a supervisor that wants to **end a run** can only refuse commands one
  at a time. In a scripted offline run with eight wasted commands, enforcing
  by refusal brought the commands that actually ran down from 8 to 2. The
  model asked eight times and was refused six of them, so six turns were
  spent on refusals that a single turn-level stop would have avoided.
- A model that cooperates ends its turn after the first refusal, which is the
  good case: three tool calls instead of nine. A model that ignores the
  evidence pays a turn per refusal.

So the ask is small and sits on the operator's side of your line in
`CONTRIBUTING.md`: a turn-boundary event whose non-zero exit ends the run the
way `max_turns` ends it, with the hook's stderr as the reason, rather than
refusing the next command. Nothing about it decides anything for the model;
it is the same authority `max_turns` and `max_cost_usd` already have, moved
to where an operator can compute it from the state of the repository.

Two notes on the current hooks, both already filed by others, which I ran
into while building this and can confirm independently on Linux:

- in headless mode the hook payload's `cwd` was `/app` rather than the
  session's working directory, which is #199, merged today; my shim carries
  a fallback for it that it will not need any more;
- `post_turn` does not fire in headless mode at all (#222, open).

The second one matters for this issue: whatever fires a turn-level event
should fire on the `freehand -p` path too, since unattended runs are where a
supervisor is worth having. #404 asks for an observational `pre_turn` at the
other end of the turn; the event asked for here is the same boundary with
the authority to end the run, so the two may well be one implementation.

Happy to test a branch against the offline rig (a real Freehand against a
scripted stand-in service, no model calls) if that is useful.
