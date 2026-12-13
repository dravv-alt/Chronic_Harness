"""Append-only bitemporal ingestion, revision semantics, edge inheritance, and cascade rules (P2)."""

from __future__ import annotations

import hashlib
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
from .policy import PolicyEngine


def _valid_interval_contains(r: sqlite3.Row, t: str) -> bool:
    return r["valid_from"] <= t and (r["valid_to"] is None or t < r["valid_to"])


def _basis_conflicted(db: sqlite3.Connection, patient_id: str, csu_id: str, tx: str) -> bool:
    return db.execute(
        """
        SELECT 1 FROM conflict WHERE patient_id=? AND opened_tx <= ?
          AND (csu_a=? OR csu_b=?)
          AND (status <> 'resolved' OR resolved_tx IS NULL OR resolved_tx > ?
               OR resolution_csu_id IS NOT ?)
        LIMIT 1
        """,
        (patient_id, tx, csu_id, csu_id, tx, csu_id),
    ).fetchone() is not None


def temporal_slice_exists_sql(csu_alias: str = "c") -> str:
    """Canonical SQL predicate checking whether csu_alias has an active slice at (t, t, x, x)."""
    return (
        f"EXISTS (SELECT 1 FROM csu_slice _s WHERE _s.csu_id = {csu_alias}.csu_id "
        f"AND _s.valid_from <= ? AND (_s.valid_to IS NULL OR ? < _s.valid_to) "
        f"AND _s.tx_from <= ? AND (_s.tx_to IS NULL OR ? < _s.tx_to))"
    )


def slice_active_at(db: sqlite3.Connection, csu_id: str, t: str, x: str) -> bool:
    """Return True if csu_id has a canonical bitemporal slice active at (t, x)."""
    row = db.execute(
        "SELECT 1 FROM csu_slice WHERE csu_id=? "
        "AND valid_from <= ? AND (valid_to IS NULL OR ? < valid_to) "
        "AND tx_from <= ? AND (tx_to IS NULL OR ? < tx_to) LIMIT 1",
        (csu_id, t, t, x, x),
    ).fetchone()
    return row is not None


def _insert_slice(
    db: sqlite3.Connection,
    *,
    csu_id: str,
    patient_id: str,
    lineage_id: str,
    valid_from: str,
    valid_to: str | None,
    tx_from: str,
) -> str:
    """Insert an active open-ended transaction-time bitemporal slice."""
    sid = f"slc-{uuid.uuid4().hex[:14]}"
    db.execute(
        "INSERT INTO csu_slice("
        "slice_id, csu_id, patient_id, lineage_id, valid_from, valid_to, tx_from, tx_to"
        ") VALUES (?,?,?,?,?,?,?,NULL)",
        (sid, csu_id, patient_id, lineage_id, valid_from, valid_to, tx_from),
    )
    return sid


def split_slices_on_revision(
    db: sqlite3.Connection,
    *,
    lineage_id: str,
    new_csu_id: str,
    patient_id: str,
    valid_from: str,
    valid_to: str | None,
    tx_from: str,
    temporal_rel: str,
) -> None:
    """Split overlapping active lineage slices at tx_from, preserving prior versions non-destructively."""
    active_slices = db.execute(
        "SELECT * FROM csu_slice WHERE patient_id=? AND lineage_id=? AND tx_to IS NULL "
        "ORDER BY valid_from, slice_id",
        (patient_id, lineage_id),
    ).fetchall()
    for s in active_slices:
        sv_from = s["valid_from"]
        sv_to = s["valid_to"]
        overlaps = (sv_to is None or valid_from < sv_to) and (valid_to is None or sv_from < valid_to)
        if not overlaps:
            continue
        db.execute(
            "UPDATE csu_slice SET tx_to=? WHERE slice_id=?",
            (tx_from, s["slice_id"]),
        )
        if sv_from < valid_from:
            _insert_slice(
                db,
                csu_id=s["csu_id"],
                patient_id=patient_id,
                lineage_id=lineage_id,
                valid_from=sv_from,
                valid_to=valid_from,
                tx_from=tx_from,
            )
        if valid_to is not None and (sv_to is None or valid_to < sv_to):
            _insert_slice(
                db,
                csu_id=s["csu_id"],
                patient_id=patient_id,
                lineage_id=lineage_id,
                valid_from=valid_to,
                valid_to=sv_to,
                tx_from=tx_from,
            )

    if temporal_rel != "RETRACTS":
        _insert_slice(
            db,
            csu_id=new_csu_id,
            patient_id=patient_id,
            lineage_id=lineage_id,
            valid_from=valid_from,
            valid_to=valid_to,
            tx_from=tx_from,
        )


def current_belief(
    db: sqlite3.Connection, patient_id: str, now_tx: str | None = None
) -> list[sqlite3.Row]:
    """Section 4 query 1: current active system beliefs (latest active head slice)."""
    if now_tx is None:
        return db.execute(
            "SELECT DISTINCT c.* FROM csu c "
            "JOIN csu_slice s ON s.csu_id = c.csu_id "
            "WHERE c.patient_id=? AND s.valid_to IS NULL AND s.tx_to IS NULL "
            "ORDER BY c.valid_from, c.tx_from, c.csu_id",
            (patient_id,),
        ).fetchall()
    return db.execute(
        "SELECT DISTINCT c.* FROM csu c "
        "JOIN csu_slice s ON s.csu_id = c.csu_id "
        "WHERE c.patient_id=? AND s.tx_to IS NULL "
        "AND (s.valid_to IS NULL OR ? < s.valid_to) "
        "ORDER BY c.valid_from, c.tx_from, c.csu_id",
        (patient_id, now_tx),
    ).fetchall()


def true_at(
    db: sqlite3.Connection, patient_id: str, t: str, now_tx: str | None = None
) -> list[sqlite3.Row]:
    """Section 4 query 2: what was clinically true at t using latest known state (up to now_tx)."""
    if now_tx is None:
        return db.execute(
            "SELECT DISTINCT c.* FROM csu c "
            "JOIN csu_slice s ON s.csu_id = c.csu_id "
            "WHERE c.patient_id=? AND s.tx_to IS NULL "
            "AND s.valid_from <= ? AND (s.valid_to IS NULL OR ? < s.valid_to) "
            "ORDER BY c.valid_from, c.tx_from, c.csu_id",
            (patient_id, t, t),
        ).fetchall()
    return db.execute(
        "SELECT DISTINCT c.* FROM csu c "
        "JOIN csu_slice s ON s.csu_id = c.csu_id "
        "WHERE c.patient_id=? AND "
        "s.valid_from <= ? AND (s.valid_to IS NULL OR ? < s.valid_to) "
        "AND s.tx_from <= ? AND (s.tx_to IS NULL OR ? < s.tx_to) "
        "ORDER BY c.valid_from, c.tx_from, c.csu_id",
        (patient_id, t, t, now_tx, now_tx),
    ).fetchall()


def believed_at(
    db: sqlite3.Connection, patient_id: str, tau: str, t: str | None = None
) -> list[sqlite3.Row]:
    """Section 4 query 3: what did the system believe as of tx time tau (optionally at valid time t)."""
    if t is not None:
        return db.execute(
            "SELECT DISTINCT c.* FROM csu c "
            "JOIN csu_slice s ON s.csu_id = c.csu_id "
            "WHERE c.patient_id=? "
            "AND s.valid_from <= ? AND (s.valid_to IS NULL OR ? < s.valid_to) "
            "AND s.tx_from <= ? AND (s.tx_to IS NULL OR ? < s.tx_to) "
            "ORDER BY c.valid_from, c.tx_from, c.csu_id",
            (patient_id, t, t, tau, tau),
        ).fetchall()
    return db.execute(
        "SELECT DISTINCT c.* FROM csu c "
        "JOIN csu_slice s ON s.csu_id = c.csu_id "
        "WHERE c.patient_id=? "
        "AND s.tx_from <= ? AND (s.tx_to IS NULL OR ? < s.tx_to) "
        "AND (s.valid_to IS NULL OR ? < s.valid_to) "
        "ORDER BY c.valid_from, c.tx_from, c.csu_id",
        (patient_id, tau, tau, tau),
    ).fetchall()


def _inherit_hard_edges(
    db: sqlite3.Connection,
    old_csu_id: str,
    new_csu_id: str,
    tx_now: str,
    *,
    temporal_rel: str = "SUPERSEDES",
    new_edges_in: list[tuple[str, str]] | None = None,
) -> list[tuple[str, str, str]]:
    """Inherit active hard edges from old_csu_id onto new_csu_id non-destructively."""
    if temporal_rel == "RETRACTS":
        return []
    replaced_general_condition_rels: set[str] = set()
    for src_id, rel in (new_edges_in or []):
        srow = db.execute(
            "SELECT kind, sensitivity FROM csu WHERE csu_id=?", (src_id,)
        ).fetchone()
        if srow and srow["kind"] == "condition" and srow["sensitivity"] == "general":
            replaced_general_condition_rels.add(rel)

    inherited: list[tuple[str, str, str]] = []
    edges = db.execute(
        "SELECT src, dst, rel FROM edge WHERE hard=1 "
        "AND tx_from <= ? AND (tx_to IS NULL OR ? < tx_to) AND (src=? OR dst=?)",
        (tx_now, tx_now, old_csu_id, old_csu_id),
    ).fetchall()
    for e in edges:
        src, dst, rel = e["src"], e["dst"], e["rel"]
        if dst == old_csu_id and rel in replaced_general_condition_rels:
            # Skip re-inheriting a superseded cycle's general condition when replacement condition provided
            src_row = db.execute(
                "SELECT kind, sensitivity FROM csu WHERE csu_id=?", (src,)
            ).fetchone()
            if src_row and src_row["kind"] == "condition" and src_row["sensitivity"] == "general":
                continue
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
    operation_id: str | None = None,
    embedder: Any = None,
    slm_checker: Any = None,
    policy: PolicyEngine | None = None,
) -> dict[str, Any]:
    """Append a CSU with optimistic basis validation, operation_id idempotency, slot collision checks, and edge inheritance."""
    basis_list = list(basis_ids or [])
    derived_list = list(derived_from or [])
    extra = dict(payload_extra or {})
    out_edges = list(edges_out or [])
    in_edges = list(edges_in or [])

    if temporal_rel not in TEMPORAL_RELS:
        raise ValueError(f"Unsupported temporal relation: {temporal_rel}")

    op_hash: str | None = None
    if operation_id is not None:
        op_hash = hashlib.sha256(
            canonical_json(
                {
                    "patient_id": patient_id,
                    "author_agent": author_agent,
                    "author_role": author_role,
                    "purpose": purpose,
                    "nuclearity": nuclearity,
                    "csu_id": csu_id,
                    "payload_extra": extra,
                    "derived_from": derived_list,
                    "edges_out": out_edges,
                    "edges_in": in_edges,
                    "kind": kind,
                    "body": body,
                    "slot": slot,
                    "sensitivity": sensitivity,
                    "authority": int(authority),
                    "valid_from": valid_from,
                    "valid_to": valid_to,
                    "tx_from": tx_from,
                    "supersedes_id": supersedes_id,
                    "temporal_rel": temporal_rel,
                    "basis_ids": basis_list,
                }
            ).encode("utf-8")
        ).hexdigest()
        op_hash = f"v2:{op_hash}"

    with store.transaction() as db:
        if operation_id is not None:
            existing_op = db.execute(
                "SELECT * FROM csu WHERE patient_id=? AND operation_id=?",
                (patient_id, operation_id),
            ).fetchone()
            if existing_op is not None:
                if existing_op["state"] == "tombstoned" or not store.keystore.has_key(existing_op["key_id"]):
                    raise PermissionError("The operation receipt is unavailable after erasure")
                if existing_op["sensitivity"] != "general":
                    if policy is None or policy.evaluate_row(
                        author_role, purpose, existing_op, policy.active_consents(db, patient_id), tx_from
                    ).effect != "allow":
                        raise PermissionError("The operation receipt is outside the current consent scope")
                if not (existing_op["operation_hash"] or "").startswith("v2:"):
                    raise ValueError("Legacy operation receipt cannot verify the complete replay request")
                if existing_op["operation_hash"] != op_hash:
                    raise ValueError(
                        f"Idempotency conflict: operation_id '{operation_id}' already committed with different payload"
                    )
                return {
                    "status": "ok",
                    "csu_id": existing_op["csu_id"],
                    "nuclearity": existing_op["nuclearity"],
                    "key_id": existing_op["key_id"],
                    "inherited_edges": [],
                    "cascade_needs_review": [],
                    "conflicts_opened": [],
                    "idempotent_replay": True,
                }
        # 1. Optimistic concurrency check on basis_ids (skip superseding target itself if listed)
        basis_to_check = [b for b in basis_list if b != supersedes_id]
        if basis_to_check:
            ok_basis, stale_map = check_stale_basis(
                db, patient_id, basis_to_check, valid_from, tx_from
            )
            # Reports can cite a record as provenance. Prescriptive writes use it as authority.
            if ok_basis and policy is not None and kind in {"order", "medication", "plan"}:
                consents = policy.active_consents(db, patient_id)
                for basis_id in basis_to_check:
                    basis = db.execute(
                        "SELECT * FROM csu WHERE patient_id=? AND csu_id=?",
                        (patient_id, basis_id),
                    ).fetchone()
                    if policy.evaluate_row(author_role, purpose, basis, consents, tx_from).effect != "allow":
                        raise PermissionError("The operation basis is outside the authorized scope")
                    if _basis_conflicted(db, patient_id, basis_id, tx_from):
                        raise PermissionError("The operation basis is blocked by a conflict")
                    # Conditions govern the basis in the source-to-dependent direction.
                    # Query the edges directly so an expired condition cannot disappear
                    # from the execution check merely because it is absent from a packet.
                    guards = db.execute(
                        """
                        WITH RECURSIVE upstream(id) AS (
                            SELECT ?
                            UNION
                            SELECT e.src FROM edge e JOIN upstream u ON e.dst = u.id
                            WHERE e.rel = 'CONDITION_ON' AND e.hard = 1
                              AND e.tx_from <= ? AND (e.tx_to IS NULL OR ? < e.tx_to)
                        )
                        SELECT c.* FROM upstream u JOIN csu c ON c.csu_id = u.id
                        WHERE c.csu_id <> ?
                        """,
                        (basis_id, tx_from, tx_from, basis_id),
                    )
                    for guard in guards:
                        guard_id = guard["csu_id"]
                        if (guard["patient_id"] != patient_id or guard["state"] != "active"
                                or not slice_active_at(db, guard_id, valid_from, tx_from)
                                or _basis_conflicted(db, patient_id, guard_id, tx_from)
                                or policy.evaluate_row(
                                    author_role, purpose, guard, consents, tx_from
                                ).effect != "allow"):
                            raise PermissionError("The operation basis has an unavailable mandatory condition")
                        payload = store.decode_csu(guard)
                        if payload.get("tombstoned"):
                            raise PermissionError("The operation basis has an unavailable mandatory condition")
                        if "predicate" in payload:
                            from .closure import find_condition_witness

                            witness = find_condition_witness(
                                store, policy, role_name=author_role, purpose=purpose,
                                patient_id=patient_id, condition_csu_id=guard_id,
                                payload=payload, t=valid_from, x=tx_from,
                            )
                            if witness is None or witness.predicate_triggered is not False:
                                raise PermissionError("The operation basis has an uncleared mandatory condition")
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
        key_id, key_bytes = store.create_transaction_key()
        blob, mac = store.keystore.encrypt_payload(key_id, key_bytes, new_id, payload)

        # Insert new CSU row (preserve immutable valid_to; track lineage_id + operation_id)
        db.execute(
            "INSERT INTO csu("
            "csu_id, patient_id, kind, slot, nuclearity, sensitivity, authority, "
            "payload_enc, key_id, text_hmac, author_agent, basis_ids, derived_from, "
            "valid_from, valid_to, initial_valid_to, tx_from, tx_to, lineage_id, operation_id, operation_hash, state"
            ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,?,?,?,'active')",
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
                new_id,
                operation_id,
                op_hash,
            ),
        )
        store.fts_upsert(new_id, body)
        if embedder is not None:
            embedder.index_csu(db, patient_id, new_id, body, tx_from)

        opened_conflicts: list[str] = []
        inherited_edges: list[tuple[str, str, str]] = []
        cascade_flagged: list[str] = []
        inserted_via_revision = False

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
                lineage_id = old_row["lineage_id"] or old_row["csu_id"]
                # Mark superseded head tx_to WITHOUT overwriting csu.valid_to in place
                db.execute(
                    "UPDATE csu SET tx_to=? WHERE csu_id=?",
                    (tx_from, supersedes_id),
                )
                db.execute(
                    "UPDATE csu SET lineage_id=? WHERE csu_id=?",
                    (lineage_id, new_id),
                )
                split_slices_on_revision(
                    db,
                    lineage_id=lineage_id,
                    new_csu_id=new_id,
                    patient_id=patient_id,
                    valid_from=valid_from,
                    valid_to=valid_to,
                    tx_from=tx_from,
                    temporal_rel=temporal_rel,
                )
                inserted_via_revision = True
                db.execute(
                    "INSERT OR IGNORE INTO edge(src, dst, rel, hard, tx_from, tx_to) VALUES (?,?,?,0,?,NULL)",
                    (new_id, supersedes_id, temporal_rel, tx_from),
                )
                inherited_edges = _inherit_hard_edges(
                    db,
                    supersedes_id,
                    new_id,
                    tx_from,
                    temporal_rel=temporal_rel,
                    new_edges_in=in_edges,
                )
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

        if not inserted_via_revision:
            _insert_slice(
                db,
                csu_id=new_id,
                patient_id=patient_id,
                lineage_id=new_id,
                valid_from=valid_from,
                valid_to=valid_to,
                tx_from=tx_from,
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
