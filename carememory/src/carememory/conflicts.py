"""First-class conflict detection (slot collision, stale basis, interpretation incompatibility) (P4)."""

from __future__ import annotations

import json
import sqlite3
from typing import Any
import uuid

from .audit import audit_append
from .models import AUTHORITY_CLINICIAN


INCOMPATIBILITY_PAIRS: tuple[tuple[str, str], ...] = (
    ("avoid", "continue"),
    ("avoid", "start"),
    ("avoid", "resume"),
    ("discontinue", "continue"),
    ("discontinue", "start"),
    ("discontinue", "resume"),
    ("hold", "continue"),
    ("hold", "administer"),
    ("contraindicated", "prescribe"),
    ("contraindicated", "start"),
    ("contraindicated", "resume"),
)


def normalize_slot_value(payload: dict[str, Any]) -> str:
    """Produce a normalized comparison signature for slot collision detection."""
    if "normalized_value" in payload and payload["normalized_value"] is not None:
        return str(payload["normalized_value"]).strip().lower()
    if "value" in payload and payload["value"] is not None:
        return str(payload["value"]).strip().lower()
    return str(payload.get("body", "")).strip().lower()


def extract_polarity_tokens(text: str) -> set[str]:
    lower = text.lower()
    tokens: set[str] = set()
    for word in (
        "avoid",
        "discontinue",
        "discontinued",
        "hold",
        "contraindicated",
        "continue",
        "start",
        "resume",
        "administer",
        "prescribe",
    ):
        if word in lower:
            canon = "discontinue" if word == "discontinued" else word
            tokens.add(canon)
    return tokens


def open_conflict(
    db: sqlite3.Connection,
    *,
    patient_id: str,
    kind: str,
    csu_a: str | None,
    csu_b: str | None,
    tx_now: str,
    agent: str = "system",
    role: str = "system",
    purpose: str = "conflict_detection",
) -> str:
    """Create a persistent first-class conflict node if an identical open pair doesn't exist."""
    existing = db.execute(
        "SELECT conflict_id FROM conflict "
        "WHERE patient_id=? AND kind=? AND status='open' "
        "AND ((csu_a=? AND csu_b=?) OR (csu_a=? AND csu_b=?))",
        (patient_id, kind, csu_a, csu_b, csu_b, csu_a),
    ).fetchone()
    if existing is not None:
        return existing["conflict_id"]

    cid = f"cnf-{uuid.uuid4().hex[:12]}"
    db.execute(
        "INSERT INTO conflict(conflict_id, patient_id, kind, csu_a, csu_b, status, opened_tx, resolved_tx, resolution_csu_id) "
        "VALUES (?,?,?,?,?,'open',?,NULL,NULL)",
        (cid, patient_id, kind, csu_a, csu_b, tx_now),
    )
    audit_append(
        db,
        tx_now,
        {
            "agent": agent,
            "role": role,
            "purpose": purpose,
            "op": "open_conflict",
            "patient": patient_id,
            "object_ids": [x for x in (cid, csu_a, csu_b) if x],
            "decision": "flagged",
            "rule_ids": [f"CONFLICT-{kind.upper()}"],
            "consent_id": None,
            "reason": f"{kind} conflict opened",
            "manifest_hash": None,
        },
    )
    return cid


def find_superseding_ids(db: sqlite3.Connection, csu_id: str) -> list[str]:
    """Traverse active SUPERSEDES / CORRECTS edges to locate current successors."""
    out: list[str] = []
    cur = csu_id
    visited = {csu_id}
    for _ in range(16):
        row = db.execute(
            "SELECT src FROM edge WHERE dst=? AND rel IN ('SUPERSEDES', 'CORRECTS') AND tx_to IS NULL",
            (cur,),
        ).fetchone()
        if row is None or row["src"] in visited:
            break
        nxt = row["src"]
        visited.add(nxt)
        out.append(nxt)
        cur = nxt
    return out


def check_stale_basis(
    db: sqlite3.Connection,
    patient_id: str,
    basis_ids: list[str],
    t_valid: str,
    tx_now: str,
) -> tuple[bool, dict[str, list[str]]]:
    """Verify optimistic concurrency over declared basis_ids at write time."""
    stale: dict[str, list[str]] = {}
    for bid in basis_ids:
        row = db.execute(
            "SELECT * FROM csu WHERE csu_id=? AND patient_id=?",
            (bid, patient_id),
        ).fetchone()
        if row is None:
            stale[bid] = []
            continue
        is_valid_now = (
            row["state"] == "active"
            and row["tx_to"] is None
            and row["tx_from"] <= tx_now
            and row["valid_from"] <= t_valid
            and (row["valid_to"] is None or t_valid < row["valid_to"])
        )
        if not is_valid_now:
            stale[bid] = find_superseding_ids(db, bid)
    return (len(stale) == 0), stale


def check_interpretation_incompatibility(
    store: Any,
    patient_id: str,
    new_csu_id: str,
    new_slot: str | None,
    new_body: str,
    new_drug: str | None,
    valid_t: str,
    tx_now: str,
    slm_checker: Any = None,
) -> list[str]:
    """Detect incompatible stances across active CSUs on matching drug/subject."""
    if not new_drug and not new_slot:
        return []
    new_pols = extract_polarity_tokens(new_body)
    if slm_checker is None and not new_pols:
        return []

    opened: list[str] = []
    rows = store.conn.execute(
        "SELECT * FROM csu WHERE patient_id=? AND tx_to IS NULL AND state != 'tombstoned' AND csu_id != ?",
        (patient_id, new_csu_id),
    ).fetchall()

    for r in rows:
        if r["valid_to"] is not None and valid_t >= r["valid_to"]:
            continue
        payload = store.decode_csu(r)
        if payload.get("tombstoned"):
            continue
        old_body = str(payload.get("body", ""))
        old_drug = payload.get("drug") or (r["slot"].split(":")[1] if r["slot"] and ":" in r["slot"] else None)
        subject_match = bool(
            (new_drug and old_drug and new_drug.lower() == old_drug.lower())
            or (new_slot and r["slot"] and new_slot.split(":")[:2] == r["slot"].split(":")[:2])
        )
        if not subject_match:
            continue

        old_pols = extract_polarity_tokens(old_body)
        conflict_hit = False
        for a, b in INCOMPATIBILITY_PAIRS:
            if (a in new_pols and b in old_pols) or (b in new_pols and a in old_pols):
                conflict_hit = True
                break
        if not conflict_hit and slm_checker is not None:
            conflict_hit = bool(slm_checker(new_body, old_body))

        if conflict_hit:
            cid = open_conflict(
                store.conn,
                patient_id=patient_id,
                kind="interpretation_conflict",
                csu_a=new_csu_id,
                csu_b=r["csu_id"],
                tx_now=tx_now,
            )
            opened.append(cid)
    return opened


def list_conflicts(
    db: sqlite3.Connection,
    patient_id: str,
    status: str | None = "open",
    csu_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    sql = "SELECT * FROM conflict WHERE patient_id=?"
    params: list[Any] = [patient_id]
    if status is not None:
        sql += " AND status=?"
        params.append(status)
    sql += " ORDER BY opened_tx, conflict_id"
    rows = db.execute(sql, tuple(params)).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        if csu_ids is not None and r["csu_a"] not in csu_ids and r["csu_b"] not in csu_ids:
            continue
        out.append(dict(r))
    return out


def resolve_conflict(
    db: sqlite3.Connection,
    *,
    conflict_id: str,
    patient_id: str,
    resolution_csu_id: str,
    actor_agent: str,
    actor_role: str,
    actor_authority: int,
    tx_now: str,
) -> dict[str, Any]:
    """Resolve an open conflict (requires clinician authority == 3)."""
    if actor_authority < AUTHORITY_CLINICIAN:
        raise PermissionError("Conflict resolution requires clinician authority")
    row = db.execute(
        "SELECT * FROM conflict WHERE conflict_id=? AND patient_id=?",
        (conflict_id, patient_id),
    ).fetchone()
    if row is None:
        raise KeyError(f"Conflict not found: {conflict_id}")
    if row["status"] == "resolved":
        if row["resolution_csu_id"] == resolution_csu_id:
            return dict(row)
        raise ValueError(
            f"Conflict {conflict_id} already resolved with '{row['resolution_csu_id']}', "
            f"cannot overwrite with '{resolution_csu_id}'"
        )
    res_csu = db.execute(
        "SELECT csu_id, state FROM csu WHERE csu_id=? AND patient_id=?",
        (resolution_csu_id, patient_id),
    ).fetchone()
    if res_csu is None or res_csu["state"] == "tombstoned":
        raise ValueError(f"Invalid or tombstoned resolution CSU: {resolution_csu_id}")

    db.execute(
        "UPDATE conflict SET status='resolved', resolved_tx=?, resolution_csu_id=? WHERE conflict_id=?",
        (tx_now, resolution_csu_id, conflict_id),
    )
    audit_append(
        db,
        tx_now,
        {
            "agent": actor_agent,
            "role": actor_role,
            "purpose": "resolution",
            "op": "resolve_conflict",
            "patient": patient_id,
            "object_ids": [conflict_id, resolution_csu_id],
            "decision": "resolved",
            "rule_ids": ["CONFLICT-RESOLVE"],
            "consent_id": None,
            "reason": "clinician resolved open discrepancy",
            "manifest_hash": None,
        },
    )
    return dict(
        db.execute(
            "SELECT * FROM conflict WHERE conflict_id=?", (conflict_id,)
        ).fetchone()
    )
