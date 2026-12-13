"""In-process capability scoping, not an execution sandbox."""
from datetime import datetime, timedelta, timezone
from time import monotonic

from ..contracts import WorkerTask
from ..gateway import Finding
from ..run_store import digest
from . import intake, visit, validator


class Team:
    def __init__(self, reader, req, budget, journal=None, seconds=5):
        self.reader, self.req, self.journal = reader, req, journal
        self.scoped = req.model_copy(update={"report": None})
        self.budget = budget
        self.until = monotonic() + seconds
        self.deadline = datetime.now(timezone.utc) + timedelta(seconds=seconds)
        self.run = journal.key if journal else digest(req.request_id)
        self.step = 0
        self.draft = None
        self.plan = (("triage", "intake"), ("decision_support", "care_planning"),
                     ("validator", "verify"))

    def _guard(self):
        if monotonic() >= self.until:
            raise TimeoutError()
        self.reader.authorize_at_delivery(self.scoped)

    def _invoke(self, index, fn):
        if self.step != index:
            raise PermissionError("out of order")
        self.step += 1
        role, purpose = self.plan[index]
        task = WorkerTask(schema_version="1", run_id=self.run, task_id=digest(self.run+role),
            step=purpose, role=role, purpose=purpose, effective=self.req.effective,
            recorded=self.req.recorded, refs=self.req.sections if index else (),
            budget=self.budget if index else 0, deadline=self.deadline, workflow_version="1")
        remaining = set(task.refs)
        errors = []

        def read(field):
            self._guard()
            if field not in remaining:
                raise PermissionError("outside capability")
            remaining.remove(field)
            try:
                return self.reader.read(self.scoped, field, task.budget // len(task.refs))
            except (ConnectionError, TimeoutError) as exc:
                errors.append(exc)
                return Finding("EXECUTION_FAILURE")

        state = "FAILED"
        try:
            self._guard()
            out = fn(task, read)
            self._guard()
            if remaining:
                raise RuntimeError("incomplete worker")
            if errors and len(errors) == len(task.refs):
                raise errors[0]
            state = "PARTIAL" if errors else "OK"
            return out
        finally:
            remaining.clear()
            if self.journal:
                self.journal.trace(task, state)

    def intake(self):
        result = self._invoke(0, lambda task, _: intake.capture(task, self.req.report))
        if result.task_id != digest(self.run+"triage") or result.reports != (
                (self.req.report,) if self.req.report else ()):
            raise PermissionError("invalid report")
        return self.scoped.model_copy(update={"report": next(iter(result.reports), None)})

    def prepare(self):
        self.draft = self._invoke(1, visit.collect)
        if self.draft.task_id != digest(self.run+"decision_support"):
            raise PermissionError("wrong task")
        return dict(self.draft.fields)

    def verify(self):
        return self._invoke(2, lambda task, read: validator.check(task, self.scoped, self.draft, read))
