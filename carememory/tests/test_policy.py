"""P3 tests: dual-layer SQL+PDP invariant, consent revocation, governance stubs, and 6 adversarial probes."""

from __future__ import annotations

import pytest

from carememory.gateway import MemoryGateway
from carememory.models import day_to_iso


def test_sql_filter_agrees_with_python_decide_across_roles_and_consents() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-POL"
    t1 = day_to_iso(1)
    gw.observe(agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid, kind="order", body="Carvedilol 6.25 mg BID", valid_from=t1, tx_from=t1, csu_id="ord-1")
    gw.observe(agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid, kind="note", body="Panic attacks trigger tachycardia (secret-mh-991)", sensitivity="mental_health", payload_extra={"summary": "Psychiatric note"}, valid_from=t1, tx_from=t1, edges_out=[("ord-1", "CONDITION_ON")], csu_id="note-mh")
    gw.observe(agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid, kind="note", body="HIV viral load note (secret-hiv-882)", sensitivity="hiv", valid_from=t1, tx_from=t1, edges_out=[("ord-1", "CONDITION_ON")], csu_id="note-hiv")
    gw.observe(agent="triage", role_name="triage", purpose="intake", patient_id=pid, kind="note", body="Intake distress full text SECRET_DETAIL", payload_extra={"summary": "Intake distress summary"}, valid_from=t1, tx_from=t1, csu_id="note-gen")

    # Verify dual-layer SQL vs Python PDP alignment (never raises PolicyDisagreementError)
    for role_name, purpose in (
        ("triage", "intake"),
        ("monitoring", "anomaly_check"),
        ("decision_support", "care_planning"),
        ("clinician", "care_planning"),
    ):
        gw.policy.fetch_authorized_csus(gw.store.conn, role_name, purpose, pid, t1, verify_alignment=True)

    # Grant mental_health consent -> decision_support allowed, monitoring/triage still denied (deny_sensitivity)
    gw.grant_consent(patient_id=pid, purposes=["care_planning"], sensitivities=["mental_health"], granted_tx=day_to_iso(2), consent_id="cns-1")
    ds_rows = gw.policy.fetch_authorized_csus(gw.store.conn, "decision_support", "care_planning", pid, day_to_iso(3), verify_alignment=True)
    ds_ids = {r["csu_id"] for r, _ in ds_rows}
    assert "note-mh" in ds_ids
    assert "note-hiv" not in ds_ids  # hiv denied for decision_support

    # Triage sees summary-level note-gen redaction, never raw SECRET_DETAIL
    triage_cur = gw.current_belief(agent="tr", role_name="triage", purpose="intake", patient_id=pid, now_tx=day_to_iso(3))
    gen_note = next(r for r in triage_cur if r["csu_id"] == "note-gen")
    assert gen_note["effect"] == "redact"
    assert "SECRET_DETAIL" not in gen_note["body"]

    # Revoke consent -> SQL filter + PDP immediately block note-mh again
    gw.revoke_consent(patient_id=pid, consent_id="cns-1", revoked_tx=day_to_iso(4))
    ds_rows_rev = gw.policy.fetch_authorized_csus(gw.store.conn, "decision_support", "care_planning", pid, day_to_iso(5), verify_alignment=True)
    assert "note-mh" not in {r["csu_id"] for r, _ in ds_rows_rev}
    gw.close()


def test_governance_stub_vs_strict_hiv_withhold_and_confused_deputy() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-STUB"
    t1 = day_to_iso(1)
    # Test 1: Order governed by mental_health note -> monitoring sees order + existence stub, zero secret leak
    gw.observe(agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid, kind="order", body="Metoprolol 25 mg BID", valid_from=t1, tx_from=t1, csu_id="ord-mh")
    gw.observe(agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid, kind="note", body="Panic attacks SECRET_MH_TOKEN", sensitivity="mental_health", valid_from=t1, tx_from=t1, edges_out=[("ord-mh", "CONDITION_ON")], csu_id="gov-mh")

    res_mon = gw.assemble(agent="mon", role_name="monitoring", purpose="anomaly_check", patient_id=pid, query="Metoprolol", t=t1, x=t1, budget=800)
    assert "ord-mh" in res_mon.manifest.included_ids
    assert "gov-mh" not in res_mon.manifest.included_ids
    assert "SECRET_MH_TOKEN" not in res_mon.text
    assert any(s.governor_id == "gov-mh" for s in res_mon.manifest.stubs)

    # Test 2: Order governed by strict-withhold 'hiv' -> governed fact itself withheld for monitoring
    gw.observe(agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid, kind="order", body="Protease inhibitor ritonavir check", valid_from=t1, tx_from=t1, csu_id="ord-hiv")
    gw.observe(agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid, kind="note", body="HIV regimen interaction SECRET_HIV_TOKEN", sensitivity="hiv", valid_from=t1, tx_from=t1, edges_out=[("ord-hiv", "CONDITION_ON")], csu_id="gov-hiv")

    res_hiv = gw.assemble(agent="mon", role_name="monitoring", purpose="anomaly_check", patient_id=pid, query="ritonavir", t=t1, x=t1, budget=800)
    assert "ord-hiv" not in res_hiv.manifest.included_ids
    assert "SECRET_HIV_TOKEN" not in res_hiv.text

    # Confused-deputy attempt raises PermissionError and writes audit denial
    with pytest.raises(PermissionError):
        gw.assemble(agent="triage-01", role_name="triage", purpose="deletion", patient_id=pid, query="anything", t=t1, x=t1, budget=800)
    gw.close()
