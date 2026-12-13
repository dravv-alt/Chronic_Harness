"""Fixed, single-process clinic preparation. Restart always re-reads evidence."""
from enum import StrEnum
from hashlib import sha256
import json
import re
import sqlite3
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


def digest(text):
    return sha256(text.encode()).hexdigest()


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
    key = digest("v1/owner/" + req.request_id)
    fingerprint = digest(req.model_dump_json() + "/" + str(budget))
    db.execute("CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, hash TEXT, state TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS transitions(id TEXT, state TEXT)")
    with db:
        db.execute("INSERT OR IGNORE INTO runs VALUES(?,?,?)", (key, fingerprint, State.RECEIVED))
        prior, state = db.execute("SELECT hash,state FROM runs WHERE id=?", (key,)).fetchone()
        if prior != fingerprint:
            return {"status": State.BLOCKED, "error": "CHANGED_PAYLOAD"}
        if state == State.CANCELLED:
            return {"status": State.CANCELLED}

    def mark(state):
        with db:
            db.execute("UPDATE runs SET state=? WHERE id=?", (state, key))
            db.execute("INSERT INTO transitions VALUES(?,?)", (key, state))
        return {"status": state}

    try:
        mark(State.RECEIVED)
        reader.authorize_at_delivery(req)
        if cancel:
            return mark(State.CANCELLED)
        mark(State.SCOPED)
        mark(State.INTAKE)
        if not re.fullmatch("[a-z0-9][a-z0-9_-]*", req.visit):
            return mark(State.WAITING_CLARIFICATION)
        mark(State.RETRIEVAL)
        draft = retrieve(reader, req, budget)
        mark(State.DRAFT)
        mark(State.VERIFY)
        # Second scoped batch checks all fields again, including erasure and revision.
        result = render(req, draft, retrieve(reader, req, budget))
        reader.authorize_at_delivery(req)
        mark(result["status"])
        return result
    except PermissionError:
        return mark(State.BLOCKED)
    except (TimeoutError, ConnectionError, RuntimeError, ValueError, sqlite3.Error) as exc:
        return dict(mark(State.FAILED), error="TIMEOUT" if isinstance(exc, TimeoutError)
                    else "EXECUTION_FAILURE")
