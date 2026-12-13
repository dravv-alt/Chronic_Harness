"""Budget-aware context assembly guaranteeing G1 fact-with-governance closure (P1, P7)."""

from __future__ import annotations

import hashlib
from typing import Any

from .audit import audit_append
from .closure import apply_policy_to_bundle, hard_bundle, soft_expand, verify_closure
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
from .revision import temporal_slice_exists_sql
from .search.embed import Embedder
from .search.fts import extract_content_terms, fts_search
from .store import MemoryStore, canonical_json


def _compact_ts(ts: str) -> str:
    """Compact UTC ISO-8601 timestamps without losing non-midnight times."""
    if ts.endswith("T00:00:00Z") and len(ts) >= 10:
        return ts[:10]
    if ts.endswith("Z") and len(ts) >= 16:
        return ts[:16]
    return ts


def render_bundle_text(bundle: BundleView, conflict_lookup: dict[str, dict[str, Any]]) -> str:
    """Render one atomic bundle compactly while preserving provenance, safety flags, stubs, and conflicts."""
    if (
        len(bundle.members) == 1
        and not bundle.edges
        and not bundle.stubs
        and not bundle.witnesses
        and not bundle.conflict_ids
        and not bundle.pinned
    ):
        m = bundle.members[0]
        v_str = _compact_ts(m.valid_from)
        tx_str = _compact_ts(m.tx_from)
        meta: list[str] = [m.csu_id, v_str if tx_str == v_str else f"{v_str} k={tx_str}"]
        if m.state == "needs_review":
            meta.append("NEEDS_REVIEW")
        if m.effect == "redact":
            meta.append("REDACTED_DETAIL")
        return f"[{' '.join(meta)}] {m.body}"

    lines = [f"[B {bundle.root}{' PINNED' if bundle.pinned else ''}]"]
    order_members = sorted(
        bundle.members,
        key=lambda m: (0 if m.nuclearity == "N" else 1, m.valid_from, m.csu_id),
    )
    for m in order_members:
        v_str = _compact_ts(m.valid_from)
        tx_str = _compact_ts(m.tx_from)
        flags: list[str] = [m.kind, v_str if tx_str == v_str else f"v={v_str} k={tx_str}"]
        if m.state == "needs_review":
            flags.append("NEEDS_REVIEW")
        if m.effect == "redact":
            flags.append("REDACTED_DETAIL")
        lines.append(f"- {m.csu_id} ({', '.join(flags)}): {m.body}")

    for src, dst, rel, _ in sorted(bundle.edges):
        if any(m.csu_id == src for m in bundle.members) and any(m.csu_id == dst for m in bundle.members):
            lines.append(f"* EDGE {src} --[{rel}]--> {dst}")

    for s in bundle.stubs:
        lines.append(f"! {s.message}")

    for w in bundle.witnesses:
        lines.append(f"@ {w.summary}")

    for cid in bundle.conflict_ids:
        cnf = conflict_lookup.get(cid)
        if cnf:
            lines.append(
                f"!! OPEN_CONFLICT {cid} ({cnf['kind']}): {cnf['csu_a']} vs {cnf['csu_b']}"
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
        all_soft_ids: set[str] = set()

        for g in group:
            all_member_ids |= g.member_ids
            all_soft_ids |= getattr(g, "soft_member_ids", set())
            for m in g.members:
                members_by_id[m.csu_id] = m
            for e in g.edges:
                edges_set.add(e)
            for s in g.stubs:
                stubs_by_key[(s.governor_id, s.governored_id, s.rel)] = s
            for w in g.witnesses:
                witnesses_by_id[w.condition_id] = w
            conflict_ids.update(g.conflict_ids)

        core_ids = all_member_ids
        soft_ids = all_soft_ids - core_ids
        bv = BundleView(
            root=primary.root,
            member_ids=core_ids,
            members=list(members_by_id.values()),
            edges=sorted(edges_set),
            stubs=list(stubs_by_key.values()),
            witnesses=list(witnesses_by_id.values()),
            conflict_ids=sorted(conflict_ids),
            pinned=any(g.pinned for g in group),
            score=max(g.score for g in group),
            tokens=0,
            soft_member_ids=soft_ids,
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
    candidate_ids: set[str] | None = None,
    has_query_evidence: bool = True,
    query_terms: set[str] | None = None,
) -> list[str]:
    """Pinned seeds with P0-P3 scoping: P0 safety, P1/P2 relevant conflicts, P3 unrelated deferred."""
    consents = policy.active_consents(store.conn, patient_id)
    where_sql, params = policy.compile_sql_filter(
        role_name, purpose, patient_id, consents, x, table_alias="c"
    )
    rows = store.conn.execute(
        f"SELECT c.csu_id, c.kind, c.slot, COALESCE(c.lineage_id, c.csu_id) AS lineage_id "
        f"FROM csu c WHERE {where_sql} AND c.state != 'tombstoned' "
        f"AND {temporal_slice_exists_sql('c')}",
        tuple(params) + (t, t, x, x),
    ).fetchall()
    cand_set = set(candidate_ids or set())
    row_by_id = {r["csu_id"]: r for r in rows}
    entitled_set = set(row_by_id.keys())

    # P0: mandatory authorized contraindications and allergy rules when query engages patient records
    p0_seeds: list[str] = []
    if has_query_evidence:
        for r in rows:
            if r["kind"] == "contraindication" or (r["slot"] and "allergy" in r["slot"].lower()):
                p0_seeds.append(r["csu_id"])
    elif query_terms:
        for r in rows:
            if r["kind"] == "contraindication" or (r["slot"] and "allergy" in r["slot"].lower()):
                slot_toks = set(extract_content_terms(r["slot"] or ""))
                if slot_toks & query_terms:
                    p0_seeds.append(r["csu_id"])
    p0_set = set(p0_seeds)

    # P1/P2 candidate scope: candidates + their slots, lineages, and 1-hop valid hard neighbors
    cand_slots = {
        row_by_id[cid]["slot"]
        for cid in cand_set
        if cid in row_by_id and row_by_id[cid]["slot"]
    }
    cand_lineages = {
        row_by_id[cid]["lineage_id"]
        for cid in cand_set
        if cid in row_by_id
    }
    neighbor_ids: set[str] = set()
    if cand_set:
        ph = ",".join("?" for _ in cand_set)
        edge_rows = store.conn.execute(
            f"SELECT src, dst FROM edge WHERE hard=1 AND tx_from <= ? AND (tx_to IS NULL OR ? < tx_to) "
            f"AND (src IN ({ph}) OR dst IN ({ph}))",
            (x, x) + tuple(cand_set) + tuple(cand_set),
        ).fetchall()
        for er in edge_rows:
            neighbor_ids.add(er["src"])
            neighbor_ids.add(er["dst"])

    def _in_relevant_scope(cid: str) -> bool:
        if cid in cand_set or cid in neighbor_ids:
            return True
        r = row_by_id.get(cid)
        if r is None:
            return False
        if r["slot"] and r["slot"] in cand_slots:
            return True
        if r["lineage_id"] in cand_lineages:
            return True
        return False

    open_cnfs = list_conflicts(store.conn, patient_id, status="open")
    p0_cnfs: list[str] = []
    p1_p2_cnfs: list[str] = []
    for c in open_cnfs:
        touch = [cid for cid in (c.get("csu_a"), c.get("csu_b")) if cid and cid in entitled_set]
        if not touch:
            continue
        if any(cid in p0_set for cid in touch):
            p0_cnfs.extend(touch)
        elif any(_in_relevant_scope(cid) for cid in touch):
            p1_p2_cnfs.extend(touch)
        # P3: unrelated open conflicts are NOT auto-pinned ahead of query relevance

    return list(dict.fromkeys(p0_seeds + p0_cnfs + p1_p2_cnfs))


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


def _reserve_required_bundles(
    candidates: list[BundleView], chosen: list[BundleView], slots: list[str], budget: int,
) -> list[BundleView]:
    """Find a least-cost complete cover of explicit slots using whole governed bundles."""
    required = frozenset(slots)
    if not 2 <= len(required) <= 8:
        return []

    def support(bundle: BundleView) -> list[tuple[str, str]]:
        if bundle.stubs or bundle.conflict_ids or any(w.predicate_triggered is None for w in bundle.witnesses):
            return []
        return [
            (m.slot, value) for m in bundle.members
            if m.slot is not None and m.slot in required and m.effect == "allow" and m.state == "active"
            and isinstance(value := m.payload.get("normalized_value"), str) and value.strip()
        ]

    candidate_support = [(bundle, support(bundle)) for bundle in candidates]
    chosen_support = [item for bundle in chosen for item in support(bundle)]
    values: dict[str, set[str]] = {}
    for slot, value in chosen_support + [item for _, supported in candidate_support for item in supported]:
        values.setdefault(slot, set()).add(value)
    if any(len(values.get(slot, ())) != 1 for slot in required):
        return []

    covered = frozenset(slot for slot, _ in chosen_support)
    if covered == required:
        return []
    best: dict[frozenset[str], tuple[int, list[BundleView]]] = {covered: (0, [])}
    for bundle, supported in candidate_support:
        adds = {slot for slot, _ in supported}
        if not adds:
            continue
        for seen, (cost, selected) in list(best.items()):
            combined = seen.union(adds)
            total = cost + bundle.tokens
            if combined != seen and total <= budget and (combined not in best or total < best[combined][0]):
                best[combined] = (total, [*selected, bundle])
    return best[required][1] if required in best else []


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
    include_full_history: bool = False,
    enable_soft_expansion: bool = True,
    enable_nuclearity_shedding: bool = True,
    redundancy_policy: str = "linear",
    candidate_limit: int | None = 40,
    requested_slots: list[str] | None = None,
) -> ContextResult:
    """7-step context assembly with G1 closure, hybrid ranking, stubs, witnesses, and elisions."""
    if redundancy_policy not in {"linear", "none", "duplicates", "duplicates_with_coverage"}:
        raise ValueError(f"Unknown redundancy policy: {redundancy_policy}")
    if candidate_limit is None and embedder is not None:
        raise ValueError("Unbounded candidates are supported for lexical retrieval only")
    fts_hits = fts_search(
        store.conn,
        policy,
        role_name=role_name,
        purpose=purpose,
        patient_id=patient_id,
        query=query,
        t=t,
        x=x,
        k=candidate_limit if candidate_limit is not None else -1,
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
            k=candidate_limit if candidate_limit is not None else 40,
        )
        if embedder is not None
        else []
    )

    fts_set = {cid for cid, _ in fts_hits}
    active_backend = getattr(embedder, "active_backend", "hashed") if embedder is not None else "hashed"
    vec_floor = 0.24 if active_backend != "hashed" else 0.28

    # A condition whose governed records are all superseded at this snapshot
    # is weak semantic evidence. Keep direct lexical hits and hard closure intact.
    vector_only = [cid for cid, score in vec_hits if cid not in fts_set and score >= vec_floor]
    detached_conditions: set[str] = set()
    if vector_only:
        placeholders = ",".join("?" for _ in vector_only)
        detached_conditions = {
            row["csu_id"]
            for row in store.conn.execute(
                f"SELECT c.csu_id FROM csu c WHERE c.kind = 'condition' "
                f"AND c.csu_id IN ({placeholders}) AND EXISTS ("
                "SELECT 1 FROM edge e JOIN csu d ON d.csu_id = e.dst "
                "WHERE e.src = c.csu_id AND e.rel = 'CONDITION_ON' AND d.tx_to <= ? "
                "AND e.hard = 1 AND e.tx_from <= ? AND (e.tx_to IS NULL OR ? < e.tx_to)"
                ") AND NOT EXISTS ("
                "SELECT 1 FROM edge e JOIN csu d ON d.csu_id = e.dst "
                "WHERE e.src = c.csu_id AND e.rel = 'CONDITION_ON' AND e.hard = 1 "
                "AND e.tx_from <= ? AND (e.tx_to IS NULL OR ? < e.tx_to) "
                f"AND {temporal_slice_exists_sql('d')})",
                (*vector_only, x, x, x, x, x, t, t, x, x),
            )
        }

    scores: dict[str, float] = {}
    for rank, (cid, raw_sc) in enumerate(fts_hits):
        scores[cid] = scores.get(cid, 0.0) + 1.25 / (rank + 20.0) + min(1.0, max(0.0, raw_sc) / 20.0) * 0.15
    for rank, (cid, cos_sc) in enumerate(vec_hits):
        if cid in detached_conditions:
            continue
        if cid not in fts_set and cos_sc < vec_floor:
            continue
        scores[cid] = scores.get(cid, 0.0) + 1.00 / (rank + 20.0) + max(0.0, cos_sc) * 0.25

    q_terms = set(extract_content_terms(query))
    pinned = _pinned_seed_ids(
        store,
        policy,
        role_name=role_name,
        purpose=purpose,
        patient_id=patient_id,
        t=t,
        x=x,
        candidate_ids=set(scores.keys()),
        has_query_evidence=bool(scores),
        query_terms=q_terms,
    )
    pinned_set = set(pinned)
    ranked_seeds = [cid for cid, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)]
    ordered_seeds = list(dict.fromkeys(pinned + ranked_seeds))

    open_conflicts_all = list_conflicts(store.conn, patient_id, status="open")
    conflict_lookup = {c["conflict_id"]: c for c in open_conflicts_all}

    raw_bundles: list[BundleView] = []
    elided: list[ElisionMarker] = []

    for seed in ordered_seeds:
        soft_ids: set[str] = set()
        soft_edges: list[tuple[str, str, str, int]] = []
        if enable_closure:
            node_set = hard_bundle(store.conn, seed, t, x, max_nodes=max_bundle_nodes)
            if node_set and enable_soft_expansion:
                soft_ids, soft_edges = soft_expand(store.conn, node_set, t, x, max_extra=4)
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
            soft_member_ids=soft_ids,
            soft_edges=soft_edges,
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

    if enable_closure:
        merged = merge_overlapping_bundles(raw_bundles, conflict_lookup)
    else:
        # Each seed contributes a disjoint singleton in flat retrieval.
        merged = raw_bundles
        for bundle in merged:
            bundle.tokens = max(1, count_tokens(render_bundle_text(bundle, conflict_lookup)))
    pinned_bundles = sorted(
        (b for b in merged if b.pinned),
        key=lambda b: (-b.score, b.tokens, b.root),
    )
    unpinned_pool = sorted(
        (b for b in merged if not b.pinned),
        key=lambda b: (-b.score, b.tokens, b.root),
    )

    chosen: list[BundleView] = []
    used_tokens = 0
    chosen_term_sets: list[set[str]] = []
    covered_q_terms: set[str] = set()

    def _bundle_terms(b: BundleView) -> set[str]:
        return set(extract_content_terms(" ".join(m.body for m in b.members)))

    def _fit_with_shedding(b: BundleView, remaining_budget: int) -> BundleView | None:
        if b.tokens <= remaining_budget:
            return b
        if not enable_nuclearity_shedding:
            return None
        sheddable = sorted(
            (m for m in b.members if m.csu_id in b.soft_member_ids and m.nuclearity == "S"),
            key=lambda m: (-count_tokens(m.body), m.csu_id),
        )
        if not sheddable:
            return None
        kept_members = list(b.members)
        for drop_m in sheddable:
            kept_members = [m for m in kept_members if m.csu_id != drop_m.csu_id]
            kept_ids = {m.csu_id for m in kept_members}
            cand = BundleView(
                root=b.root,
                member_ids=b.member_ids,
                members=kept_members,
                edges=[e for e in b.edges if e[0] in kept_ids and e[1] in kept_ids],
                stubs=b.stubs,
                witnesses=b.witnesses,
                conflict_ids=b.conflict_ids,
                pinned=b.pinned,
                score=b.score,
                tokens=0,
                soft_member_ids={cid for cid in b.soft_member_ids if cid in kept_ids},
            )
            cand.tokens = max(1, count_tokens(render_bundle_text(cand, conflict_lookup)))
            if cand.tokens <= remaining_budget:
                return cand
        return None

    pinned_bundle_elided = False
    for b in pinned_bundles:
        if b.member_ids <= {m.csu_id for ch in chosen for m in ch.members}:
            continue
        fitted = _fit_with_shedding(b, budget - used_tokens)
        if fitted is not None:
            chosen.append(fitted)
            used_tokens += fitted.tokens
            bt = _bundle_terms(fitted)
            if bt:
                chosen_term_sets.append(bt)
                covered_q_terms |= (bt & q_terms)
        else:
            pinned_bundle_elided = True
            elided.append(
                ElisionMarker(
                    bundle_root=b.root,
                    reason="budget",
                    node_count=len(b.members),
                    tokens=b.tokens,
                )
            )

    reserved = []
    if requested_slots and not pinned_bundle_elided:
        reserved = _reserve_required_bundles(unpinned_pool, chosen, requested_slots, budget - used_tokens)
    for bundle in reserved:
        chosen.append(bundle)
        used_tokens += bundle.tokens
        terms = _bundle_terms(bundle)
        if terms:
            chosen_term_sets.append(terms)
            covered_q_terms |= (terms & q_terms)
    reserved_roots = {bundle.root for bundle in reserved}
    remaining = [bundle for bundle in unpinned_pool if bundle.root not in reserved_roots]
    if redundancy_policy == "none":
        remaining.reverse()
    unpinned_terms = (
        {} if redundancy_policy == "none" else {id(b): _bundle_terms(b) for b in remaining}
    )
    while remaining:
        best_idx = -1
        best_key: tuple[float, int, str] | None = None
        for idx, b in enumerate(remaining if redundancy_policy != "none" else ()):
            bt = unpinned_terms[id(b)]
            max_sim = max(
                (len(bt & cs) / len(bt | cs) for cs in chosen_term_sets if (bt or cs)),
                default=0.0,
            )
            novel_q = (
                len((bt & q_terms) - covered_q_terms) / len(q_terms)
                if q_terms
                else 0.0
            )
            if redundancy_policy == "linear":
                eff = b.score * (1.0 - 0.65 * max_sim) + 0.05 * novel_q
            else:
                redundancy = max_sim if max_sim >= 0.5 else 0.0
                eff = b.score * (1.0 - 0.65 * redundancy)
                if redundancy_policy == "duplicates_with_coverage":
                    eff += 0.05 * novel_q
            cand_key = (-eff, b.tokens, b.root)
            if best_key is None or cand_key < best_key:
                best_key = cand_key
                best_idx = idx

        b = remaining.pop(best_idx)
        if b.member_ids <= {m.csu_id for ch in chosen for m in ch.members}:
            continue
        fitted = _fit_with_shedding(b, budget - used_tokens)
        if fitted is not None:
            chosen.append(fitted)
            used_tokens += fitted.tokens
            bt = _bundle_terms(fitted)
            if bt:
                chosen_term_sets.append(bt)
                covered_q_terms |= (bt & q_terms)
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

    full_hist_tokens = (
        _compute_full_history_tokens(store, policy, role_name, purpose, patient_id, x)
        if include_full_history
        else 0
    )

    if chosen:
        res_status = "ok"
    elif any(e.reason == "sensitive_withhold" for e in elided):
        res_status = "withheld"
    elif any(e.reason in ("budget", "oversized") for e in elided):
        res_status = "insufficient_budget"
    else:
        res_status = "no_relevant_evidence"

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
        status=res_status,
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
