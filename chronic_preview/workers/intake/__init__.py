from ...contracts import WorkerResult


def capture(task, report):
    if (task.role, task.purpose) != ("triage", "intake"):
        raise PermissionError()
    return WorkerResult(schema_version="1", task_id=task.task_id, status="SUPPORTED",
        proposals=(), reports=(report,) if report else (), questions=(), refs=(),
        receipts=(), errors=())
