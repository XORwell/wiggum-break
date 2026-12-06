# Security

## Reporting a problem

Please report a security problem privately through GitHub's "Report a
vulnerability" button on the repository's Security tab, not in a public
issue. You will get an answer within a week.

## What the plugin does on your machine

- The hooks run the check command you configured (`.claude/wiggum.json`,
  `WIGGUM_CHECK`) and, if set, your `on_break` command, with your rights, in
  the project directory. They call no model and make no network request.
- The loop log and the break record are written under `.claude/wiggum/` in
  the project. A break record holds the last check output, the agent's last
  message and a diff of the working tree, so treat it like the code itself.

## Known limits

- `.claude/wiggum.json` is a file the agent can write. The plugin does not
  defend against an agent that edits its own guard; the slash commands can
  only be called by you, but the file is not protected.
- `protect` covers tracked and untracked files of a git work tree, not
  ignored files.
