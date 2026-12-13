from ...gateway import Finding
from ...verification import verified


def check(task, request, draft, read):
    if (task.role, task.purpose) != ("validator", "verify"):
        raise PermissionError()
    if tuple(f for f, _ in draft.fields) != task.refs:
        raise PermissionError()
    checked = {}
    for field, candidate in draft.fields:
        item = read(field)
        if item != candidate or (item.source and not verified(field, item, request)):
            item = Finding("UNVERIFIED")
        checked[field] = item
    return checked
