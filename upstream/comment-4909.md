<!-- Draft for anthropics/claude-plugins-official#4909. Not posted. -->

Defect 1 (state path relative to the current directory) also happens without worktrees, in ordinary sessions: it is enough that the agent's last shell command left the session in a subfolder. The Stop hook then finds no `.claude/ralph-loop.local.md`, exits 0, and the loop ends after that iteration with no message. The state file stays behind.

**Seen live.** Headless Ralph loops (Claude Code 2.1.335, `ralph-loop` 1.0.1, Claude Haiku 5.5) on five small repositories that hold several exercises, one per folder, each with a test command as ground truth:

| state path | loops | ended after one iteration with no promise and the tests failing |
|---|---|---|
| as on main (`.claude/ralph-loop.local.md`) | 25 | 17 |
| anchored at the project directory | 25 | 0 |

In all 17 the session's working directory at the end of the turn was an exercise folder (`cd clock && python3 -m unittest ...`). The 8 loops that survived were on tasks where the agent stayed in the root or finished in one iteration. The tasks tell the agent to work on one folder per turn, so this is close to a worst case; the same tasks with Sonnet 5.5 and Opus 5.5 were only run with the anchored path.

**Reproduction without a model** (still the case on main `e599fbc`):

```bash
#!/usr/bin/env bash
# usage: repro.sh path/to/stop-hook.sh
set -u; HOOK=$(realpath "$1"); WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
run() { # label, directory the hook runs in
  local d; d=$(mktemp -d -p "$WORK"); mkdir -p "$d/.claude" "$d/src"
  printf -- '---\nactive: true\niteration: 1\nsession_id: s1\nmax_iterations: 8\ncompletion_promise: "DONE"\nstarted_at: "x"\n---\n\nFix the tests.\n' > "$d/.claude/ralph-loop.local.md"
  jq -cn '{type:"assistant",message:{role:"assistant",content:[{type:"text",text:"Two tests still fail."}]}}' > "$d/t.jsonl"
  local out
  out=$(cd "$d/$2" && jq -cn --arg p "$d/t.jsonl" --arg c "$d/$2" '{session_id:"s1",transcript_path:$p,cwd:$c}' |
    CLAUDE_PROJECT_DIR="$d" bash "$HOOK" 2>/dev/null)
  if [[ "$(jq -r '.decision // empty' <<<"$out" 2>/dev/null)" == block ]]; then
    echo "$1: loop continues"
  else
    echo "$1: loop ENDS, state file $([[ -f "$d/.claude/ralph-loop.local.md" ]] && echo 'left behind' || echo removed)"
  fi
}
run "session in the project root" .
run "session in src/            " src
```

```
session in the project root: loop continues
session in src/            : loop ENDS, state file left behind
```

**What I ran with.** One line, which keeps one loop per project as today:

```diff
-RALPH_STATE_FILE=".claude/ralph-loop.local.md"
+RALPH_STATE_FILE="${CLAUDE_PROJECT_DIR:-$PWD}/.claude/ralph-loop.local.md"
```

I did not test the fix proposed above (worktree root from the payload's `cwd`). If `cwd` is the directory the session is in at that moment, it gets back to the project only when the project is a git repository and the subfolder is not a repository of its own. `CLAUDE_PROJECT_DIR` does not depend on git; the loops above only kept running because it was set in the hook calls.
