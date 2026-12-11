"""Formatting helpers."""


def line(task):
    return f"{task['id']} [{' x'[task['done']]}] {task['title']}"
