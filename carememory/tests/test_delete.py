"""P5 tests: S6 crypto-shredding on file-backed SQLite, residual byte scan, hash invariant, and TTL rollup."""

from __future__ import annotations

from pathlib import Path

from carememory.gateway import MemoryGateway
from carememory.gen.build import generate_patient_bundle
from carememory.ingest.validate import ingest_event
from carememory.models import day_to_iso


def test_crypto_shred_file_backed_db_residual_clean_and_hashes_unchanged(tmp_path: Path) -> None:
    db_file = tmp_path / "care.sqlite3"
    gw = MemoryGateway(str(db_file), embed_backend="hashed")
    pid = "SYN-00001"
    evs, probes = generate_patient_bundle(patient_id=pid, seed=77, noise_multiplier=2)
    for ev in evs:
        assert ingest_event(gw, ev, mode="oracle").accepted

    # Record a summary derived from the sensitive note to confirm purge cascade
    p6 = probes["scenarios"]["S6"]
    gw.store.record_summary_artifact(
        artifact_id="sum-s6",
        patient_id=pid,
        derived_from=[p6["sensitive_note_id"], p6["order_id"]],
        text=f"Summary mentioning {p6['secret_string']}",
        created_tx=day_to_iso(61),
    )

    rep = gw.request_delete(
        agent="clin-del",
        role_name="clinician",
        purpose="deletion",
        patient_id=pid,
        target_csu_id=p6["sensitive_note_id"],
        reason="S6 patient deletion request",
        tx_now=p6["t_delete"],
    )
    assert rep.passed is True
    assert rep.residual_hits == 0
    assert rep.unaffected_hashes_intact is True
    assert rep.no_dangling_edges is True
    assert rep.graph_acyclic is True
    assert rep.purged_fts >= 1
    assert rep.purged_embeddings >= 1
    assert rep.purged_summaries >= 1
    assert p6["order_id"] in rep.needs_review_ids

    # Dependent order remains intact and surfaces with GOVERNANCE_REDACTED stub + NEEDS_REVIEW
    gw.grant_consent(patient_id=pid, purposes=["care_planning"], sensitivities=["mental_health"], granted_tx=day_to_iso(1))
    ctx_after = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query=p6["query"],
        t=day_to_iso(75),
        x=day_to_iso(75),
        budget=1200,
    )
    assert p6["order_id"] in ctx_after.manifest.included_ids
    assert p6["secret_string"] not in ctx_after.text
    assert "GOVERNANCE_REDACTED" in ctx_after.text
    assert "NEEDS_REVIEW" in ctx_after.text
    assert gw.verify_audit() == (True, None)
    gw.close()


def test_retention_ttl_rollup_shreds_old_device_readings(tmp_path: Path) -> None:
    db_file = tmp_path / "ttl.sqlite3"
    gw = MemoryGateway(str(db_file), embed_backend="hashed")
    pid = "SYN-TTL"
    # Two potassium readings from Day 1, evaluated under retention at Day 60 (> 30d TTL)
    gw.observe(
        agent="mon",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id=pid,
        kind="device_reading",
        body="RAW_READING_ALPHA serum potassium 4.3 mEq/L",
        valid_from=day_to_iso(1, hour=8),
        tx_from=day_to_iso(1, hour=8),
        payload_extra={"observable": "potassium", "value": 4.3, "unit": "mEq/L"},
        csu_id="dev-1",
    )
    gw.observe(
        agent="mon",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id=pid,
        kind="device_reading",
        body="RAW_READING_BETA serum potassium 4.7 mEq/L",
        valid_from=day_to_iso(1, hour=14),
        tx_from=day_to_iso(1, hour=14),
        payload_extra={"observable": "potassium", "value": 4.7, "unit": "mEq/L"},
        csu_id="dev-2",
    )

    ret = gw.apply_retention(
        agent="clin",
        role_name="clinician",
        purpose="deletion",
        patient_id=pid,
        now_iso=day_to_iso(60),
    )
    assert ret["rolled_up_groups"] == 1
    assert set(ret["shredded_ids"]) == {"dev-1", "dev-2"}
    assert gw.store.scan_residual_text("RAW_READING_ALPHA") == 0

    cur = gw.current_belief(agent="mon", role_name="monitoring", purpose="anomaly_check", patient_id=pid, now_tx=day_to_iso(61))
    assert any("Daily potassium rollup" in r["body"] and "mean=4.50" in r["body"] for r in cur)
    gw.close()
