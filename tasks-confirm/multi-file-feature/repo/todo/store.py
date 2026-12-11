"""In-memory task store."""


class Store:
    def __init__(self):
        self._tasks = []

    def add(self, title, priority=2):
        task = {"id": len(self._tasks) + 1, "title": title, "priority": priority, "done": False}
        self._tasks.append(task)
        return task

    def all(self):
        return list(self._tasks)
