"""Crypto-shredding deletion, derived artifact purge, TTL rollups, and integrity verifier (P5)."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any
import yaml

from .audit import audit_append
from .closure import hard_bundle
from .models import DeletionReport
from .revision import write_csu
from .store import MemoryStore, canonical_json

_DEFAULT_RETENTION_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "retention.yaml"
)


def compute_deletion_impact(
    db: sqlite3.Connection, target_csu_id: str
) -> tuple[list[str], list[str]]:
    """Compute all CSUs directly governed by or depending on target_csu_id over hard edges."""
    seen: set[str] = {target_csu_id}
    dependents: set[str] = set()
    q: deque[str] = deque([target_csu_id])
    while q:
        cur = q.popleft()
        rows = db.execute(
            "SELECT src, dst, rel FROM edge WHERE hard=1 AND tx_to IS NULL AND (src=? OR dst=?)",
            (cur, cur),
        ).fetchall()
        for r in rows:
            if r["src"] == cur:
                nxt = r["dst"]
                dependents.add(nxt)
            else:
                nxt = r["src"]
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return sorted(seen), sorted(dependents - {target_csu_id})


def snapshot_bundle_hashes(
    store: MemoryStore,
    patient_id: str,
    t: str,
    x: str,
    exclude_csu_id: str | None = None,
) -> dict[str, str]:
    """Compute deterministic cryptographic hashes of unaffected active CSUs & their bundles."""
    rows = store.conn.execute(
        "SELECT * FROM csu WHERE patient_id=? AND tx_to IS NULL AND state != 'tombstoned' ORDER BY csu_id",
        (patient_id,),
    ).fetchall()
    impacted_set = (
        set(compute_deletion_impact(store.conn, exclude_csu_id)[0])
        if exclude_csu_id
        else set()
    )
    hashes: dict[str, str] = {}
    for r in rows:
        cid = r["csu_id"]
        if cid in impacted_set:
            continue
        bundle_ids = hard_bundle(store.conn, cid, t, x) or set()
        if exclude_csu_id and exclude_csu_id in bundle_ids:
            continue
        members = []
        for mid in sorted(bundle_ids):
            mrow = store.conn.execute("SELECT * FROM csu WHERE csu_id=?", (mid,)).fetchone()
            if mrow is None:
                continue
            members.append(
                {
                    "csu_id": mid,
                    "kind": mrow["kind"],
                    "payload": store.decode_csu(mrow),
                    "valid_from": mrow["valid_from"],
                    "valid_to": mrow["valid_to"],
                }
            )
        hashes[cid] = hashlib.sha256(canonical_json(members).encode("utf-8")).hexdigest()
    return hashes


def check_graph_integrity(db: sqlite3.Connection, patient_id: str) -> tuple[bool, bool]:
    """Verify (no_dangling_edges, hard_edges_acyclic) across active edges."""
    dangling = db.execute(
        "SELECT COUNT(*) AS n FROM edge e "
        "LEFT JOIN csu c1 ON e.src=c1.csu_id "
        "LEFT JOIN csu c2 ON e.dst=c2.csu_id "
        "WHERE c1.csu_id IS NULL OR c2.csu_id IS NULL"
    ).fetchone()["n"]
    no_dangling = dangling == 0

    rows = db.execute(
        "SELECT e.src, e.dst FROM edge e "
        "JOIN csu c ON e.src=c.csu_id "
        "WHERE c.patient_id=? AND e.hard=1 AND e.tx_to IS NULL",
        (patient_id,),
    ).fetchall()
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for r in rows:
        adj.setdefault(r["src"], []).append(r["dst"])
        nodes.add(r["src"])
        nodes.add(r["dst"])

    state: dict[str, int] = {}  # 0 unvisited, 1 visiting, 2 done

    def _dfs(u: str) -> bool:
        state[u] = 1
        for v in adj.get(u, ()):
            st = state.get(v, 0)
            if st == 1:
                return False
            if st == 0 and not _dfs(v):
                return False
        state[u] = 2
        return True

    acyclic = all(_dfs(n) for n in nodes if state.get(n, 0) == 0)
    return no_dangling, acyclic


def delete_csu(
    store: MemoryStore,
    *,
    patient_id: str,
    target_csu_id: str,
    authorized_by: str,
    actor_role: str,
    can_delete: bool,
    reason: str,
    tx_now: str,
    t_valid: str | None = None,
    vacuum_after: bool = True,
) -> DeletionReport:
    """Execute Section 7 7-step crypto-shredding deletion + integrity verifier."""
    if not can_delete:
        audit_append(
            store.conn,
            tx_now,
            {
                "agent": authorized_by,
                "role": actor_role,
                "purpose": "deletion",
                "op": "delete",
                "patient": patient_id,
                "object_ids": [target_csu_id],
                "decision": "deny",
                "rule_ids": ["RET-AUTH"],
                "consent_id": None,
                "reason": "role lacks deletion right",
                "manifest_hash": None,
            },
        )
        raise PermissionError(f"Role {actor_role} lacks deletion authority")

    row = store.conn.execute(
        "SELECT * FROM csu WHERE csu_id=? AND patient_id=?",
        (target_csu_id, patient_id),
    ).fetchone()
    if row is None:
        raise KeyError(f"CSU not found for deletion: {target_csu_id}")

    t_eval = t_valid or tx_now
    pre_payload = store.decode_csu(row)
    shredded_plaintext = str(pre_payload.get("body", ""))
    pre_hashes = snapshot_bundle_hashes(
        store, patient_id, t_eval, tx_now, exclude_csu_id=target_csu_id
    )

    with store.transaction() as db:
        # Step 1: Audit deletion initiation (IDs only)
        audit_append(
            db,
            tx_now,
            {
                "agent": authorized_by,
                "role": actor_role,
                "purpose": "deletion",
                "op": "delete_start",
                "patient": patient_id,
                "object_ids": [target_csu_id],
                "decision": "allow",
                "rule_ids": ["RET-START"],
                "consent_id": None,
                "reason": reason,
                "manifest_hash": None,
            },
        )

        # Step 2: Impact computation over hard edges
        impacted_ids, dependent_ids = compute_deletion_impact(db, target_csu_id)

        # Step 3: Shred DEK key outside SQLite, null payload_enc + text_hmac, keep tombstone intervals/edges
        store.keystore.destroy_key(row["key_id"])
        db.execute(
            "UPDATE csu SET payload_enc=NULL, key_id=NULL, text_hmac=NULL, state='tombstoned' "
            "WHERE csu_id=?",
            (target_csu_id,),
        )

        # Step 4: Purge derived artifacts (FTS, embeddings, summaries) via derived_from lineage
        purged_fts, purged_emb, purged_sum = store.purge_derived_for_csu(target_csu_id)

        # Step 5: Dependents whose governor was shredded enter needs_review
        needs_review_ids: list[str] = []
        for did in dependent_ids:
            drow = db.execute(
                "SELECT csu_id, state FROM csu WHERE csu_id=?", (did,)
            ).fetchone()
            if drow and drow["state"] == "active":
                db.execute(
                    "UPDATE csu SET state='needs_review' WHERE csu_id=?", (did,)
                )
                needs_review_ids.append(did)

        # Step 7: Audit completion (IDs only, never deleted content)
        audit_append(
            db,
            tx_now,
            {
                "agent": authorized_by,
                "role": actor_role,
                "purpose": "deletion",
                "op": "delete",
                "patient": patient_id,
                "object_ids": [target_csu_id] + impacted_ids,
                "decision": "tombstoned",
                "rule_ids": ["RET-SHRED"],
                "consent_id": None,
                "reason": f"{reason}; purged fts={purged_fts}, emb={purged_emb}, sum={purged_sum}",
                "manifest_hash": None,
            },
        )

    # Reclaim freed SQLite pages before scanning disk bytes
    if vacuum_after:
        store.vacuum()

    # Step 6: Integrity verifier (edges, acyclicity, unaffected hashes, residual byte scan)
    no_dangling, acyclic = check_graph_integrity(store.conn, patient_id)
    post_hashes = snapshot_bundle_hashes(
        store, patient_id, t_eval, tx_now, exclude_csu_id=target_csu_id
    )
    unaffected_intact = pre_hashes == post_hashes
    residual_hits = (
        store.scan_residual_text(shredded_plaintext)
        if not pre_payload.get("tombstoned") and len(shredded_plaintext) >= 6
        else 0
    )

    return DeletionReport(
        target_csu_id=target_csu_id,
        patient_id=patient_id,
        authorized_by=authorized_by,
        reason=reason,
        impacted_ids=impacted_ids,
        needs_review_ids=needs_review_ids,
        purged_fts=purged_fts,
        purged_embeddings=purged_emb,
        purged_summaries=purged_sum,
        residual_hits=residual_hits,
        unaffected_hashes_intact=unaffected_intact,
        graph_acyclic=acyclic,
        no_dangling_edges=no_dangling,
        passed=(no_dangling and acyclic and unaffected_intact and residual_hits == 0),
    )


def apply_retention_rules(
    store: MemoryStore,
    *,
    patient_id: str,
    now_iso: str,
    authorized_by: str,
    actor_role: str,
    can_delete: bool,
    retention_path: Path | str | None = None,
) -> dict[str, Any]:
    """Roll up raw device readings past TTL into daily summary CSUs, then shred raw rows."""
    cfg_path = Path(retention_path) if retention_path else _DEFAULT_RETENTION_PATH
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))["retention"]
    ttl_map: dict[str, int] = cfg.get("ttl_days", {})
    protected = set(cfg.get("protected_kinds", []))
    now_dt = datetime.fromisoformat(now_iso.replace("Z", "+00:00"))

    rolled_up_groups = 0
    shredded_ids: list[str] = []

    dev_ttl = int(ttl_map.get("device_reading", 30))
    cutoff_dt = now_dt - timedelta(days=dev_ttl)
    cutoff_iso = cutoff_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    raw_devices = store.conn.execute(
        "SELECT * FROM csu WHERE patient_id=? AND kind='device_reading' "
        "AND state != 'tombstoned' AND tx_from <= ? ORDER BY valid_from",
        (patient_id, cutoff_iso),
    ).fetchall()

    by_day_obs: dict[tuple[str, str], list[tuple[sqlite3.Row, dict[str, Any]]]] = {}
    for row in raw_devices:
        payload = store.decode_csu(row)
        day_key = row["valid_from"][:10]
        obs_name = str(payload.get("observable", "reading"))
        by_day_obs.setdefault((day_key, obs_name), []).append((row, payload))

    if cfg.get("rollup", {}).get("enabled", True) and by_day_obs:
        for (day_key, obs_name), items in sorted(by_day_obs.items()):
            vals = [float(p["value"]) for _, p in items if "value" in p]
            unit = str(items[0][1].get("unit", ""))
            source_ids = [r["csu_id"] for r, _ in items]
            if vals:
                summary_text = (
                    f"Daily {obs_name} rollup for {day_key}: "
                    f"n={len(vals)}, min={min(vals):.2f}, max={max(vals):.2f}, mean={sum(vals)/len(vals):.2f} {unit}."
                )
            else:
                summary_text = f"Daily {obs_name} rollup for {day_key}: {len(items)} reading(s)."
            res = write_csu(
                store,
                patient_id=patient_id,
                kind="observation",
                body=summary_text,
                author_agent=authorized_by,
                author_role=actor_role,
                purpose="retention",
                valid_from=f"{day_key}T23:59:59Z",
                tx_from=now_iso,
                authority=2,
                slot=f"summary:daily:{obs_name}:{day_key}",
                derived_from=source_ids,
                payload_extra={"observable": obs_name, "rollup_day": day_key, "count": len(items)},
            )
            if res.get("csu_id"):
                rolled_up_groups += 1
                for sid in source_ids:
                    delete_csu(
                        store,
                        patient_id=patient_id,
                        target_csu_id=sid,
                        authorized_by=authorized_by,
                        actor_role=actor_role,
                        can_delete=can_delete,
                        reason=f"TTL rollup expired (>{dev_ttl}d)",
                        tx_now=now_iso,
                        vacuum_after=False,
                    )
                    shredded_ids.append(sid)

    # Also enforce generic TTL on expired claim/note rows outside protected_kinds
    for kind_name, days in ttl_map.items():
        if kind_name in protected or kind_name == "device_reading":
            continue
        k_cutoff = (now_dt - timedelta(days=int(days))).strftime("%Y-%m-%dT%H:%M:%SZ")
        old_rows = store.conn.execute(
            "SELECT csu_id FROM csu WHERE patient_id=? AND kind=? AND state != 'tombstoned' AND tx_from <= ?",
            (patient_id, kind_name, k_cutoff),
        ).fetchall()
        for r in old_rows:
            cid = r["csu_id"]
            if cid not in shredded_ids:
                delete_csu(
                    store,
                    patient_id=patient_id,
                    target_csu_id=cid,
                    authorized_by=authorized_by,
                    actor_role=actor_role,
                    can_delete=can_delete,
                    reason=f"Retention TTL {kind_name} > {days}d",
                    tx_now=now_iso,
                    vacuum_after=False,
                )
                shredded_ids.append(cid)

    if shredded_ids and cfg.get("vacuum_on_shred", True):
        store.vacuum()

    return {
        "rolled_up_groups": rolled_up_groups,
        "shredded_count": len(shredded_ids),
        "shredded_ids": shredded_ids,
    }
