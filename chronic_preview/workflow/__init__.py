"""Fixed, single-process clinic preparation. Restart always re-reads evidence."""
from enum import StrEnum
from ..run_store import Journal, Superseded, digest
import re
import sqlite3
from ..workers.runtime import Team
from ..verification import verified

from pydantic import ValidationError

from ..contracts import WorkflowRequest
from ..gateway import Finding, VisitReader


class State(StrEnum):
    RECEIVED = "RECEIVED"
    SCOPED = "SCOPED"
    INTAKE = "INTAKE"
    RETRIEVAL = "RETRIEVAL"
    DRAFT = "DRAFT"
    VERIFY = "VERIFY"
    DELIVERED = "DELIVERED"
    PARTIAL = "PARTIAL"
    WAITING_CLARIFICATION = "WAITING_CLARIFICATION"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    BLOCKED = "BLOCKED"


def retrieve(reader, req, budget):
    if not 0 <= budget <= 2048:
        raise ValueError("invalid budget")
    return {field: reader.read(req, field, budget // len(req.sections))
            for field in req.sections}


def render(req, draft, current):
    readings, gaps = [], []
    for field in req.sections:
        item = current.get(field, Finding("EXECUTION_FAILURE"))
        if item == draft.get(field) and verified(field, item, req):
            dest = gaps if item.status == "NOT_ASSESSED" else readings
            dest.append(f"{item.quote} [{req.visit}/{item.source}, {item.date}]")
        else:
            status = item.status if item.source is None else "UNVERIFIED"
            gaps.append(f"{field.replace('_', ' ')} — {status}. Please confirm.")
    return dict(status=State.PARTIAL if gaps else State.DELIVERED,
                patient_reports=[req.report] if req.report else [],
                documented=readings, questions=gaps)


def run_workflow(reader: VisitReader, db: sqlite3.Connection, payload: str, *,
                 budget=1024, cancel=False):
    try:
        req = WorkflowRequest.model_validate_json(payload)
    except ValidationError:
        return {"status": State.WAITING_CLARIFICATION, "error": "INVALID"}
    try:
        reader.authorize_at_delivery(req)
        journal = Journal.begin(db, req, budget)
        if not journal:
            return {"status": State.CANCELLED}
        return _execute(reader, req, journal, budget, cancel)
    except Superseded:
        return {"status": State.BLOCKED, "error": "SUPERSEDED"}
    except PermissionError:
        return {"status": State.BLOCKED}
    except ValueError:
        return {"status": State.BLOCKED, "error": "CHANGED_PAYLOAD"}
    except sqlite3.Error:
        return {"status": State.FAILED, "error": "STORAGE_FAILURE"}


def _execute(reader, req, journal, budget, cancel):
    mark = journal.mark
    try:
        reader.authorize_at_delivery(req)
        if cancel:
            return mark(State.CANCELLED)
        mark(State.SCOPED)
        mark(State.INTAKE)
        team = Team(reader, req, budget, journal)
        req = team.intake()
        if not re.fullmatch("[a-z0-9][a-z0-9_-]*", req.visit):
            return mark(State.WAITING_CLARIFICATION)
        mark(State.RETRIEVAL)
        draft = team.prepare()
        mark(State.DRAFT)
        mark(State.VERIFY)
        # Second scoped batch checks all fields again, including erasure and revision.
        current = team.verify()
        result = render(req, draft, current)
        reader.authorize_at_delivery(req)
        mark(result["status"], refs=[item.source for f, item in current.items()
             if item == draft[f] and verified(f, item, req)])
        return result
    except PermissionError:
        return mark(State.BLOCKED)
    except (TimeoutError, ConnectionError, RuntimeError, ValueError, sqlite3.Error) as exc:
        return mark(State.FAILED, error="TIMEOUT" if isinstance(exc, TimeoutError)
                    else "EXECUTION_FAILURE")
