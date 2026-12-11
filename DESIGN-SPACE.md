# Where Wiggum Break applies, and what it could be

Written 2026-12-10, alongside `FREEHAND.md`. This is the room around the two
frozen rules: what else can be observed, how else a verdict can be reached,
what else can happen at a break, where the evidence can live, where the whole
idea applies and where it does not, and how any of it can be evaluated. It
feeds the paper's contributions and future work.

**On the citations.** Three literature scans were run for this. Their
provenance differs and it matters:

- The *detection and stopping* and *representation and audit* scans searched
  the web and marked per item whether the abstract was opened. Treat those as
  leads with a stated confidence, not as verified citations.
- The *progress signals and stopping theory* scan ran **no searches at all**
  and answered from recall. Every identifier in it is unverified. It is kept
  here because the shape of the argument is useful, but **nothing from it may
  be cited before the id, venue and content are checked**.

Each claim below carries its status. Nothing here has been verified far
enough to cite as it stands.

## 0. A correction to our own novelty claim, first

`ROADMAP.md` says no other Ralph tool stops a loop that makes no progress.
That was true of Ralph wrappers; as a claim about the field it is now wrong,
and the paper must not repeat it.

- **OpenHands SDK has a `StuckDetector` that is on by default**
  (`stuck_detection=True`), with five scenarios: the same action and
  observation four or more times, the same action erroring three or more
  times, a monologue of three or more messages, A-B alternation over six or
  more cycles, and repeated context-window errors. Thresholds are hardcoded.
  *(docs fetched; worth re-reading the source before citing)*
- **Pydantic AI Harness has `DetectLoops`**, documented defaults
  `repeated_call` 5 in a window of 10, `repeated_result` 3,
  `alternating_calls` 3, `repeated_text` 3, with actions `nudge` (default),
  `error` or a handler, and an optional `LoopJudge`. Its documentation says
  to pair it with a usage limit for a hard stop, because a nudge may be
  ignored. *(docs fetched)* Our own Freehand arms reproduced exactly that:
  `warn` against a model that ignores the evidence still ran seven of eight
  wasted commands.
- **IBM, "Unsupervised Cycle Detection in Agentic Applications"**
  (arXiv 2511.10650, abstract checked): structural detection from the call
  stack plus semantic similarity, F1 0.72 on 1,575 trajectories of one
  LangGraph application. The closest published prior art.
- **DeLoop** (arXiv 2610.19376, abstract checked) defines a loop as the same
  tool call returning an identical observation, and reports loops in 57.3% of
  Qwen3-8B tasks on CodeGym under history compression.
- Plain caps are everywhere: CrewAI `max_iter`, OpenAI Agents SDK
  `max_turns`, Freehand's `max_turns` (1000 headless).

What survives, and is worth defending:

1. Every detector found is **in-process**, and judges the model's own actions,
   observations or text. Ours observes **the world outside the transcript**:
   the working tree and the output of a check the operator chose. A model that
   reasons in a circle while the repository never changes is invisible to an
   action-repetition detector and plain to ours, and the reverse holds for a
   poll storm, which we miss today.
2. Every detector found is **inside one harness**. Ours runs beside four
   (Claude Code with `ralph-loop`, a plain bash loop, Codex, Antigravity) and
   now Freehand, with the same rules and the same log.
3. No detector found is **evaluated by replay on recorded loops against a
   two-sided measure**, and none is pre-registered. That is a methods
   contribution independent of the rules (see §7).

So the sentence to defend is: *the signal is external, the supervisor is
outside the harness, and the rule is evaluated by replay*. Not: *nobody else
stops loops*.

## 1. What is observed

Today: a hash of the git working tree, and the pass/fail plus a normalised
hash of the check output, once per iteration. Two scalars.

| channel | what it catches that we miss | cost | status |
| --- | --- | --- | --- |
| the command stream | poll storms, A-B command cycles, the same failing command retried | free: the Freehand shim already records the command as the iteration's message | **data being captured now, no rule yet** |
| tree-hash history as a set | a tree that *returns* to an earlier state; today only "unchanged" counts | free, replay | `output_cycle` does this for the check output; the tree analogue is missing |
| normalised diffs | churn that is not progress: reformatting, comments, edits reverted next turn | cheap: `git diff -w`, comments stripped, then hash; AST-level with GumTree if it pays | needs a replay study on the break diffs we keep |
| failing-test identities | a set that shrinks (progress) against a set that churns at constant size | cheap, parses the check output | `no_count_gain` was tried as a rule and dropped: it cut off 12 of 33 passing outside-task runs. The *set* was never tried, only the count |
| resources | a process or port left behind, a leak | done: `WIGGUM_RESOURCES` | shipped |
| the model's text | "I am stuck", asking the human | optional patterns (`asks_human`) exist, off by default | shipped, unproven |
| transcript self-similarity | the same plan restated in new words | cheap with a local embedding, no API | unexplored; circularity risk, since it judges the model by the model |
| GUI / OS state | everything, where there is no repository | medium | **the real gap**, see §6 |

Two notes. First, the count-versus-set distinction is the kind of cheap
improvement the current direction asks for: the dropped rule used a scalar
count, and a set that shrinks monotonically is a different and better signal.
Second, the command stream is the cheapest new channel we have, it needs no
check at all, and it is the one that makes us comparable to every in-process
detector listed in §0. Capture first, rule later, replay before switching on.

## 2. How evidence becomes a verdict

Today: two hand-written rules with frozen thresholds (2 idle turns, 3 equal
failures), declared in YAML, implemented twice (jq and Rust) and checked
against each other.

The thresholds are the weak point. They were chosen by looking at pilot data,
which the study says plainly, and they are the same two magic numbers for
every project, every check and every cost of being wrong.

**The decision-theoretic framing.** Stopping a loop is sequential decision
making with two costs: continuing wastes tokens, stopping early throws away a
run that would have passed. Our two measures (iterations saved, false
cut-offs) are exactly those two terms, so the threshold should follow from
their ratio rather than be frozen. Classical machinery fits: Wald's SPRT
derives thresholds from target error rates; CUSUM and Page-Hinkley are cheap
online change detectors; Shiryaev's quickest detection trades detection delay
against false alarms. Software testing has the closest precedent in Böhme's
STADS, which estimates the chance the next input finds something new and
turns that into a stopping rule. *(all from the unverified recall scan: check
every one)* The search scan found **no 2025–26 work applying a sequential
test or optimal stopping to agent loops**, which, if it holds up, is a gap
worth claiming.

**Learning the rule instead of freezing it.** With 351 recorded loops a
discrete-time hazard model (one row per loop-iteration, logistic) is the
honest form, with loops that passed or hit the cap treated as censored. The
pitfalls are known and avoidable: group the folds by loop and by task,
because per-iteration rows within one loop are strongly correlated; keep to
roughly five to ten features, since the limiting count is stuck loops and not
loops; report exact binomial intervals on false cut-offs, remembering that
zero false cut-offs in N passing loops only bounds the rate near 3/N. For the
threshold itself, a finite-sample risk guarantee (Learn-then-Test) is
preferable to picking a cutoff on the same folds that tuned it. *(unverified
recall scan)*

**What we should not do.** Ask a model whether it is stuck. It costs tokens,
and it is circular: the stuck loop is the one whose self-assessment is wrong.
The search scan supports the premise without settling it — agents mark
retrieved results useless 97–100% of the time and still rarely stop, and stop
tracking the evidence only when the harness forces an integration step after
five consecutive useless results (arXiv 2610.06191, abstract checked,
pre-registered, 300 questions). That is the single best external support for
this whole design, and its forced-integration rule has the same shape as
`same_failure`. A middle road stays open: a **local** model as a second stage
behind a high-recall rule, which is what CANDID appears to do (arXiv
2611.24977, snippet only). The workspace's own policy already says local
first, so this costs nothing per call.

## 3. What happens at the break

Today: stop, or hand over, or resume once after a remedy; a break record, a
diff, an `on_break` callback, and a diagnosis through ArcheFlow.

Freehand added a rung we did not have, and it clarified the whole dimension.
What varies is **who decides, and on what evidence**:

| rung | mechanism | who decides | cost of being wrong |
| --- | --- | --- | --- |
| inform | evidence in the log only (`shadow`) | nobody | none |
| tell the model | the refusal reason reaches it once (`warn`) | the model | a turn |
| refuse | every further command is refused (`enforce`) | the operator, softly | the model may spend turns on refusals |
| halt | the loop is ended | the operator | a run that would have passed is lost |
| hand over | one more turn, with the evidence | a fresh context | a turn |
| remedy and resume | an operator's recorded fix runs, then once more | the operator, in advance | a wrong remedy wastes a whole loop |
| escalate | a stronger or slower model takes the stuck loop | the operator | money |

The ladder is a contribution in itself, because the rungs need different
evidence to be justified: telling the model needs only a cheap signal, while
halting needs a low false-cut-off rate. Two rungs are unbuilt:

- **Context intervention.** A loop may be stuck because the context has
  rotted, not because the task is impossible. Freehand lets the model edit
  `transcript.json` and keeps compaction off, so "compact, then one more
  turn" is a remedy that fits this harness specifically.
- **Model escalation.** Run cheap until stagnation, then escalate. This is the
  most product-relevant rung and the only one that needs real model spend to
  evaluate. It is also where the cost-discipline rule bites: do not start it
  without agreeing a budget first.

## 4. Where the evidence and the rules live

Today: JSONL per loop, YAML for the rules, jq and Rust as two implementations,
a JSON break record with a diff.

That is the right primary record and should stay. The questions are
portability and audit.

- **OpenTelemetry GenAI semantic conventions** have moved to their own
  repository and are still Development, not Stable. There are spans
  `create_agent`, `invoke_agent`, `plan` and `execute_tool`, with attributes
  such as `gen_ai.operation.name`, `gen_ai.agent.id`, `gen_ai.conversation.id`,
  `gen_ai.usage.input_tokens` and `gen_ai.response.finish_reasons`. **There is
  no concept of an iteration, a loop or a termination reason**; the nearest
  thing, `finish_reasons`, describes a model generation and not a supervisor's
  decision. *(pages fetched)* That gap is the cleanest standards-shaped
  contribution available: map a loop to `invoke_workflow`, an iteration to
  `invoke_agent`, a check to `execute_tool`, and put the decision in
  namespaced attributes of our own rather than overloading `finish_reasons`.
- **Hugging Face renders raw agent sessions** from several harnesses and
  documents a Session Trace Simple Format (header plus JSONL messages) that
  allows extra metadata and has no field for a stop reason. *(docs fetched)*
  Emitting it is cheap and makes our logs shareable.
- **PROV and agent execution.** The nearest prior art is Aryan and Ekaputra,
  "Semantic Provenance and Policy-Aware Explanations for Agentic Coding
  Systems" (ESWC'26 TAAPAAI workshop, CEUR Vol-4210 paper6, CC BY): a coding
  agent's run as PROV-aligned RDF with SPARQL templates for why, why-not and
  impact, with the loop modelled as BPMN with a retry gateway. It needs an
  engine to produce the graph; we take an existing harness's log and decide.
  **HarnessKG** (ISWC 2026 Companion, CEUR Vol-4348 paper46) has Agent,
  Decision, Harness, Environment aligned to PROV, evaluated across five
  frameworks — and no termination or loop class. Also unfound in both: a
  vocabulary for *why an automated process stopped*. `prov:wasEndedBy` with
  the break record as the trigger entity is the natural anchor.
- **Rules as SHACL or SPARQL: recommended against, for the runtime.** Our
  rules run over a window of a few lines; jq and Rust do that in
  microseconds. SHACL validates a snapshot and has no notion of the last N
  events, streaming SPARQL engines are research-grade, and no benchmark for
  SHACL over telemetry was found at all. The honest place for it is offline: a
  SPARQL `ASK` as a *third* independent implementation of the rule semantics,
  which would test the semantics rather than serve production.
- **Audit.** The EU AI Act's Article 12(1) requires high-risk systems to
  "technically allow for the automatic recording of events (logs)", with
  Article 12(2) tying that to traceability and Article 19 setting six months'
  retention; the Act prescribes no schema. Article 14(4)(e) is about a human
  overseer's ability to interrupt, not about automatic termination. A coding
  agent's supervisor is not an Annex III use case on its face, so the link
  must be stated as conditional, not claimed. *(article texts fetched;
  Digital Omnibus dates from secondary sources, and the high-risk application
  date reportedly moved to 2 December 2027 — verify before citing)* Two IETF
  individual drafts are relevant and must be cited as work in progress:
  `draft-sharif-agent-audit-trail` (hash-chained JSON audit records over
  RFC 8785 canonical JSON, citing AI Act logging as its driver) and
  `draft-kuehlewind-audit-architecture-00` (audit context propagation on top
  of WIMSE). **Cheap and worth doing: hash-chain our JSONL** (each line
  carries the previous line's digest over canonical JSON). That makes a break
  record tamper-evident, and it connects to the ECT draft work already noted
  in `ROADMAP.md`.

## 5. The cost and the timing of observing

Barely explored, and it decides whether any of this is usable with a fast
model.

- The check runs after **every** action. With a 3 second turn and a 30 second
  test suite the supervisor dominates the run. `overhead_bench.py` and
  `data/overhead.json` measure the hook; what is missing is the ratio of
  check time to turn time, which is the number that actually matters, and
  Freehand hands us both (`duration_s` per command, `elapsed_s` per turn).
- **Sampling** is built (`WIGGUM_FREEHAND_EVERY`) and unevaluated. Replay can
  answer it exactly: re-evaluate the recorded loops using only every Nth
  iteration and read off how many iterations later the rule fires. Free.
- **Asynchronous observation** is not built, and the Freehand hook timeout of
  120 seconds makes it necessary for real test suites. Its cost is a verdict
  one or two iterations stale, which replay can also price exactly: shift the
  verdict by k and measure what it costs on both measures. Free.
- **Incremental checks** (only the affected tests) would cut the cost and
  change the signal, because a narrowed check changes its own output. Worth a
  warning in `wiggum doctor` rather than support.

## 6. Where the idea applies, and where it does not

- **Code loops with a test oracle**: home turf. Everything above holds.
- **Loops with no oracle** (writing, research, design): the rules degrade to
  tree-only, and `wiggum doctor` already warns that a default rule can never
  fire without check output. Honest position: progress in prose is not
  externally checkable the way a test is, and we should say so rather than
  invent a word-count rule. This is the limit, not a roadmap item.
- **GUI and OS loops**: the gap that matters, because the benchmarks Freehand
  reports on include OSWorld 2.1 and AutomationBench, where **there is no git
  tree at all**. The substrate would be an accessibility-tree hash with
  volatile nodes (clocks, cursors) excluded, a perceptual hash or SSIM over
  screenshots as a fallback, and cycle detection over the set of states seen.
  OSWorld and WebArena both report repeated-action failures in their own
  analyses, and the GUI-testing literature has prior art on deciding when two
  GUI states are "the same". *(unverified recall scan)* This is the one
  extension that would let us speak to Freehand's own benchmark set.
- **Multi-agent and orchestration**: the loop is a graph, not a line, and
  non-progress appears as work handed back and forth. MAST (arXiv 2503.13657,
  NeurIPS 2025 D&B) names step repetition and failure to terminate among its
  modes and ships 1600+ annotated traces, so there is a labelled corpus to
  test against — mostly chat, not repository work.
- **Autonomous pipelines and CI**: a break is a gate event. This is where the
  audit material in §4 pays off.
- **Regulated contexts**: a termination decision with a tamper-evident record
  is a compliance artefact, conditionally (see §4).

## 7. The evaluation method itself

This may be the most defensible contribution, because the surrounding
literature is mostly self-reported.

**What we already do that others do not.**

1. **Shadow mode is what makes offline evaluation sound.** The rule runs and
   records but does not intervene, so the trajectory is unaffected by the
   policy under test and every run continues to its cap. Both measures are
   therefore observable on the same data: iterations that *would* have been
   saved, and whether a loop we *would* have cut off went on to pass. Enforced
   runs cannot support either claim, because the counterfactual is destroyed
   the moment the rule acts. Naming this explicitly, and keeping enforced runs
   out of the estimates, is a methods point with teeth.
2. **A two-sided measure, always.** Iterations saved on stuck loops *and*
   loops cut off before passing. Most reported detectors give recall-shaped
   numbers only.
3. **Pre-registration.** `PREREG-output-cycle.md` was written before the data
   was seen and binds the prose over the code. In a field where harness
   numbers are vendor-reported, this is a differentiator worth a paragraph.
4. **Design data is not evidence**, and the study says so about the pilot.
   Keep saying it.
5. **Two independent implementations** (jq and Rust) agreeing byte-for-byte on
   the recorded loops (351 records with an event log in rounds 1 to 3, 263 of
   them with check events and so usable for replay), plus a Python
   cross-check for the extensions.
6. **Since 2026-12-11: a failed pre-registration, reported as such.** Two
   candidate rules shaped on rounds 1 to 3 were tested on 15 unseen tasks
   with six predictions; three failed (`data/confirm2-report.md`). The rule
   that looked like pure cost on design data, `same_failure`, was the only
   one that stopped the loops in which a file changes every turn. This is
   the strongest illustration of point 4 the study has.

**What is missing, cheapest first.**

- **Re-implement the published baselines on our corpus.** *Done 2026-12-11
  for three of the four* (`baselines/`, `data/baselines-report.md`):
  OpenHands and Pydantic run as published, DeLoop ported from its
  definition, one step per iteration because the export has no command
  stream; IBM's structural cycle test was not replayed. Result: on the
  working tree and the check as evidence the published detectors stop the
  same stuck loops, so the rules are not the contribution. Still open: the
  detectors on the command stream from §1, which is their own use.
- **Grouped cross-validation and exact intervals** on any learned threshold,
  with folds by loop and task, and a finite-sample risk guarantee for the
  cutoff.
- **Define the waste metric ourselves.** No standard was found for "tokens
  spent after the first turn a rule would have fired", and that is precisely
  what replay computes. Nearby work exists and measures different things —
  waste as judge-marked removable spans (arXiv 2611.07238), budget-awareness
  with 28–64% token savings claimed from early stopping on failed
  trajectories (BAGEN, arXiv 2606.00198), a learned stopper using logprobs
  (AgentStop, arXiv 2605.15206) — so define ours precisely and do not compare
  numbers across definitions.
- **External validity at zero model cost.** Public trajectory corpora exist
  under CC BY 4.0: NVIDIA Open-SWE-Traces (~207k) and Nebius SWE-rebench
  trajectories (~67k, plus ~80k SWE-agent). None carries workspace state, so
  only the observation-stream rules of §1 can be tested there — but that is
  exactly the family we are missing, and it is a far larger sample than ours
  at no cost. *(dataset cards fetched; check licences and schemas before
  relying on them)*
- **Release our corpus.** *Built 2026-12-11, not uploaded* (`corpus/`,
  `corpus/dist/`). No public corpus found carries per-iteration
  workspace state and check outcome. The build holds 381 loop records (351
  of rounds 1 to 3 and 30 of the confirmation round; 291 with check events,
  263 of them in rounds 1 to 3) and 210 runs of the remedy experiment. Loops
  with a tree hash, a check
  result and a verdict per iteration would be a genuinely new artefact, it
  costs nothing to release beyond redaction, and it makes every claim above
  checkable by someone else. This is probably the highest-value single item on
  this page.

## 8. What goes in the paper

Contributions, in the order the evidence supports them:

1. **The termination gap.** A harness can be minimal for the model and still
   owe the operator a stop signal, because progress is not in the transcript
   and the meter cannot carry it: tokens, cost and time are consequences of
   the model's own actions. External evidence (working tree, operator's check)
   is the missing channel. Freehand is the sharpest case, since it removes the
   caps the others lean on.
2. **An external, model-free supervisor that works across harnesses**, with
   five of them and the frozen rules unchanged, and the authority ladder of §3
   as the design space for what to do at a break.
3. **A replay-and-shadow evaluation method** with a two-sided measure and
   pre-registration, plus the corpus (§7).
4. **Measured, model-free results in a real harness**: `data/freehand-l1.md`
   — two wasted commands instead of eight, cooperating model or not, and the
   nudge-versus-halt difference quantified.
5. **Two upstream findings** in Freehand, with repros (`upstream/`).

Future work, in the order of value per unit of cost:

- free: command-stream rules plus the published baselines re-implemented on
  our corpus; tree-hash cycles; sampling and verdict-staleness priced by
  replay; the waste metric defined.
- free to cheap: corpus release; a learned threshold with a risk guarantee;
  a sequential-test baseline (SPRT or CUSUM); hash-chained records; an OTel
  and PROV projection with the termination attributes that neither has.
- medium: GUI and OS observers, which is what would let us speak to
  OSWorld-style benchmarks at all; a local-model second stage behind a
  high-recall rule.
- expensive, and only after a budget is agreed: model escalation as a remedy,
  and any frontier-model arm.

The thing to resist is the frontier-model arm. The claim is about
termination, not about capability, and §0.1 to §0.3 is what carries it.
