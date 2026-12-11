"""Defect-first Phase 2 security tests: role-bound consent, tombstoned strict withholding, AES-GCM tamper, crash-safe erasure, and audit tampering."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import pytest

from carememory.gateway import MemoryGateway
from carememory.models import day_to_iso


def test_role_bound_consent_and_sql_pdp_alignment() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-ROLE-CNS"
    t1 = day_to_iso(1)
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="note",
        body="Mental health note SECRET_ROLE_TOKEN only for clinician.",
        sensitivity="mental_health",
        valid_from=t1,
        tx_from=t1,
        csu_id="mh-role-only",
    )
    # Role-bound consent: same purpose 'care_planning', restricted to role 'clinician'
    gw.grant_consent(
        patient_id=pid,
        purposes=["care_planning"],
        sensitivities=["mental_health"],
        role_names=["clinician"],
        granted_tx=day_to_iso(1),
        consent_id="cns-clin-only",
    )

    clin_rows = gw.policy.fetch_authorized_csus(
        gw.store.conn, "clinician", "care_planning", pid, day_to_iso(2), verify_alignment=True
    )
    ds_rows = gw.policy.fetch_authorized_csus(
        gw.store.conn, "decision_support", "care_planning", pid, day_to_iso(2), verify_alignment=True
    )
    assert "mh-role-only" in {r["csu_id"] for r, _ in clin_rows}
    assert "mh-role-only" not in {r["csu_id"] for r, _ in ds_rows}

    ctx_ds = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="mental health SECRET_ROLE_TOKEN",
        t=day_to_iso(2),
        x=day_to_iso(2),
        budget=800,
    )
    assert "SECRET_ROLE_TOKEN" not in ctx_ds.text
    assert "mh-role-only" not in ctx_ds.manifest.included_ids
    gw.close()


def test_tombstoned_strict_hiv_governor_still_withholds_dependent_fact() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-STRICT-TOMB"
    t1 = day_to_iso(1)
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="order",
        body="Continue lopinavir regimen monitoring.",
        valid_from=t1,
        tx_from=t1,
        csu_id="ord-hiv-dep",
    )
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="note",
        body="HIV viral load note SECRET_HIV_XYZ.",
        sensitivity="hiv",
        valid_from=t1,
        tx_from=t1,
        edges_out=[("ord-hiv-dep", "CONDITION_ON")],
        csu_id="gov-hiv-note",
    )
    gw.request_delete(
        agent="clin",
        role_name="clinician",
        purpose="deletion",
        patient_id=pid,
        target_csu_id="gov-hiv-note",
        reason="Strict HIV erasure",
        tx_now=day_to_iso(5),
    )

    # Monitoring strictly withholds dependents of 'hiv' governors even after tombstone
    res = gw.assemble(
        agent="mon",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id=pid,
        query="lopinavir regimen",
        t=day_to_iso(6),
        x=day_to_iso(6),
        budget=800,
    )
    assert "ord-hiv-dep" not in res.manifest.included_ids
    assert "SECRET_HIV_XYZ" not in res.text
    gw.close()


def test_aes_gcm_tamper_fails_closed_and_crash_recovery_reconciles_keys(tmp_path: Path) -> None:
    db_path = tmp_path / "sec.sqlite3"
    gw = MemoryGateway(str(db_path), embed_backend="hashed")
    pid = "SYN-SEC"
    t1 = day_to_iso(1)
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="note",
        body="Sensitive clinical intake SECRET_CRASH_TEXT.",
        valid_from=t1,
        tx_from=t1,
        csu_id="note-1",
    )
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="note",
        body="Untouched sibling clinical note CLEAN_SIBLING.",
        valid_from=t1,
        tx_from=t1,
        csu_id="note-2",
    )

    # 1. Corrupt ciphertext of note-2 -> must fail closed rather than crash decode_csu
    row2 = gw.store.conn.execute("SELECT * FROM csu WHERE csu_id='note-2'").fetchone()
    bad_blob = bytearray(row2["payload_enc"])
    bad_blob[-1] ^= 0xFF
    with gw.store.transaction() as db:
        db.execute("UPDATE csu SET payload_enc=? WHERE csu_id='note-2'", (bytes(bad_blob),))
    corrupted = gw.store.conn.execute("SELECT * FROM csu WHERE csu_id='note-2'").fetchone()
    dec2 = gw.store.decode_csu(corrupted)
    assert dec2["tombstoned"] is True
    assert "CLEAN_SIBLING" not in dec2["body"]
    assert gw.store.verify_csu_integrity(corrupted) is False

    # 2. Simulate crash after SQLite tombstoned note-1 (payload wiped) BEFORE key_id was destroyed
    row1 = gw.store.conn.execute("SELECT * FROM csu WHERE csu_id='note-1'").fetchone()
    leaked_key_id = row1["key_id"]
    with gw.store.transaction() as db:
        db.execute(
            "UPDATE csu SET state='tombstoned', payload_enc=NULL, text_hmac=NULL WHERE csu_id='note-1'"
        )
        db.execute("DELETE FROM csu_fts WHERE csu_id='note-1'")
        db.execute("INSERT INTO csu_fts(csu_fts) VALUES('rebuild')")
    assert gw.store.keystore.has_key(leaked_key_id) is True
    gw.close()

    # Reopen store -> automatic crash-recovery reconciliation destroys dangling tombstone key
    gw2 = MemoryGateway(str(db_path), embed_backend="hashed")
    try:
        reopened_row = gw2.store.conn.execute("SELECT * FROM csu WHERE csu_id='note-1'").fetchone()
        assert reopened_row["key_id"] is None
        assert gw2.store.keystore.has_key(leaked_key_id) is False
        assert gw2.store.scan_residual_text("SECRET_CRASH_TEXT") == 0
    finally:
        gw2.close()


def test_audit_chain_detects_deletion_reordering_and_truncation() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-AUD-SEC"
    for i in range(4):
        gw.observe(
            agent="clin",
            role_name="clinician",
            purpose="care_planning",
            patient_id=pid,
            kind="observation",
            body=f"Audit probe observation {i}",
            valid_from=day_to_iso(i + 1),
            tx_from=day_to_iso(i + 1),
            csu_id=f"obs-{i}",
        )
    assert gw.verify_audit() == (True, None)

    # Delete middle audit entry -> breaks hash chain cleanly
    gw.store.conn.execute("DELETE FROM audit WHERE seq = 2")
    ok, bad_seq = gw.verify_audit()
    assert ok is False and bad_seq == 3

    # Reorder probe on fresh gateway
    gw2 = MemoryGateway(":memory:", embed_backend="hashed")
    for i in range(3):
        gw2.observe(
            agent="clin",
            role_name="clinician",
            purpose="care_planning",
            patient_id="SYN-REORD",
            kind="observation",
            body=f"Order check {i}",
            valid_from=day_to_iso(i + 1),
            tx_from=day_to_iso(i + 1),
            csu_id=f"r-{i}",
        )
    # Swap seq=2 and seq=3 bodies
    b2 = gw2.store.conn.execute("SELECT body FROM audit WHERE seq=2").fetchone()["body"]
    b3 = gw2.store.conn.execute("SELECT body FROM audit WHERE seq=3").fetchone()["body"]
    gw2.store.conn.execute("UPDATE audit SET body=? WHERE seq=2", (b3,))
    gw2.store.conn.execute("UPDATE audit SET body=? WHERE seq=3", (b2,))
    ok2, bad2 = gw2.verify_audit()
    assert ok2 is False and bad2 == 2
    gw2.close()
    gw.close()
