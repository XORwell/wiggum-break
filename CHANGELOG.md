# Changelog

The plugin and the `wiggum` binary are versioned separately: the plugin in
`plugin/wiggum-break/.claude-plugin/plugin.json`, the binary in
`cli/Cargo.toml`.

## Unreleased

- First public snapshot: plugin 0.1.0, binary 0.5.0.
- Binary 0.6.0: `resources`, limits on the processes and the disk space a
  loop leaves behind (`wiggum:process_growth`, `wiggum:disk_growth`). The
  bash hooks hand over to a binary of 0.6 or later only.
