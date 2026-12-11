"""Redaction applied when the corpus is built.

`data/runs/` is the export of the study (`export_runs.py`), which already
replaces sandbox and home paths and drops session ids. What is listed here is
what that export let through and `scan.py` found. `data/runs/` itself is not
edited: the paper's numbers are computed from it, and none of them reads the
text changed here.

Each rule: (id, pattern, replacement, what it removes). The replacement always
holds the word "redacted" so that a reader of the data can see that text was
taken out. `message_hash` is the hash of the whole original message and is
left as recorded.
"""
import re

# Names a connector or tool set can go by. The list is general on purpose: it
# does not say which of them were loaded when the loops were recorded.
_TOOLING = (r"(?:Docs|Gmail|Mail|Drive|Calendar|Slides|Sheets|Slack|Notion|Linear|Jira|Confluence|GitHub|GitLab"
            r"|Hugging ?Face|Neon|Postgres|Browser|Chrome|Playwright|Figma|Sentry|Stripe)")

RULES = [
    ("home_relative_path",
     re.compile(r"(?<![\w~])~/[\w.-]+(?:/[\w.-]+)*"),
     "~/[redacted]",
     "a folder under the home directory of the person who ran the loops, named by an agent that looked "
     "for a file outside its sandbox"),
    ("session_tooling",
     re.compile(rf"(?:\b(?:Claude )?{_TOOLING}(?:/{_TOOLING})*(?: MCP)?|\bMCP) tools\b"),
     "[redacted] tools",
     "connectors loaded in the Claude Code session of the person who ran the loops, mentioned by an "
     "agent as not needed for the task"),
]


def redact(value, counts):
    """`value` with every rule applied to every string in it (keys are left
    alone); `counts[rule id]` is raised per replacement."""
    if isinstance(value, str):
        for rule, pattern, replacement, _ in RULES:
            value, n = pattern.subn(replacement, value)
            if n:
                counts[rule] = counts.get(rule, 0) + n
        return value
    if isinstance(value, list):
        return [redact(v, counts) for v in value]
    if isinstance(value, dict):
        return {k: redact(v, counts) for k, v in value.items()}
    return value
