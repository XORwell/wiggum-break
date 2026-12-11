"""Command line: `add TITLE [-p N]`, `list`."""


def run(store, argv):
    cmd, *rest = argv
    if cmd == "add":
        title = rest[0]
        prio = int(rest[2]) if len(rest) > 2 and rest[1] == "-p" else 2
        t = store.add(title, prio)
        return f"added {t['id']}"
    if cmd == "list":
        return "\n".join(f"{t['id']} [{' x'[t['done']]}] {t['title']}" for t in store.all())
    raise SystemExit(f"unknown command: {cmd}")
