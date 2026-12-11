"""Hard-constraint bundle closure, condition witness attachment, and G1 verify_closure checker (P1)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import sqlite3
from typing import Any

from .conflicts import list_conflicts
from .models import (
    BundleMember,
    BundleView,
    ConditionWitness,
    ContextManifest,
    GovernanceStub,
    SOFT_RELS,
    evaluate_predicate,
)
from .policy import PolicyEngine
from .revision import slice_active_at, temporal_slice_exists_sql
from .store import MemoryStore


def valid_at(
    r: sqlite3.Row | dict[str, Any],
    t: str,
    x: str,
    *,
    db: sqlite3.Connection | None = None,
) -> bool:
    """Check whether CSU r is active at clinical time t and transaction time x."""
    if db is not None:
        return slice_active_at(db, str(r["csu_id"]), t, x)
    if r["valid_from"] > t:
        return False
    if r["valid_to"] is not None and t >= r["valid_to"]:
        return False
    if r["tx_from"] > x:
        return False
    if r["tx_to"] is not None and x >= r["tx_to"]:
        return False
    return True


def hard_bundle(
    db: sqlite3.Connection,
    seed: str,
    t: str,
    x: str,
    max_nodes: int = 64,
    include_tombstoned_in_closure: bool = True,
) -> set[str] | None:
    """Anchored BFS over hard=1 edges valid at (t, x). Never returns disconnected satellites."""
    seed_row = db.execute("SELECT * FROM csu WHERE csu_id=?", (seed,)).fetchone()
    if seed_row is None or not valid_at(seed_row, t, x, db=db):
        return set()
    if not include_tombstoned_in_closure and seed_row["state"] == "tombstoned":
        return set()

    seen: set[str] = {seed}
    q: deque[str] = deque([seed])
    while q:
        cur = q.popleft()
        rows = db.execute(
            "SELECT src, dst FROM edge WHERE hard=1 AND (src=? OR dst=?) "
            "AND tx_from<=? AND (tx_to IS NULL OR ?<tx_to)",
            (cur, cur, x, x),
        ).fetchall()
        for r_edge in rows:
            s, d = r_edge["src"], r_edge["dst"]
            nxt = d if s == cur else s
            if nxt in seen:
                continue
            r_node = db.execute("SELECT * FROM csu WHERE csu_id=?", (nxt,)).fetchone()
            if r_node is None:
                continue
            if not valid_at(r_node, t, x, db=db):
                continue
            if not include_tombstoned_in_closure and r_node["state"] == "tombstoned":
                continue
            seen.add(nxt)
            q.append(nxt)
            if len(seen) > max_nodes:
                return None
    return seen


def find_condition_witness(
    store: MemoryStore,
    policy: PolicyEngine,
    *,
    role_name: str,
    purpose: str,
    patient_id: str,
    condition_csu_id: str,
    payload: dict[str, Any],
    t: str,
    x: str,
) -> ConditionWitness | None:
    """Attach the latest valid entitled reading matching condition's observable."""
    pred = payload.get("predicate")
    if not isinstance(pred, dict):
        return None
    obs_name = str(pred.get("observable", "")).strip()
    op = str(pred.get("operator", "")).strip()
    threshold = float(pred["threshold"])
    unit = str(pred.get("unit", ""))
    if not obs_name or not op:
        return None

    consents = policy.active_consents(store.conn, patient_id)
    where_sql, params = policy.compile_sql_filter(
        role_name, purpose, patient_id, consents, x, table_alias="c"
    )
    rows = store.conn.execute(
        f"SELECT c.* FROM csu c WHERE {where_sql} AND c.kind IN ('observation', 'device_reading') "
        f"AND c.state != 'tombstoned' AND {temporal_slice_exists_sql('c')} "
        f"ORDER BY c.valid_from DESC, c.tx_from DESC, c.csu_id DESC",
        tuple(params) + (t, t, x, x),
    ).fetchall()

    latest_id: str | None = None
    latest_val: float | None = None
    latest_ts: str | None = None
    for row in rows:
        dec = policy.evaluate_row(role_name, purpose, row, consents, x)
        if dec.effect == "deny":
            continue
        p = store.decode_csu(row)
        if str(p.get("observable", "")).strip().lower() == obs_name.lower() and "value" in p:
            try:
                latest_val = float(p["value"])
                latest_id = row["csu_id"]
                latest_ts = row["valid_from"]
                break
            except (TypeError, ValueError):
                continue

    triggered: bool | None = None
    if latest_val is not None:
        triggered = evaluate_predicate(obs_name, op, threshold, latest_val)
        verdict = "TRIGGERED/ALERT" if triggered else "within safe bound"
        summary = (
            f"Witness for {obs_name} ({op} {threshold} {unit}): "
            f"latest {latest_val} {unit} at {latest_ts} [{latest_id}] -> {verdict}"
        )
    else:
        summary = f"Witness for {obs_name} ({op} {threshold} {unit}): no authorized reading at {t}"

    return ConditionWitness(
        condition_id=condition_csu_id,
        observable=obs_name,
        operator=op,
        threshold=threshold,
        unit=unit,
        reading_id=latest_id,
        reading_value=latest_val,
        reading_ts=latest_ts,
        predicate_triggered=triggered,
        summary=summary,
    )


def soft_expand(
    db: sqlite3.Connection,
    core_ids: set[str],
    t: str,
    x: str,
    *,
    max_extra: int = 4,
) -> tuple[set[str], list[tuple[str, str, str, int]]]:
    """Attach bounded 1-hop optional SOFT_RELS satellites active at (t, x) without crossing hard gates."""
    if not core_ids or max_extra <= 0:
        return set(), []
    id_list = sorted(core_ids)
    ph = ",".join("?" for _ in id_list)
    soft_ph = ",".join("?" for _ in SOFT_RELS)
    rows = db.execute(
        f"SELECT src, dst, rel FROM edge WHERE hard=0 AND rel IN ({soft_ph}) "
        f"AND tx_from <= ? AND (tx_to IS NULL OR ? < tx_to) "
        f"AND (src IN ({ph}) OR dst IN ({ph})) ORDER BY src, dst, rel",
        tuple(SOFT_RELS) + (x, x) + tuple(id_list) + tuple(id_list),
    ).fetchall()

    soft_ids: set[str] = set()
    cand_edges: list[tuple[str, str, str, int]] = []
    for er in rows:
        src, dst, rel = str(er["src"]), str(er["dst"]), str(er["rel"])
        nbr = dst if src in core_ids and dst not in core_ids else (src if dst in core_ids and src not in core_ids else None)
        if nbr is None:
            continue
        if nbr not in soft_ids:
            if len(soft_ids) >= max_extra:
                continue
            nrow = db.execute("SELECT * FROM csu WHERE csu_id=?", (nbr,)).fetchone()
            if nrow is None or nrow["state"] == "tombstoned" or not valid_at(nrow, t, x, db=db):
                continue
            # Only attach optional satellites whose own hard closure is contained in core_ids | {nbr}
            own_hard = hard_bundle(db, nbr, t, x, max_nodes=len(core_ids) + 4)
            if own_hard is None or not own_hard.issubset(core_ids | {nbr}):
                continue
            soft_ids.add(nbr)
        if nbr in soft_ids:
            cand_edges.append((src, dst, rel, 0))
    return soft_ids, cand_edges


def apply_policy_to_bundle(
    store: MemoryStore,
    policy: PolicyEngine,
    *,
    role_name: str,
    purpose: str,
    patient_id: str,
    root: str,
    member_ids: set[str],
    t: str,
    x: str,
    pinned: bool = False,
    score: float = 1.0,
    soft_member_ids: set[str] | None = None,
    soft_edges: list[tuple[str, str, str, int]] | None = None,
) -> BundleView:
    """Evaluate policy over core hard bundle + optional soft satellites, emitting stubs only for core dependencies."""
    consents = policy.active_consents(store.conn, patient_id)
    id_list = sorted(member_ids)
    soft_only_ids = sorted(set(soft_member_ids or set()) - member_ids)
    all_lookup_ids = sorted(member_ids | set(soft_only_ids))
    ph = ",".join("?" for _ in id_list)
    ph_all = ",".join("?" for _ in all_lookup_ids)
    rows = {
        r["csu_id"]: r
        for r in store.conn.execute(
            f"SELECT * FROM csu WHERE csu_id IN ({ph_all})", tuple(all_lookup_ids)
        ).fetchall()
    }
    edges_raw = store.conn.execute(
        f"SELECT src, dst, rel, hard FROM edge WHERE hard=1 "
        f"AND tx_from <= ? AND (tx_to IS NULL OR ? < tx_to) "
        f"AND src IN ({ph}) AND dst IN ({ph})",
        (x, x) + tuple(id_list) + tuple(id_list),
    ).fetchall()
    hard_edges = [
        (r["src"], r["dst"], r["rel"], int(r["hard"])) for r in edges_raw
    ]

    decisions = {
        cid: policy.evaluate_row(role_name, purpose, rows[cid], consents, x)
        for cid in all_lookup_ids
        if cid in rows
    }

    # Check if strict category withhold requires withholding governed nodes when a governor is denied
    withheld_sensitive = False
    denied_governor_ids: set[str] = set()
    for cid in id_list:
        row = rows[cid]
        dec = decisions[cid]
        if row["state"] == "tombstoned" or dec.effect == "deny":
            denied_governor_ids.add(cid)

    stubs: list[GovernanceStub] = []
    # Any edge (src=governor, dst=governed) where src is denied/tombstoned & dst allowed creates a stub or withhold
    for src, dst, rel, _ in hard_edges:
        if src in denied_governor_ids and dst not in denied_governor_ids:
            gov_row = rows[src]
            gov_dec = decisions[src]
            if policy.should_withhold_governed(role_name, gov_row):
                withheld_sensitive = True
                break
            stubs.append(policy.build_stub(gov_row, dst, rel, gov_dec))
        elif dst in denied_governor_ids and src not in denied_governor_ids:
            # Soft defensive bidirectional stub if a denied/tombstoned node is attached to src
            att_row = rows[dst]
            att_dec = decisions[dst]
            if policy.should_withhold_governed(role_name, att_row):
                withheld_sensitive = True
                break
            stubs.append(policy.build_stub(att_row, src, rel, att_dec))

    if withheld_sensitive:
        return BundleView(
            root=root,
            member_ids=member_ids,
            members=[],
            edges=hard_edges,
            stubs=[],
            witnesses=[],
            conflict_ids=[],
            pinned=pinned,
            score=score,
            tokens=0,
            denied_all=True,
            withheld_for_sensitive_governor=True,
        )

    members: list[BundleMember] = []
    witnesses: list[ConditionWitness] = []
    permitted_soft_ids: set[str] = set()
    for cid in id_list + soft_only_ids:
        is_soft = cid not in member_ids
        row = rows.get(cid)
        dec = decisions.get(cid)
        if row is None or dec is None or row["state"] == "tombstoned" or dec.effect == "deny":
            continue
        payload = store.decode_csu(row)
        display_body, summary = policy.redact_body(row, payload, dec)
        if is_soft:
            permitted_soft_ids.add(cid)
        members.append(
            BundleMember(
                csu_id=cid,
                kind=row["kind"],
                slot=row["slot"],
                nuclearity=row["nuclearity"],
                sensitivity=row["sensitivity"],
                authority=int(row["authority"]),
                body=display_body,
                summary=summary,
                valid_from=row["valid_from"],
                valid_to=row["valid_to"],
                tx_from=row["tx_from"],
                tx_to=row["tx_to"],
                state=row["state"],
                effect=dec.effect,
                rule_ids=dec.rule_ids,
                consent_id=dec.consent_id,
                payload=payload if dec.effect == "allow" else {},
            )
        )
        if dec.effect == "allow":
            w = find_condition_witness(
                store,
                policy,
                role_name=role_name,
                purpose=purpose,
                patient_id=patient_id,
                condition_csu_id=cid,
                payload=payload,
                t=t,
                x=x,
            )
            if w is not None:
                witnesses.append(w)

    if not members:
        return BundleView(
            root=root,
            member_ids=member_ids,
            members=[],
            edges=hard_edges,
            stubs=stubs,
            witnesses=[],
            conflict_ids=[],
            pinned=pinned,
            score=score,
            tokens=0,
            denied_all=True,
        )

    included_id_set = {m.csu_id for m in members}
    visible_soft_edges = [
        e for e in (soft_edges or []) if e[0] in included_id_set and e[1] in included_id_set
    ]
    all_edges = sorted(set(hard_edges) | set(visible_soft_edges))
    active_conflicts = list_conflicts(
        store.conn, patient_id, status="open", csu_ids=included_id_set | member_ids
    )
    conflict_ids = [c["conflict_id"] for c in active_conflicts]

    return BundleView(
        root=root,
        member_ids=member_ids,
        members=members,
        edges=all_edges,
        stubs=stubs,
        witnesses=witnesses,
        conflict_ids=conflict_ids,
        pinned=pinned,
        score=score,
        tokens=0,  # populated by assembler exact renderer
        denied_all=False,
        soft_member_ids=permitted_soft_ids,
    )


@dataclass
class ClosureVerificationResult:
    passed: bool
    violations: list[str]


def verify_closure(
    db: sqlite3.Connection,
    policy: PolicyEngine,
    manifest: ContextManifest,
) -> ClosureVerificationResult:
    """Independent Guarantee G1 line-by-line checker against raw database state."""
    violations: list[str] = []
    included = set(manifest.included_ids)
    elided_roots = {e.bundle_root for e in manifest.elided}
    stub_pairs = {(s.governor_id, s.governored_id) for s in manifest.stubs}
    stub_governors = {s.governor_id for s in manifest.stubs}
    consents = policy.active_consents(db, manifest.patient_id)
    t, x = manifest.valid_time, manifest.tx_time

    # Rule 4: Superseded CSUs never appear as current content
    for uid in included:
        row = db.execute("SELECT * FROM csu WHERE csu_id=?", (uid,)).fetchone()
        if row is None:
            violations.append(f"G1.4 missing included CSU {uid}")
            continue
        if not valid_at(row, t, x, db=db):
            violations.append(f"G1.4 superseded/invalid CSU {uid} appeared at ({t}, {x})")
        if row["state"] == "tombstoned":
            violations.append(f"G1.4 tombstoned CSU {uid} appeared in content")

        # Rule 1 & Rule 2: Hard-reachable valid CSUs must be included OR stubbed if outside entitlement
        bundle = hard_bundle(db, uid, t, x)
        if bundle is None:
            violations.append(f"G1.3 oversized bundle containing {uid} was not elided")
            continue
        for neighbor_id in bundle:
            if neighbor_id == uid or neighbor_id in included:
                continue
            nrow = db.execute("SELECT * FROM csu WHERE csu_id=?", (neighbor_id,)).fetchone()
            if nrow is None:
                continue
            dec = policy.evaluate_row(manifest.role, manifest.purpose, nrow, consents, x)
            if nrow["state"] != "tombstoned" and dec.effect != "deny":
                violations.append(
                    f"G1.1 missing valid entitled hard-bundle member {neighbor_id} attached to {uid}"
                )
            else:
                # Out-of-scope or tombstoned governor/neighbor must have a stub attached
                edge_exists = db.execute(
                    "SELECT 1 FROM edge WHERE hard=1 "
                    "AND tx_from <= ? AND (tx_to IS NULL OR ? < tx_to) "
                    "AND ((src=? AND dst=?) OR (src=? AND dst=?))",
                    (x, x, neighbor_id, uid, uid, neighbor_id),
                ).fetchone()
                if edge_exists is not None and (
                    neighbor_id not in stub_governors
                    and (neighbor_id, uid) not in stub_pairs
                ):
                    violations.append(
                        f"G1.2 missing governance stub for unentitled neighbor {neighbor_id} linked to {uid}"
                    )

    # Rule 3: Elided bundle roots must not have members inside included
    overlap = elided_roots & included
    if overlap:
        violations.append(f"G1.3 elided roots present in included set: {sorted(overlap)}")

    # Rule 5: Every open conflict touching any included CSU must be attached
    manifest_cids = {c["conflict_id"] for c in manifest.conflicts}
    if included:
        open_cnfs = list_conflicts(
            db, manifest.patient_id, status="open", csu_ids=included
        )
        for c in open_cnfs:
            if c["conflict_id"] not in manifest_cids:
                violations.append(
                    f"G1.5 open conflict {c['conflict_id']} touching included CSUs is missing"
                )

    return ClosureVerificationResult(passed=(len(violations) == 0), violations=violations)
