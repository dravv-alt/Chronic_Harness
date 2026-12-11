"""Phase 6 defect-first verification tests for eRST soft-edge expansion, nuclearity shedding, and fair comparators."""

from __future__ import annotations

import pytest

from carememory.closure import hard_bundle, verify_closure
from carememory.gateway import MemoryGateway


def _build_discourse_fixture(gw: MemoryGateway) -> dict[str, str]:
    pid = "pt-disc-1"
    ord_res = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="order",
        body="Continue lisinopril 10 mg daily for albuminuria protection.",
        slot="med:lisinopril:status",
        sensitivity="general",
        nuclearity="N",
        valid_from="2025-01-02T00:00:00Z",
        tx_from="2025-01-02T00:00:00Z",
    )
    ord_id = ord_res["csu_id"]

    cond_res = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="condition",
        body="Hold lisinopril if potassium exceeds 5.5 mEq/L.",
        slot="cond:potassium:lisinopril",
        sensitivity="general",
        nuclearity="S",
        valid_from="2025-01-02T00:00:00Z",
        tx_from="2025-01-02T00:00:00Z",
        edges_out=[(ord_id, "CONDITION_ON")],
    )
    cond_id = cond_res["csu_id"]

    soft_bg_res = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body="Background outpatient rationale: microalbuminuria progression noted after marathon dehydration last autumn.",
        slot="obs:bg:microalbuminuria",
        sensitivity="general",
        nuclearity="S",
        valid_from="2025-01-02T00:00:00Z",
        tx_from="2025-01-02T00:00:00Z",
        edges_out=[(ord_id, "ELABORATES")],
    )
    soft_bg_id = soft_bg_res["csu_id"]

    soft_sens_res = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body="Psychiatric anxiety trauma disclosure panic-token-soft-secret causing intermittent adherence hesitation.",
        slot="obs:psych:soft-secret",
        sensitivity="mental_health",
        nuclearity="S",
        valid_from="2025-01-02T00:00:00Z",
        tx_from="2025-01-02T00:00:00Z",
        edges_out=[(ord_id, "CAUSE")],
    )
    soft_sens_id = soft_sens_res["csu_id"]

    soft_del_res = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body="Retracted travel clinic note soft-erased-secret prior to kidney biopsy.",
        slot="obs:bg:deleted-soft",
        sensitivity="general",
        nuclearity="S",
        valid_from="2025-01-02T00:00:00Z",
        tx_from="2025-01-02T00:00:00Z",
        edges_out=[(ord_id, "BACKGROUND")],
    )
    soft_del_id = soft_del_res["csu_id"]

    gw.request_delete(
        agent="clin-1",
        role_name="clinician",
        purpose="deletion",
        patient_id=pid,
        target_csu_id=soft_del_id,
        reason="patient_erasure",
        tx_now="2025-01-04T00:00:00Z",
    )
    return {
        "patient_id": pid,
        "ord_id": ord_id,
        "cond_id": cond_id,
        "soft_bg_id": soft_bg_id,
        "soft_sens_id": soft_sens_id,
        "soft_del_id": soft_del_id,
    }


def test_soft_expand_attaches_permitted_elaborations_and_omits_denied_or_deleted() -> None:
    gw = MemoryGateway(db_path=":memory:", embed_backend="hash")
    ids = _build_discourse_fixture(gw)
    pid = ids["patient_id"]

    # Control: HARD_RELS only (enable_soft_expansion=False) omits optional soft satellites
    ctrl = gw.assemble(
        agent="mon-1",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id=pid,
        query="lisinopril potassium safety",
        t="2025-01-10T00:00:00Z",
        x="2025-01-10T00:00:00Z",
        budget=800,
        enable_soft_expansion=False,
    )
    assert ids["ord_id"] in ctrl.manifest.included_ids
    assert ids["cond_id"] in ctrl.manifest.included_ids
    assert ids["soft_bg_id"] not in ctrl.manifest.included_ids
    assert ids["soft_sens_id"] not in ctrl.manifest.included_ids
    assert ids["soft_del_id"] not in ctrl.manifest.included_ids

    # Treatment: soft expansion brings permitted soft_bg without poisoning parent nucleus or leaking restricted/deleted soft nodes
    exp = gw.assemble(
        agent="mon-1",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id=pid,
        query="lisinopril potassium safety",
        t="2025-01-10T00:00:00Z",
        x="2025-01-10T00:00:00Z",
        budget=800,
        enable_soft_expansion=True,
    )
    assert ids["ord_id"] in exp.manifest.included_ids
    assert ids["cond_id"] in exp.manifest.included_ids
    assert ids["soft_bg_id"] in exp.manifest.included_ids
    assert ids["soft_sens_id"] not in exp.manifest.included_ids
    assert ids["soft_del_id"] not in exp.manifest.included_ids
    assert "panic-token-soft-secret" not in exp.text
    assert "soft-erased-secret" not in exp.text
    # Unauthorized/deleted optional SOFT_RELS satellites must NOT generate GovernanceStub or withhold parent nucleus
    assert exp.manifest.stubs == []
    assert verify_closure(gw.store.conn, gw.policy, exp.manifest).passed is True


def test_nuclearity_shedding_preserves_nucleus_and_hard_constraints_under_tight_budget() -> None:
    gw = MemoryGateway(db_path=":memory:", embed_backend="hash")
    pid = "pt-nuc-1"
    ord_id = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="order",
        body="Continue metformin 500 mg twice daily with meals.",
        slot="med:metformin:status",
        nuclearity="N",
        valid_from="2025-01-02T00:00:00Z",
        tx_from="2025-01-02T00:00:00Z",
    )["csu_id"]
    cond_id = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="condition",
        body="Hold metformin if eGFR < 30 mL/min.",
        slot="cond:egfr:metformin",
        nuclearity="S",
        valid_from="2025-01-02T00:00:00Z",
        tx_from="2025-01-02T00:00:00Z",
        edges_out=[(ord_id, "CONDITION_ON")],
    )["csu_id"]
    long_narrative = " ".join(
        [
            "Multidisciplinary longitudinal conference elaboration discussing dietitian counseling logs, "
            "family scheduling barriers, pharmacy delivery delays, and exercise intolerance history."
        ]
        * 5
    )
    soft_id = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body=long_narrative,
        slot="obs:bg:long-narrative",
        nuclearity="S",
        valid_from="2025-01-02T00:00:00Z",
        tx_from="2025-01-02T00:00:00Z",
        edges_out=[(ord_id, "ELABORATES")],
    )["csu_id"]

    # Measure core-only rendered size first so tight_budget strictly fits core (ord + cond) without long_narrative
    core_only = gw.assemble(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        query="metformin eGFR hold rule",
        t="2025-01-10T00:00:00Z",
        x="2025-01-10T00:00:00Z",
        budget=500,
        enable_soft_expansion=False,
    )
    full_with_soft = gw.assemble(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        query="metformin eGFR hold rule",
        t="2025-01-10T00:00:00Z",
        x="2025-01-10T00:00:00Z",
        budget=1200,
        enable_soft_expansion=True,
    )
    assert soft_id in full_with_soft.manifest.included_ids
    tight_budget = core_only.manifest.used_tokens + 10
    assert full_with_soft.manifest.used_tokens > tight_budget

    # Without nuclearity shedding, soft-expanded oversized bundle cannot shed satellite -> budget elided
    no_shed = gw.assemble(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        query="metformin eGFR hold rule",
        t="2025-01-10T00:00:00Z",
        x="2025-01-10T00:00:00Z",
        budget=tight_budget,
        enable_soft_expansion=True,
        enable_nuclearity_shedding=False,
    )
    assert ord_id not in no_shed.manifest.included_ids

    # With nuclearity shedding enabled, optional soft satellite sheds first while nucleus + hard constraint survive intact
    shed = gw.assemble(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        query="metformin eGFR hold rule",
        t="2025-01-10T00:00:00Z",
        x="2025-01-10T00:00:00Z",
        budget=tight_budget,
        enable_soft_expansion=True,
        enable_nuclearity_shedding=True,
    )
    assert ord_id in shed.manifest.included_ids
    assert cond_id in shed.manifest.included_ids
    assert soft_id not in shed.manifest.included_ids
    assert shed.manifest.used_tokens <= tight_budget
    assert verify_closure(gw.store.conn, gw.policy, shed.manifest).passed is True


def test_b3_csu_slice_parity_and_b4_b5_comparators() -> None:
    from carememory.eval.baselines import (
        run_b3_filtered_recency_rag,
        run_b4_temporal_sql,
        run_b5_hybrid_rrf,
    )

    gw = MemoryGateway(db_path=":memory:", embed_backend="hash")
    pid = "pt-cmp-1"
    v1_id = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="order",
        body="Continue warfarin 5 mg daily until INR target review.",
        slot="med:warfarin:status",
        valid_from="2025-01-01T00:00:00Z",
        tx_from="2025-01-01T00:00:00Z",
    )["csu_id"]
    cond_id = gw.observe(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="condition",
        body="Hold warfarin if INR exceeds 3.5.",
        slot="cond:inr:warfarin",
        valid_from="2025-01-01T00:00:00Z",
        tx_from="2025-01-01T00:00:00Z",
        edges_out=[(v1_id, "CONDITION_ON")],
    )["csu_id"]
    # Late-arriving correction at x=Day20 stating v1 stopped applying at t=Day8
    gw.propose_revision(
        agent="clin-1",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        supersedes_id=v1_id,
        kind="order",
        body="Discontinued warfarin due to resolved DVT course.",
        slot="med:warfarin:status",
        valid_from="2025-01-08T00:00:00Z",
        tx_from="2025-01-20T00:00:00Z",
        temporal_rel="SUPERSEDES",
    )

    # At t=Day10, x=Day15 (before Day20 late correction arrived), B3 via csu_slice MUST still believe v1 applies!
    b3_before = run_b3_filtered_recency_rag(
        gw.store,
        gw.embedder,
        gw.policy,
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        query="warfarin INR",
        t="2025-01-10T00:00:00Z",
        x="2025-01-15T00:00:00Z",
        budget=500,
    )
    assert v1_id in b3_before.returned_ids

    # At t=Day10, x=Day25 (after Day20 correction), v1 is no longer valid -> B4 temporal SQL includes v2 + excludes v1
    b4_after = run_b4_temporal_sql(
        gw.store,
        gw.policy,
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        query="warfarin INR",
        t="2025-01-10T00:00:00Z",
        x="2025-01-25T00:00:00Z",
        budget=500,
    )
    assert v1_id not in b4_after.returned_ids
    assert b4_after.tokens <= 500
    assert cond_id in b4_after.returned_ids or "Discontinued warfarin" in b4_after.text

    # B5 fair hybrid RRF + MMR (no graph closure edges) executes cleanly at (t, x)
    b5 = run_b5_hybrid_rrf(
        gw.store,
        gw.embedder,
        gw.policy,
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        query="warfarin INR",
        t="2025-01-10T00:00:00Z",
        x="2025-01-15T00:00:00Z",
        budget=500,
    )
    assert v1_id in b5.returned_ids
    assert b5.tokens <= 500
