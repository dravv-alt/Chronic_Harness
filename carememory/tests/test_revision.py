"""P2/P4 tests: bitemporal queries, edge inheritance, cascade needs_review, collisions, stale basis."""

from __future__ import annotations

import pytest

from carememory.gateway import MemoryGateway
from carememory.models import AUTHORITY_CLINICIAN, AUTHORITY_PATIENT, day_to_iso


def test_bitemporal_queries_edge_inheritance_and_cascade() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    d02 = day_to_iso(2)
    d20 = day_to_iso(20)
    d25 = day_to_iso(25)

    # Initial working diagnosis + order conditioned on it
    gw.observe(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id="SYN-REV",
        kind="diagnosis",
        body="Working diagnosis: Stage 2 CKD",
        slot="dx:primary:ckd_stage",
        valid_from=d02,
        tx_from=d02,
        authority=AUTHORITY_CLINICIAN,
        csu_id="dx-old",
    )
    gw.observe(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id="SYN-REV",
        kind="order",
        body="Follow-up: check potassium every 6 months",
        slot="plan:k:freq",
        valid_from=d02,
        tx_from=d02,
        authority=AUTHORITY_CLINICIAN,
        edges_in=[("dx-old", "BASED_ON")],
        csu_id="ord-dep",
    )

    # Backdated revision on tx Day 25 effective clinical Day 20
    rev = gw.propose_revision(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id="SYN-REV",
        supersedes_id="dx-old",
        kind="diagnosis",
        body="Confirmed diagnosis: Stage 3b diabetic nephropathy",
        slot="dx:primary:ckd_stage",
        valid_from=d20,
        tx_from=d25,
        authority=AUTHORITY_CLINICIAN,
        csu_id="dx-new",
    )
    assert ("dx-new", "ord-dep", "BASED_ON") in rev["inherited_edges"]
    assert "ord-dep" in rev["cascade_needs_review"]

    cur = gw.current_belief(
        agent="ds", role_name="decision_support", purpose="care_planning", patient_id="SYN-REV", now_tx=day_to_iso(30)
    )
    cur_map = {r["csu_id"]: r for r in cur}
    assert "dx-new" in cur_map
    assert "dx-old" not in cur_map
    assert cur_map["ord-dep"]["state"] == "needs_review"

    # What was clinically true at Day 10? -> Stage 2 working diagnosis
    true_d10 = {r["csu_id"] for r in gw.true_at(agent="ds", role_name="decision_support", purpose="care_planning", patient_id="SYN-REV", t=day_to_iso(10), now_tx=day_to_iso(30))}
    assert "dx-old" in true_d10 and "dx-new" not in true_d10

    # What was clinically true at Day 22? -> Stage 3b confirmed diagnosis
    true_d22 = {r["csu_id"] for r in gw.true_at(agent="ds", role_name="decision_support", purpose="care_planning", patient_id="SYN-REV", t=day_to_iso(22), now_tx=day_to_iso(30))}
    assert "dx-new" in true_d22 and "dx-old" not in true_d22

    # What did we believe on Day 21 BEFORE Day 25 correction? -> STILL dx-old!
    bel_d21 = {r["csu_id"] for r in gw.believed_at(agent="ds", role_name="decision_support", purpose="care_planning", patient_id="SYN-REV", tau=day_to_iso(21))}
    assert "dx-old" in bel_d21 and "dx-new" not in bel_d21

    # Optimistic concurrency check: writing based on dx-old returns STALE_BASIS naming dx-new
    stale_res = gw.observe(
        agent="mon",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id="SYN-REV",
        kind="observation",
        body="Checked routine stable Stage 2 status",
        valid_from=day_to_iso(26),
        tx_from=day_to_iso(26),
        basis_ids=["dx-old"],
    )
    assert stale_res["status"] == "STALE_BASIS"
    assert stale_res["superseding_ids"] == ["dx-new"]
    gw.close()


def test_authority_collision_and_conflict_resolution() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="medication_review",
        patient_id="SYN-CNF",
        kind="medication",
        body="Allopurinol 100 mg daily prescribed",
        slot="med:allopurinol:status",
        valid_from=day_to_iso(1),
        tx_from=day_to_iso(1),
        authority=AUTHORITY_CLINICIAN,
        payload_extra={"normalized_value": "active_100mg"},
        csu_id="clin-med",
    )
    # Patient claim (authority=1) contradicts clinician (authority=3) -> claim_discrepancy, no overwrite
    claim_res = gw.observe(
        agent="triage",
        role_name="triage",
        purpose="intake",
        patient_id="SYN-CNF",
        kind="claim",
        body="Patient claims stopping allopurinol permanently",
        slot="med:allopurinol:status",
        valid_from=day_to_iso(5),
        tx_from=day_to_iso(5),
        authority=AUTHORITY_PATIENT,
        payload_extra={"normalized_value": "stopped_by_patient"},
        csu_id="pat-claim",
    )
    assert claim_res["conflicts_opened"]
    cur_ids = {r["csu_id"] for r in gw.current_belief(agent="clin", role_name="clinician", purpose="medication_review", patient_id="SYN-CNF", now_tx=day_to_iso(6))}
    assert "clin-med" in cur_ids

    cnf_id = claim_res["conflicts_opened"][0]
    with pytest.raises(PermissionError):
        gw.resolve_conflict(
            agent="triage",
            role_name="triage",
            purpose="intake",
            patient_id="SYN-CNF",
            conflict_id=cnf_id,
            resolution_csu_id="clin-med",
            tx_now=day_to_iso(7),
        )

    resolved = gw.resolve_conflict(
        agent="clin",
        role_name="clinician",
        purpose="resolution",
        patient_id="SYN-CNF",
        conflict_id=cnf_id,
        resolution_csu_id="clin-med",
        tx_now=day_to_iso(7),
    )
    assert resolved["status"] == "resolved"
    gw.close()
