# Contributing

Issues and pull requests are welcome.

## Before you open a pull request

```bash
tests/run-tests.sh                         # bash hooks and, if built, the binary; no model calls
cd cli && cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test
```

- The two default rules (`plugin/wiggum-break/scripts/eval.jq`,
  `guards/wiggum.yaml`) are frozen. A new stop rule is an option that is off
  by default.
- The bash hooks and the Rust binary must give the same result; the tests
  compare them. A change to one needs the same change to the other.
- A behaviour change needs a test in `tests/run-tests.sh` that fails without
  it.
- Keep `bash` 3.2 and the BSD tools of macOS working (`WIGGUM_NO_GNU=1`
  forces the replacements on Linux).

## Reporting a loop that was stopped wrongly, or not stopped

The loop log (`.claude/wiggum/<loop id>.jsonl`) is what is needed to look
into it. It contains check output and file names of your project; remove
what you do not want to share.
