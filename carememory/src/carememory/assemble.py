"""Budget-aware context assembly guaranteeing G1 fact-with-governance closure (P1, P7)."""

from __future__ import annotations

import hashlib
from typing import Any

from .audit import audit_append
from .closure import apply_policy_to_bundle, hard_bundle, verify_closure
from .conflicts import list_conflicts
from .models import (
    BundleMember,
    BundleView,
    ConditionWitness,
    ContextManifest,
    ContextResult,
    ElisionMarker,
    GovernanceStub,
    count_tokens,
)
from .policy import PolicyEngine
from .search.embed import Embedder
from .search.fts import fts_search
from .store import MemoryStore, canonical_json


def render_bundle_text(bundle: BundleView, conflict_lookup: dict[str, dict[str, Any]]) -> str:
    """Render one atomic bundle with provenance, needs_review markers, witnesses, stubs, and conflicts."""
    lines = [f"[BUNDLE {bundle.root}{' (PINNED)' if bundle.pinned else ''}]"]
    order_members = sorted(
        bundle.members,
        key=lambda m: (0 if m.nuclearity == "N" else 1, m.valid_from, m.csu_id),
    )
    for m in order_members:
        flags: list[str] = [m.kind, f"nuc={m.nuclearity}", f"auth={m.authority}", f"valid={m.valid_from}"]
        if m.state == "needs_review":
            flags.append("NEEDS_REVIEW")
        if m.effect == "redact":
            flags.append("REDACTED_DETAIL")
        if m.slot:
            flags.append(f"slot={m.slot}")
        lines.append(f"- {m.csu_id} ({', '.join(flags)}): {m.body}")

    for src, dst, rel, _ in sorted(bundle.edges):
        if any(m.csu_id == src for m in bundle.members) and any(m.csu_id == dst for m in bundle.members):
            lines.append(f"  * EDGE {src} --[{rel}]--> {dst}")

    for s in bundle.stubs:
        lines.append(f"  ! {s.message}")

    for w in bundle.witnesses:
        lines.append(f"  @ {w.summary}")

    for cid in bundle.conflict_ids:
        cnf = conflict_lookup.get(cid)
        if cnf:
            lines.append(
                f"  !! OPEN_CONFLICT {cid} ({cnf['kind']}): {cnf['csu_a']} vs {cnf['csu_b']}"
            )
    return "\n".join(lines)


def merge_overlapping_bundles(
    bundles: list[BundleView],
    conflict_lookup: dict[str, dict[str, Any]],
) -> list[BundleView]:
    """Merge bundles sharing any member CSU so G1 closure remains atomic and duplicate-free."""
    if not bundles:
        return []

    clusters: list[list[BundleView]] = []
    for b in bundles:
        matching_idxs: list[int] = []
        for idx, group in enumerate(clusters):
            group_ids = set().union(*(g.member_ids for g in group))
            if b.member_ids & group_ids:
                matching_idxs.append(idx)
        if not matching_idxs:
            clusters.append([b])
        else:
            merged_group = [b]
            for idx in reversed(matching_idxs):
                merged_group.extend(clusters.pop(idx))
            clusters.append(merged_group)

    merged_out: list[BundleView] = []
    for group in clusters:
        primary = max(group, key=lambda g: (g.pinned, g.score))
        members_by_id: dict[str, BundleMember] = {}
        edges_set: set[tuple[str, str, str, int]] = set()
        stubs_by_key: dict[tuple[str, str, str], GovernanceStub] = {}
        witnesses_by_id: dict[str, ConditionWitness] = {}
        conflict_ids: set[str] = set()
        all_member_ids: set[str] = set()

        for g in group:
            all_member_ids |= g.member_ids
            for m in g.members:
                members_by_id[m.csu_id] = m
            for e in g.edges:
                edges_set.add(e)
            for s in g.stubs:
                stubs_by_key[(s.governor_id, s.governored_id, s.rel)] = s
            for w in g.witnesses:
                witnesses_by_id[w.condition_id] = w
            conflict_ids.update(g.conflict_ids)

        bv = BundleView(
            root=primary.root,
            member_ids=all_member_ids,
            members=list(members_by_id.values()),
            edges=sorted(edges_set),
            stubs=list(stubs_by_key.values()),
            witnesses=list(witnesses_by_id.values()),
            conflict_ids=sorted(conflict_ids),
            pinned=any(g.pinned for g in group),
            score=max(g.score for g in group),
            tokens=0,
        )
        bv.tokens = max(1, count_tokens(render_bundle_text(bv, conflict_lookup)))
        merged_out.append(bv)
    return merged_out


def _pinned_seed_ids(
    store: MemoryStore,
    policy: PolicyEngine,
    *,
    role_name: str,
    purpose: str,
    patient_id: str,
    t: str,
    x: str,
) -> list[str]:
    """Pinned seeds: allergies, contraindications, and active open conflicts."""
    consents = policy.active_consents(store.conn, patient_id)
    where_sql, params = policy.compile_sql_filter(
        role_name, purpose, patient_id, consents, x
    )
    rows = store.conn.execute(
        f"SELECT csu_id, kind, slot FROM csu WHERE {where_sql} AND state != 'tombstoned' "
        "AND valid_from <= ? AND (valid_to IS NULL OR ? < valid_to) "
        "AND tx_from <= ? AND (tx_to IS NULL OR ? < tx_to)",
        tuple(params) + (t, t, x, x),
    ).fetchall()
    pinned: list[str] = []
    for r in rows:
        if r["kind"] == "contraindication" or (r["slot"] and "allergy" in r["slot"].lower()):
            pinned.append(r["csu_id"])

    open_cnfs = list_conflicts(store.conn, patient_id, status="open")
    entitled_set = {r["csu_id"] for r in rows}
    for c in open_cnfs:
        for cid in (c.get("csu_a"), c.get("csu_b")):
            if cid and cid in entitled_set:
                pinned.append(cid)
    return list(dict.fromkeys(pinned))


def _compute_full_history_tokens(
    store: MemoryStore,
    policy: PolicyEngine,
    role_name: str,
    purpose: str,
    patient_id: str,
    x: str,
) -> int:
    rows = policy.fetch_authorized_csus(
        store.conn,
        role_name,
        purpose,
        patient_id,
        x,
        extra_where="state != 'tombstoned'",
        verify_alignment=False,
    )
    total = 0
    for r, dec in rows:
        p = store.decode_csu(r)
        txt, _ = policy.redact_body(r, p, dec)
        total += count_tokens(f"{r['csu_id']} ({r['kind']}): {txt}")
    return total


def assemble(
    store: MemoryStore,
    policy: PolicyEngine,
    *,
    agent: str,
    role_name: str,
    purpose: str,
    patient_id: str,
    query: str,
    t: str,
    x: str,
    budget: int,
    embedder: Embedder | None = None,
    enable_closure: bool = True,
    max_bundle_nodes: int = 64,
    audit_action: bool = True,
) -> ContextResult:
    """7-step context assembly with G1 closure, hybrid ranking, stubs, witnesses, and elisions."""
    fts_hits = fts_search(
        store.conn,
        policy,
        role_name=role_name,
        purpose=purpose,
        patient_id=patient_id,
        query=query,
        t=t,
        x=x,
        k=40,
    )
    vec_hits = (
        embedder.search(
            store.conn,
            policy,
            role_name=role_name,
            purpose=purpose,
            patient_id=patient_id,
            query=query,
            t=t,
            x=x,
            k=40,
        )
        if embedder is not None
        else []
    )

    scores: dict[str, float] = {}
    for rank, (cid, raw_sc) in enumerate(fts_hits):
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rank + 10.0) + max(0.0, raw_sc) * 0.02
    for rank, (cid, cos_sc) in enumerate(vec_hits):
        scores[cid] = scores.get(cid, 0.0) + 0.85 / (rank + 10.0) + max(0.0, cos_sc) * 0.5

    # Include valid authorized fallback candidates sorted by recency if search returned few/no hits
    consents = policy.active_consents(store.conn, patient_id)
    where_sql, params = policy.compile_sql_filter(
        role_name, purpose, patient_id, consents, x
    )
    valid_rows = store.conn.execute(
        f"SELECT csu_id FROM csu WHERE {where_sql} AND state != 'tombstoned' "
        "AND valid_from <= ? AND (valid_to IS NULL OR ? < valid_to) "
        "AND tx_from <= ? AND (tx_to IS NULL OR ? < tx_to) "
        "ORDER BY valid_from DESC, tx_from DESC LIMIT 40",
        tuple(params) + (t, t, x, x),
    ).fetchall()
    for r in valid_rows:
        scores.setdefault(r["csu_id"], 0.01)

    pinned = _pinned_seed_ids(
        store, policy, role_name=role_name, purpose=purpose, patient_id=patient_id, t=t, x=x
    )
    pinned_set = set(pinned)
    ranked_seeds = [cid for cid, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)]
    ordered_seeds = list(dict.fromkeys(pinned + ranked_seeds))

    open_conflicts_all = list_conflicts(store.conn, patient_id, status="open")
    conflict_lookup = {c["conflict_id"]: c for c in open_conflicts_all}

    raw_bundles: list[BundleView] = []
    elided: list[ElisionMarker] = []

    for seed in ordered_seeds:
        if enable_closure:
            node_set = hard_bundle(store.conn, seed, t, x, max_nodes=max_bundle_nodes)
        else:
            node_set = {seed}
        if node_set is None:
            elided.append(
                ElisionMarker(
                    bundle_root=seed,
                    reason="oversized",
                    node_count=max_bundle_nodes + 1,
                    tokens=0,
                )
            )
            continue
        if not node_set:
            continue

        view = apply_policy_to_bundle(
            store,
            policy,
            role_name=role_name,
            purpose=purpose,
            patient_id=patient_id,
            root=seed,
            member_ids=node_set,
            t=t,
            x=x,
            pinned=(seed in pinned_set),
            score=scores.get(seed, 0.5 if seed in pinned_set else 0.01),
        )
        if view.withheld_for_sensitive_governor:
            elided.append(
                ElisionMarker(
                    bundle_root=seed,
                    reason="sensitive_withhold",
                    node_count=len(node_set),
                    tokens=0,
                )
            )
            continue
        if not view.denied_all:
            raw_bundles.append(view)

    merged = merge_overlapping_bundles(raw_bundles, conflict_lookup)
    merged.sort(key=lambda b: (0 if b.pinned else 1, -b.score / max(1, b.tokens), b.root))

    chosen: list[BundleView] = []
    used_tokens = 0
    for b in merged:
        if used_tokens + b.tokens <= budget:
            chosen.append(b)
            used_tokens += b.tokens
        else:
            elided.append(
                ElisionMarker(
                    bundle_root=b.root,
                    reason="budget",
                    node_count=len(b.members),
                    tokens=b.tokens,
                )
            )

    included_ids = sorted({m.csu_id for b in chosen for m in b.members})
    included_set = set(included_ids)

    all_stubs: dict[tuple[str, str, str], GovernanceStub] = {}
    all_witnesses: dict[str, ConditionWitness] = {}
    attached_conflict_ids: set[str] = set()
    for b in chosen:
        for s in b.stubs:
            all_stubs[(s.governor_id, s.governored_id, s.rel)] = s
        for w in b.witnesses:
            all_witnesses[w.condition_id] = w
        attached_conflict_ids.update(b.conflict_ids)

    for c in open_conflicts_all:
        if c.get("csu_a") in included_set or c.get("csu_b") in included_set:
            attached_conflict_ids.add(c["conflict_id"])
    attached_conflicts = [conflict_lookup[cid] for cid in sorted(attached_conflict_ids) if cid in conflict_lookup]

    rendered_parts = [render_bundle_text(b, conflict_lookup) for b in chosen]
    for el in elided:
        rendered_parts.append(
            f"[ELISION bundle={el.bundle_root} nodes={el.node_count} tokens={el.tokens} reason={el.reason}]"
        )
    rendered_text = "\n\n".join(rendered_parts) if rendered_parts else "[EMPTY_CONTEXT]"

    full_hist_tokens = _compute_full_history_tokens(
        store, policy, role_name, purpose, patient_id, x
    )

    manifest_payload = {
        "agent": agent,
        "role": role_name,
        "purpose": purpose,
        "patient_id": patient_id,
        "valid_time": t,
        "tx_time": x,
        "budget": budget,
        "used_tokens": used_tokens,
        "included_ids": included_ids,
        "bundle_roots": [b.root for b in chosen],
        "elided": [(e.bundle_root, e.reason) for e in elided],
        "conflicts": [c["conflict_id"] for c in attached_conflicts],
    }
    mhash = hashlib.sha256(canonical_json(manifest_payload).encode("utf-8")).hexdigest()

    manifest = ContextManifest(
        agent=agent,
        role=role_name,
        purpose=purpose,
        patient_id=patient_id,
        query=query,
        valid_time=t,
        tx_time=x,
        budget=budget,
        used_tokens=used_tokens,
        included_ids=included_ids,
        bundle_roots=[b.root for b in chosen],
        stubs=list(all_stubs.values()),
        witnesses=list(all_witnesses.values()),
        conflicts=attached_conflicts,
        elided=elided,
        manifest_hash=mhash,
        full_history_tokens=full_hist_tokens,
    )

    if enable_closure:
        chk = verify_closure(store.conn, policy, manifest)
        if not chk.passed:
            raise AssertionError(f"G1 invariant violated during assembly: {chk.violations}")

    if audit_action:
        with store.transaction() as db:
            audit_append(
                db,
                x,
                {
                    "agent": agent,
                    "role": role_name,
                    "purpose": purpose,
                    "op": "assemble",
                    "patient": patient_id,
                    "object_ids": included_ids,
                    "decision": "allow" if included_ids or not elided else "elided",
                    "rule_ids": ["G1-ASSEMBLE"],
                    "consent_id": None,
                    "reason": (
                        f"packed {len(chosen)} bundle(s), {used_tokens}/{budget} tokens, "
                        f"{len(elided)} elision(s), {len(all_stubs)} stub(s)"
                    ),
                    "manifest_hash": mhash,
                },
            )

    return ContextResult(text=rendered_text, manifest=manifest, bundles=chosen)
