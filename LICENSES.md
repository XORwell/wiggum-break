# Licences

This repository holds three kinds of material under different licences. This
file says which file is under which. Where a folder has a licence file or a
notice of its own, that file decides for the folder.

## Code: MIT

Licence text: [`LICENSE`](LICENSE). Copyright (c) 2026 Christian Nennemann.

This covers everything that is not listed in the sections below, in
particular:

- the plugin (`plugin/`, `.claude-plugin/`), the `wiggum` binary (`cli/`),
  the guard files (`guards/`), the integrations (`integrations/`), the
  examples (`examples/`) and the tests (`tests/`);
- the scripts of the study: the runners, the analysis and report scripts at
  the top level, `scripts/`, `baselines/` without `baselines/upstream/`, the
  build scripts of `corpus/` and of the task folders;
- the tasks written for the study, with their checks and remedies: `tasks/`,
  `tasks-confirm/`, `tasks-remedy/`, and in `tasks-outside/` and
  `tasks-confirm2/` the packaging, the prompts, the checks and the injected
  tests;
- the project page (`site/`).

## Report and loop data: CC BY 4.0

Licence text: [`LICENSE-DATA`](LICENSE-DATA), the Creative Commons Attribution
4.0 International Public License. Copyright (c) 2026 Christian Nennemann.

This covers:

- the report: `paper/` (text, figures, tables and the PDF);
- the written results and plans of the study: `RESULTS.md`, `DESIGN-SPACE.md`,
  the `PREREG-*.md` files, `CONFIRM2-DEVIATIONS.md`, `ROUND3.md`,
  `ROUND3-DEVIATIONS.md`, and the documents in `docs/`;
- the loop data: `data/`, that is the recorded loops in `data/runs/*.jsonl`,
  the records and answers of the diagnosis experiment, and the generated
  reports;
- the description of the corpus built from that data: `corpus/README.md`,
  `corpus/FORMAT.md`, `corpus/card.md.tmpl`, and the schema and example files
  in `corpus/`.

To give credit, name the author and the repository,
<https://github.com/XORwell/wiggum-break>, and say whether you changed
anything.

Two limits of what this licence can cover:

- The loop data quote lines of third-party test files, see "Exercism" below.
  Those lines stay under their own licence.
- The agent messages in the loop data are output of the models named in each
  record. Whether and for whom rights exist in model output is unsettled; the
  licence covers the messages as far as the person who ran the loops holds
  rights in them.

## Third-party material, under its own licence

### Exercism exercises: MIT

The task sets `tasks-outside/` and `tasks-confirm2/` are built from exercises
of <https://github.com/exercism/python> (MIT, Copyright (c) 2021 Exercism).
The exercise files copied from there (instructions, stubs, test files, in the
`repo/` folder of each task) stay under Exercism's licence:

- `tasks-outside/LICENSE-exercism.txt`, commit and selection in
  `tasks-outside/manifest.json`;
- `tasks-confirm2/LICENSE-exercism.txt`, also kept in every task folder there,
  commit and per-file source in `tasks-confirm2/manifest.json`.

Lines of these test files appear in the loop data: the check outputs
(`output_tail`) quote them in tracebacks, and agent messages name tests and
exercises. They remain under the same MIT licence. The notice for the data is
[`corpus/THIRD-PARTY-NOTICES.md`](corpus/THIRD-PARTY-NOTICES.md).

### `vendor/`: Anthropic's ralph-loop plugin, Apache License 2.0

`vendor/ralph-loop-strict/` and `vendor/ralph-loop-fixed/` are copies of the
`ralph-loop` plugin from Anthropic's plugin marketplace with one and two
changes to the stop hook. The changed places are marked in the files, and the
two `.patch` files beside the folders are the same changes as diffs. Licence:
the `LICENSE` file in each of the two folders.

### `baselines/upstream/`: reference copies of two detectors, MIT

- `baselines/upstream/openhands-sdk/`: files of the OpenHands software agent
  SDK, Copyright (c) 2026 OpenHands contributors, licence in
  `baselines/upstream/openhands-sdk/LICENSE`;
- `baselines/upstream/pydantic-ai-harness/`: files of Pydantic AI Harness,
  Copyright (c) 2026 Pydantic Services Inc., licence in
  `baselines/upstream/pydantic-ai-harness/LICENSE`, with that project's own
  `THIRD_PARTY_NOTICES.md`.

`baselines/upstream/PINS.json` records repository, tag, commit and checksum of
every copied file. The files are unchanged.

### Other

`upstream/` holds this project's own reports to other projects and the scripts
that reproduce them; it is under the MIT licence of the code. The lock files
(`cli/Cargo.lock`, `uv.lock`) name dependencies that are fetched at build time
and are not part of this repository.

Two tasks ask for the euro foreign exchange reference rates file of the
European Central Bank. The file is not in this repository; only its address
occurs in tasks and in agent messages.
