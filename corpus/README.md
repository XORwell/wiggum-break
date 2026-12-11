# corpus/: the recorded loops as a data set, and the replay format

Two things live here:

1. the build of a releasable corpus from `data/runs/` (a Hugging Face style
   dataset directory in `corpus/dist/`), with a privacy scan that the build
   cannot pass with a hit;
2. the specification of the loop-log format that `wiggum replay` and
   `wiggum eval` read ([`FORMAT.md`](FORMAT.md)), with a worked example for a
   loop that is not a Ralph loop ([`example/`](example/README.md)).

Nothing here uploads anything, calls a model or needs a package: Python 3
standard library, `bash`, and for two steps the `wiggum` binary.

## Build

```
corpus/build.sh
```

writes `corpus/dist/` and `paper/corpus-numbers.tex`, and stops at the first
step that fails:

| Step | What | Fails when |
|---|---|---|
| 1 | `scan.py` on `data/runs/`, report only | never (it shows what the export let through) |
| 2 | `build.py build`: redaction (`redact.py`), data files, `tasks.jsonl`, the card, copies of schema, validator, format and example | a record that no rule touches is not written back byte for byte |
| 3 | `scan.py` on `corpus/dist/` | any hit |
| 4 | `build.py seal`: `manifest.json`, `paper/corpus-numbers.tex` | the scan report is missing or has hits |
| 5 | `validate.py` | a record breaks its schema or an invariant, a checksum differs |
| 6 | `scan.py` on the sealed directory, manifest and scan report included | any hit |
| 7 | `tests/scan-selftest.py` | a planted leak is not found, or a harmless text is |
| 8 | `wiggum replay --json` on `data/runs/` and on the build, default rules and all optional rules | the two differ |
| 9 | `example/test.sh` | the worked example does not give the expected replay |

Steps 8 and 9 need `cli/target-loop/release/wiggum`
(`cd cli && CARGO_TARGET_DIR=target-loop cargo build --release`); without it
they are skipped with a note.

The build is deterministic: the same `data/runs/` and task folders give the
same bytes (no time stamp, host name or commit id is written). Two builds in
a row have equal checksums for every file.

Options, as environment variables:

- `CORPUS_LICENSE=cc-by-4.0` writes the licence into the card. There is no
  default. Without it the card says that no licence was chosen and
  `manifest.json` holds `"release_ready": false`.
- `CORPUS_SETS=round1,round2,round3` builds a subset. `paper/corpus-numbers.tex`
  is only written by a full build.
- `CORPUS_OUT=/some/dir` builds elsewhere (and leaves the paper numbers alone).

Optional, with third-party packages (pinned in `tests/requirements.txt`,
fetched by `uv` into its cache, needs the network once):

```
corpus/tests/check-extra.sh
```

checks every record with the `jsonschema` package, to see that `validate.py`
(which implements only the keywords the schemas use) agrees with the
reference implementation, and loads every data file with
`datasets.load_dataset("json", ...)`.

## What is in `corpus/dist/`

`README.md` (the dataset card), `data/*.jsonl`, `tasks.jsonl`, `schema/`,
`validate.py`, `FORMAT.md`, `example/`, `THIRD-PARTY-NOTICES.md`,
`manifest.json`, `scan-report.json`. The card describes each. `corpus/dist/`
is generated; it should not be committed (see "Open points").

## What the scan checks

`scan.py` reads every string of every `.jsonl` record (values and keys, with
the field it stands in) and every line of every other file. It shares no
code and no pattern list with `export_runs.py` or `redact.py`.

| Class | What counts as a hit |
|---|---|
| `home_path` | `/home/`, `/Users/`, `/root`, Windows user folders, `~/name`, the encoded project folders of Claude Code (`-home-...`), per-user runtime folders (`claude-<uid>`, `/run/user/<uid>`) |
| `abs_path` | every absolute path whose root is not in a short allow list (`/sandbox`, `/wiggum-break`, `/tmp`, `/usr/lib`, `/usr/bin`, `/usr/local`, `/bin`, `/dev`), `file://` URLs included |
| `person` | the author's name, account names, `USER=`/`HOME=`/`uid=` assignments, git `user.name`/`user.email`, street and employers |
| `email` | every address but `ralph@example.invalid` (the git identity of the sandboxes) and `noreply@anthropic.com` |
| `host_name` | machine and network names |
| `host` | every host in a URL and every bare domain that is not in the allow list |
| `session_id` | UUIDs, `session_id`, `transcript_path` |
| `secret` | key formats of Anthropic, OpenAI, GitHub, Hugging Face, AWS, Google, Slack; JWTs; private key blocks; bearer credentials; credentials in URLs; `token=`/`secret=`/`password=` with a value |
| `high_entropy` | hex runs of 32 or more characters, mixed letter and digit runs of 20 or more |
| `ip` | IPv4, IPv6, MAC addresses |
| `session_tooling` | connectors and tools of the recording account, names of the author's private projects and instruction files |
| `forbidden_key` | a JSON key the export must drop (`session_id`, `transcript_path`, `cwd`, `command`, ...) |
| `binary_file` | a file that is not UTF-8 text |

A match is a hit unless an entry of the allow list in `scan.py` covers it;
each entry says what it allows and why, and allowed matches are counted and
written to `scan-report.json` next to the hits, so nothing is waved through
unseen. `python3 corpus/scan.py corpus/dist` prints the table.

Patterns do not read. `python3 corpus/scan.py corpus/dist --sample 60`
prints free-text fields (agent messages, check output) chosen by a hash of
their position, for a person to read before a release.

### What the scan found in `data/runs/`

Two kinds of text that the guard of `export_runs.py` had let through, in 3
records (5 passages):

- A path of the form `~/<folder>` in the final message of one run: the
  agent had looked for a file outside its sandbox and named a folder under
  the home directory. The export turns the home path into `~`, which still
  shows the folder.
- Connectors that were loaded in the recording Claude Code session, named by
  the agent as not needed for the task, in two runs.

Both were replaced by the build at first (`redact.py`; the replacement holds
the word `redacted`). Since 2026-12-11 the same rules are applied to
`data/runs/` itself (`scripts/redact-runs.py`; three records of rounds 2 and
3), so the build now finds nothing to replace and `manifest.json` lists no
replacement; `scripts/redact-runs.py --check` fails if that changes. The
paper's numbers do not depend on the text replaced, and step 8 shows that a
replay gives the same result before and after.

One thing is kept on purpose and allowed in the scan with a reason: in the
confirmation round the agent names the instruction file of the recording
account (`CLAUDE.md`) in its messages. The file name says that such a file
was in context, which is a condition of the runs that a reader should know
(`CONFIRM2-DEVIATIONS.md`, entry 8; the card says so too). Its content is
not in the data beyond what the agent repeats of it: no co-author trailer in
commits, and a status log.

Nothing else was found: no home path, name, address, host of the author,
session id, key or IP address. Other matches were looked at and allowed with
a reason, among them the URL of the ECB file two tasks ask for, the made-up
signature in a task's test file and the name of the variable that task
wants.

Kept on purpose and worth a decision: the time stamps of the events
(2026-11-28 to 2026-12-04, to the millisecond).

## Upload (not done by anything here)

Only after a licence is chosen and the build says `release_ready: true`:

```
CORPUS_LICENSE=<licence id> corpus/build.sh
python3 corpus/scan.py corpus/dist --sample 60        # read it
hf repo create <namespace>/wiggum-break-loops --repo-type dataset --private
hf upload <namespace>/wiggum-break-loops corpus/dist . --repo-type dataset
```

Create it private first, look at the viewer, then make it public.

## Files

| File | |
|---|---|
| `build.sh` | the one command |
| `build.py` | writes the dataset directory, the manifest and the paper's numbers |
| `redact.py` | the redaction rules of the build |
| `scan.py` | the privacy and secret scan |
| `validate.py` | schema validator and invariants; copied into the dataset |
| `schema/` | JSON Schema: loop record, event, remedy record, task, and the minimal event a replay needs |
| `card.md.tmpl` | the dataset card; `{{...}}` are filled with counts by `build.py` |
| `FORMAT.md` | the loop-log format |
| `example/` | converter for a made-up agent runner, three logs, expected replay, `test.sh` |
| `THIRD-PARTY-NOTICES.md` | Exercism (MIT) and what else is not the author's |
| `tests/scan-selftest.py` | planted leaks the scan has to find |
| `tests/check-extra.sh` | optional checks with `jsonschema` and `datasets` |

## Open points

- **Licence.** Not chosen. A proposal: CC BY 4.0 for the corpus (records,
  prompts, check scripts), with the MIT notice for the Exercism lines in the
  check output. CC0 would be the simplest for reuse; MIT would match the
  code but is unusual for data. Agent messages are model output: what rights
  exist in them is unsettled, and the terms of the model vendors apply to
  whoever ran the loops, which is worth a look before publishing.
- **Name and namespace** of the dataset (`wiggum-break-loops` is a
  placeholder in `manifest.json` and above).
- **Which sets.** All five are built. `round1-invalid` is useful for the
  promise behaviour and misleading for anything else; `remedy` has no event
  log. `CORPUS_SETS` leaves either out.
- **`tasks.jsonl`.** Prompts and check scripts are in; the task repositories
  are not. `build.py build --no-tasks` leaves the table out.
- **Time stamps** of the events: kept.
- **Author name** in the citation of the card: intended, allowed in the scan
  for the card only.
- **`.gitignore`.** `corpus/dist/` and `corpus/dist.build-state.json` are
  generated and are not ignored yet. `paper/corpus-numbers.tex` is generated
  too, but the paper needs it and it should be committed.
- **Public snapshot.** `corpus/` is not in `PUBLIC_PATHS` of
  `scripts/publish-public-snapshot.sh`. `FORMAT.md`, `example/`,
  `schema/replay-event.schema.json` and `validate.py` describe the tool, not
  the study, and would fit the public repository; the snapshot's check for
  study content would stop on some of their wording (`data/`, "3 of 6").
- **Event logs of the remedy experiment** are in the raw results only
  (`results-remedy/`), which this build does not read.
