from dataclasses import dataclass

from ...gateway import Finding


@dataclass(frozen=True)
class Draft:
    task_id: str
    fields: tuple[tuple[str, Finding], ...]


def collect(task, read):
    if (task.role, task.purpose) != ("decision_support", "care_planning"):
        raise PermissionError()
    return Draft(task.task_id, tuple((field, read(field)) for field in task.refs))
