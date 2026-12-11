"""Hash-chained append-only audit log and deterministic template narrator (P6)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any


def _entry_hash(seq: int, ts: str, prev: str, body: str) -> str:
    encoded = json.dumps([seq, ts, prev, body], ensure_ascii=False, separators=(",", ":"))
    return "v2:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def audit_append(db: sqlite3.Connection, ts: str, entry: dict[str, Any]) -> str:
    """Append an IDs-only hash-chained entry to the audit table and return its hash."""
    body = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    tip = db.execute("SELECT seq, entry_hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
    seq, prev = (tip[0] + 1, tip[1]) if tip else (1, "GENESIS")
    digest = _entry_hash(seq, ts, prev, body)
    db.execute(
        "INSERT INTO audit(seq, ts, body, prev_hash, entry_hash) VALUES (?,?,?,?,?)",
        (seq, ts, body, prev, digest),
    )
    return digest


def audit_verify(
    db: sqlite3.Connection, *, checkpoint: tuple[int, str] | None = None
) -> tuple[bool, int | None]:
    """Verify hash continuity across every audit row from GENESIS to tip."""
    prev = "GENESIS"
    checkpoint_seen = checkpoint is None
    versioned = False
    for seq, ts, body, ph, eh in db.execute(
        "SELECT seq, ts, body, prev_hash, entry_hash FROM audit ORDER BY seq"
    ):
        if eh.startswith("v2:") or versioned:
            expected = _entry_hash(seq, ts, prev, body)
            versioned = True
        else:
            expected = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
        if ph != prev or expected != eh:
            return False, seq
        if checkpoint is not None and seq == checkpoint[0]:
            if eh != checkpoint[1]:
                return False, seq
            checkpoint_seen = True
        prev = eh
    if not checkpoint_seen and checkpoint is not None:
        return False, checkpoint[0]
    return True, None


def narrate_audit_entry(row: sqlite3.Row | dict[str, Any]) -> str:
    """Render an IDs-only audit entry into a plain-English human sentence without an LLM."""
    ts = row["ts"]
    raw_body = row["body"]
    entry = json.loads(raw_body) if isinstance(raw_body, str) else raw_body

    agent = entry.get("agent", "unknown-agent")
    role = entry.get("role", "unknown-role")
    purpose = entry.get("purpose", "unspecified")
    op = entry.get("op", "action")
    patient = entry.get("patient", "unknown-patient")
    obj_ids = entry.get("object_ids") or []
    decision = entry.get("decision", "recorded")
    rule_ids = entry.get("rule_ids") or []
    consent_id = entry.get("consent_id")
    reason = entry.get("reason", "recorded")

    count = len(obj_ids)
    obj_phrase = (
        f"{count} record(s) [{', '.join(obj_ids[:5])}{'...' if count > 5 else ''}]"
        if count > 0
        else "0 records"
    )
    rules_phrase = ", ".join(rule_ids) if rule_ids else "POLICY"
    consent_phrase = f" with consent {consent_id}" if consent_id else ""

    verb_map = {
        "assemble": "assembled context over",
        "observe": "recorded",
        "revise": "revised",
        "resolve_conflict": "resolved conflict touching",
        "delete": "crypto-shredded",
        "retention": "executed retention policy over",
        "current_belief": "queried current belief over",
        "true_at": "queried valid-time state over",
        "believed_at": "queried transaction-time belief over",
        "policy_check": "checked access to",
        "consent": "updated consent covering",
        "review_queue": "routed low-confidence extraction to review queue for",
    }
    verb = verb_map.get(op, f"executed {op} on")
    return (
        f"At {ts}, agent {agent} (role: {role}) {verb} {obj_phrase} for patient "
        f"{patient} under purpose '{purpose}' -> {decision} by rule {rules_phrase}"
        f"{consent_phrase} ({reason})."
    )


def narrate_audit_log(
    db: sqlite3.Connection,
    patient_id: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Return narrated audit entries alongside structural chain metadata."""
    rows = db.execute(
        "SELECT seq, ts, body, prev_hash, entry_hash FROM audit ORDER BY seq DESC LIMIT ?",
        (limit,),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in reversed(rows):
        parsed = json.loads(r["body"])
        if patient_id and parsed.get("patient") != patient_id:
            continue
        out.append(
            {
                "seq": r["seq"],
                "ts": r["ts"],
                "entry": parsed,
                "sentence": narrate_audit_entry(r),
                "entry_hash": r["entry_hash"],
            }
        )
    return out
