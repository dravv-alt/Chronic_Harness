"""Append-only bitemporal ingestion, revision semantics, edge inheritance, and cascade rules (P2)."""

from __future__ import annotations

import sqlite3
from typing import Any
import uuid

from .audit import audit_append
from .conflicts import (
    check_interpretation_incompatibility,
    check_stale_basis,
    normalize_slot_value,
    open_conflict,
)
from .models import (
    AUTHORITY_CLINICIAN,
    HARD_RELS,
    TEMPORAL_RELS,
    compute_nuclearity,
)
from .store import MemoryStore, canonical_json


def _valid_interval_contains(r: sqlite3.Row, t: str) -> bool:
    return r["valid_from"] <= t and (r["valid_to"] is None or t < r["valid_to"])


def current_belief(
    db: sqlite3.Connection, patient_id: str
) -> list[sqlite3.Row]:
    """Section 4 query 1: current active system beliefs (valid_to null AND tx_to null)."""
    return db.execute(
        "SELECT * FROM csu WHERE patient_id=? AND valid_to IS NULL AND tx_to IS NULL "
        "ORDER BY valid_from, tx_from, csu_id",
        (patient_id,),
    ).fetchall()


def true_at(
    db: sqlite3.Connection, patient_id: str, t: str
) -> list[sqlite3.Row]:
    """Section 4 query 2: what was clinically true at t using latest system knowledge."""
    return db.execute(
        "SELECT * FROM csu WHERE patient_id=? "
        "AND valid_from <= ? AND (valid_to IS NULL OR ? < valid_to) "
        "ORDER BY valid_from, tx_from, csu_id",
        (patient_id, t, t),
    ).fetchall()


def believed_at(
    db: sqlite3.Connection, patient_id: str, tau: str
) -> list[sqlite3.Row]:
    """Section 4 query 3: what did the system believe as of transaction time tau."""
    return db.execute(
        "SELECT * FROM csu WHERE patient_id=? "
        "AND tx_from <= ? AND (tx_to IS NULL OR ? < tx_to) "
        "AND (initial_valid_to IS NULL OR ? < initial_valid_to) "
        "ORDER BY valid_from, tx_from, csu_id",
        (patient_id, tau, tau, tau),
    ).fetchall()


def _inherit_hard_edges(
    db: sqlite3.Connection,
    old_csu_id: str,
    new_csu_id: str,
    tx_now: str,
) -> list[tuple[str, str, str]]:
    """Inherit active hard edges from old_csu_id onto new_csu_id in one transaction."""
    inherited: list[tuple[str, str, str]] = []
    edges = db.execute(
        "SELECT src, dst, rel FROM edge WHERE hard=1 AND tx_to IS NULL AND (src=? OR dst=?)",
        (old_csu_id, old_csu_id),
    ).fetchall()
    for e in edges:
        src, dst, rel = e["src"], e["dst"], e["rel"]
        db.execute(
            "UPDATE edge SET tx_to=? WHERE src=? AND dst=? AND rel=? AND tx_to IS NULL",
            (tx_now, src, dst, rel),
        )
        new_src = new_csu_id if src == old_csu_id else src
        new_dst = new_csu_id if dst == old_csu_id else dst
        if new_src != new_dst:
            db.execute(
                "INSERT OR IGNORE INTO edge(src, dst, rel, hard, tx_from, tx_to) VALUES (?,?,?,1,?,NULL)",
                (new_src, new_dst, rel, tx_now),
            )
            inherited.append((new_src, new_dst, rel))
    return inherited


def _cascade_needs_review(
    db: sqlite3.Connection,
    governor_kind: str,
    old_governor_id: str,
    new_governor_id: str,
    tx_now: str,
    patient_id: str,
    actor_agent: str,
    actor_role: str,
) -> list[str]:
    """When a diagnosis or condition is superseded, mark BASED_ON / CONDITION_ON dependents needs_review."""
    if governor_kind not in {"diagnosis", "condition", "contraindication"}:
        return []
    rows = db.execute(
        "SELECT DISTINCT dst FROM edge WHERE src IN (?, ?) AND rel IN ('CONDITION_ON', 'BASED_ON') AND tx_to IS NULL",
        (old_governor_id, new_governor_id),
    ).fetchall()
    flagged: list[str] = []
    for r in rows:
        did = r["dst"]
        target = db.execute(
            "SELECT csu_id, state FROM csu WHERE csu_id=?", (did,)
        ).fetchone()
        if target and target["state"] == "active":
            db.execute(
                "UPDATE csu SET state='needs_review' WHERE csu_id=?",
                (did,),
            )
            flagged.append(did)
    if flagged:
        audit_append(
            db,
            tx_now,
            {
                "agent": actor_agent,
                "role": actor_role,
                "purpose": "revision_cascade",
                "op": "cascade_needs_review",
                "patient": patient_id,
                "object_ids": flagged,
                "decision": "needs_review",
                "rule_ids": ["REV-CASCADE"],
                "consent_id": None,
                "reason": f"superseded {governor_kind} flagged dependent CSUs for clinician review",
                "manifest_hash": None,
            },
        )
    return flagged


def write_csu(
    store: MemoryStore,
    *,
    patient_id: str,
    kind: str,
    body: str,
    author_agent: str,
    author_role: str,
    purpose: str,
    valid_from: str,
    tx_from: str,
    authority: int = 2,
    slot: str | None = None,
    sensitivity: str = "general",
    nuclearity: str | None = None,
    valid_to: str | None = None,
    basis_ids: list[str] | None = None,
    derived_from: list[str] | None = None,
    payload_extra: dict[str, Any] | None = None,
    edges_out: list[tuple[str, str]] | None = None,  # (dst_csu_id, rel)
    edges_in: list[tuple[str, str]] | None = None,   # (src_csu_id, rel)
    supersedes_id: str | None = None,
    temporal_rel: str = "SUPERSEDES",
    csu_id: str | None = None,
    embedder: Any = None,
    slm_checker: Any = None,
) -> dict[str, Any]:
    """Append a CSU with optimistic basis validation, slot collision checks, and edge inheritance."""
    basis_list = list(basis_ids or [])
    derived_list = list(derived_from or [])
    extra = dict(payload_extra or {})
    out_edges = list(edges_out or [])
    in_edges = list(edges_in or [])

    if temporal_rel not in TEMPORAL_RELS:
        raise ValueError(f"Unsupported temporal relation: {temporal_rel}")

    with store.transaction() as db:
        # 1. Optimistic concurrency check on basis_ids (skip superseding target itself if listed)
        basis_to_check = [b for b in basis_list if b != supersedes_id]
        if basis_to_check:
            ok_basis, stale_map = check_stale_basis(
                db, patient_id, basis_to_check, valid_from, tx_from
            )
            if not ok_basis:
                first_stale = next(iter(stale_map))
                sup = stale_map[first_stale]
                cid = open_conflict(
                    db,
                    patient_id=patient_id,
                    kind="stale_basis",
                    csu_a=first_stale,
                    csu_b=sup[-1] if sup else None,
                    tx_now=tx_from,
                    agent=author_agent,
                    role=author_role,
                    purpose=purpose,
                )
                return {
                    "status": "STALE_BASIS",
                    "stale_basis": stale_map,
                    "superseding_ids": sup,
                    "conflict_id": cid,
                }

        new_id = csu_id or f"csu-{uuid.uuid4().hex[:12]}"
        payload: dict[str, Any] = {"body": body, **extra}
        if "summary" not in payload:
            payload["summary"] = body[:120] if len(body) > 120 else body

        # Force-promotion rules
        links_to_nuc = False
        for target_id, rel in out_edges + in_edges:
            if rel in HARD_RELS:
                trow = db.execute(
                    "SELECT nuclearity FROM csu WHERE csu_id=?", (target_id,)
                ).fetchone()
                if trow and trow["nuclearity"] == "N":
                    links_to_nuc = True
        resolved_nuc = compute_nuclearity(
            kind, body, requested_nuclearity=nuclearity, links_to_nucleus=links_to_nuc
        )

        # Encrypt payload & compute keyed HMAC
        key_id, key_bytes = store.keystore.create_key()
        blob, mac = store.keystore.encrypt_payload(key_id, key_bytes, new_id, payload)

        # Insert new CSU row
        db.execute(
            "INSERT INTO csu("
            "csu_id, patient_id, kind, slot, nuclearity, sensitivity, authority, "
            "payload_enc, key_id, text_hmac, author_agent, basis_ids, derived_from, "
            "valid_from, valid_to, initial_valid_to, tx_from, tx_to, state"
            ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,'active')",
            (
                new_id,
                patient_id,
                kind,
                slot,
                resolved_nuc,
                sensitivity,
                int(authority),
                blob,
                key_id,
                mac,
                author_agent,
                canonical_json(basis_list) if basis_list else None,
                canonical_json(derived_list) if derived_list else None,
                valid_from,
                valid_to,
                valid_to,
                tx_from,
            ),
        )
        store.fts_upsert(new_id, body)
        if embedder is not None:
            embedder.index_csu(db, patient_id, new_id, body, tx_from)

        opened_conflicts: list[str] = []
        inherited_edges: list[tuple[str, str, str]] = []
        cascade_flagged: list[str] = []

        # 2. Explicit revision / supersession handling
        if supersedes_id is not None:
            old_row = db.execute(
                "SELECT * FROM csu WHERE csu_id=? AND patient_id=?",
                (supersedes_id, patient_id),
            ).fetchone()
            if old_row is None:
                raise KeyError(f"Target CSU to supersede not found: {supersedes_id}")
            if old_row["tx_to"] is not None or old_row["state"] == "tombstoned":
                # Already superseded or tombstoned -> stale target conflict!
                sup = [r["src"] for r in db.execute(
                    "SELECT src FROM edge WHERE dst=? AND rel IN ('SUPERSEDES','CORRECTS') AND tx_to IS NULL",
                    (supersedes_id,),
                ).fetchall()]
                cid = open_conflict(
                    db,
                    patient_id=patient_id,
                    kind="stale_basis",
                    csu_a=new_id,
                    csu_b=sup[0] if sup else supersedes_id,
                    tx_now=tx_from,
                    agent=author_agent,
                    role=author_role,
                    purpose=purpose,
                )
                opened_conflicts.append(cid)
            elif authority < old_row["authority"]:
                # Lower-authority claim cannot overwrite higher-authority record
                cid = open_conflict(
                    db,
                    patient_id=patient_id,
                    kind="claim_discrepancy",
                    csu_a=new_id,
                    csu_b=supersedes_id,
                    tx_now=tx_from,
                    agent=author_agent,
                    role=author_role,
                    purpose=purpose,
                )
                opened_conflicts.append(cid)
            else:
                # Close old intervals atomically (only valid_to and tx_to mutated)
                db.execute(
                    "UPDATE csu SET valid_to=?, tx_to=? WHERE csu_id=?",
                    (valid_from, tx_from, supersedes_id),
                )
                db.execute(
                    "INSERT OR IGNORE INTO edge(src, dst, rel, hard, tx_from, tx_to) VALUES (?,?,?,0,?,NULL)",
                    (new_id, supersedes_id, temporal_rel, tx_from),
                )
                inherited_edges = _inherit_hard_edges(db, supersedes_id, new_id, tx_from)
                cascade_flagged = _cascade_needs_review(
                    db,
                    old_row["kind"],
                    supersedes_id,
                    new_id,
                    tx_from,
                    patient_id,
                    author_agent,
                    author_role,
                )

        # 3. Attach declared edges on new CSU (Convention: src=governor, dst=governed)
        for dst_id, rel in out_edges:
            hard_flag = 1 if rel in HARD_RELS else 0
            db.execute(
                "INSERT OR IGNORE INTO edge(src, dst, rel, hard, tx_from, tx_to) VALUES (?,?,?,?,?,NULL)",
                (new_id, dst_id, rel, hard_flag, tx_from),
            )
        for src_id, rel in in_edges:
            hard_flag = 1 if rel in HARD_RELS else 0
            db.execute(
                "INSERT OR IGNORE INTO edge(src, dst, rel, hard, tx_from, tx_to) VALUES (?,?,?,?,?,NULL)",
                (src_id, new_id, rel, hard_flag, tx_from),
            )

        # 4. Slot collision & authority check (Section 3 & 4)
        new_norm = normalize_slot_value(payload)
        if slot and supersedes_id is None:
            peers = db.execute(
                "SELECT * FROM csu WHERE patient_id=? AND slot=? AND tx_to IS NULL "
                "AND state != 'tombstoned' AND csu_id != ?",
                (patient_id, slot, new_id),
            ).fetchall()
            for peer in peers:
                overlaps = (
                    (peer["valid_to"] is None or valid_from < peer["valid_to"])
                    and (valid_to is None or peer["valid_from"] < valid_to)
                )
                if not overlaps:
                    continue
                peer_payload = store.decode_csu(peer)
                peer_norm = normalize_slot_value(peer_payload)
                if peer_norm == new_norm:
                    continue
                if authority < peer["authority"]:
                    cid = open_conflict(
                        db,
                        patient_id=patient_id,
                        kind="claim_discrepancy",
                        csu_a=new_id,
                        csu_b=peer["csu_id"],
                        tx_now=tx_from,
                        agent=author_agent,
                        role=author_role,
                        purpose=purpose,
                    )
                    opened_conflicts.append(cid)
                elif authority == peer["authority"]:
                    cid = open_conflict(
                        db,
                        patient_id=patient_id,
                        kind="slot_collision",
                        csu_a=new_id,
                        csu_b=peer["csu_id"],
                        tx_now=tx_from,
                        agent=author_agent,
                        role=author_role,
                        purpose=purpose,
                    )
                    opened_conflicts.append(cid)
                elif authority == AUTHORITY_CLINICIAN:
                    # Clinician authority overrides lower tier on same slot when explicitly replacing
                    cid = open_conflict(
                        db,
                        patient_id=patient_id,
                        kind="slot_collision",
                        csu_a=new_id,
                        csu_b=peer["csu_id"],
                        tx_now=tx_from,
                        agent=author_agent,
                        role=author_role,
                        purpose=purpose,
                    )
                    opened_conflicts.append(cid)

        # 5. Interpretation conflict detection
        opened_conflicts.extend(
            check_interpretation_incompatibility(
                store,
                patient_id=patient_id,
                new_csu_id=new_id,
                new_slot=slot,
                new_body=body,
                new_drug=extra.get("drug"),
                valid_t=valid_from,
                tx_now=tx_from,
                slm_checker=slm_checker,
            )
        )

        # 6. Hash-chained audit entry (IDs only)
        audit_append(
            db,
            tx_from,
            {
                "agent": author_agent,
                "role": author_role,
                "purpose": purpose,
                "op": "revise" if supersedes_id else "observe",
                "patient": patient_id,
                "object_ids": [new_id] + ([supersedes_id] if supersedes_id else []),
                "decision": "recorded",
                "rule_ids": ["REV-WRITE"] if supersedes_id else ["INGEST-WRITE"],
                "consent_id": None,
                "reason": (
                    f"{temporal_rel.lower()} {supersedes_id}"
                    if supersedes_id
                    else f"wrote {kind} ({resolved_nuc})"
                ),
                "manifest_hash": None,
            },
        )

        return {
            "status": "ok",
            "csu_id": new_id,
            "nuclearity": resolved_nuc,
            "key_id": key_id,
            "inherited_edges": inherited_edges,
            "cascade_needs_review": cascade_flagged,
            "conflicts_opened": opened_conflicts,
        }
