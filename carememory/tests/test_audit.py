"""P0 tests: hash-chained audit verification over 1000+ writes, tamper detection, and narration."""

from __future__ import annotations

from carememory.audit import audit_append, audit_verify
from carememory.gateway import MemoryGateway
from carememory.models import day_to_iso


def test_audit_chain_1000_writes_and_tamper_detection() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    with gw.store.transaction() as db:
        for i in range(1000):
            audit_append(
                db,
                day_to_iso(1 + (i // 50), hour=i % 24),
                {
                    "agent": f"agent-{i % 3}",
                    "role": "monitoring",
                    "purpose": "anomaly_check",
                    "op": "observe",
                    "patient": "SYN-00001",
                    "object_ids": [f"csu-{i}"],
                    "decision": "allow",
                    "rule_ids": ["R-ALLOW"],
                    "consent_id": None,
                    "reason": f"synthetic check {i}",
                    "manifest_hash": None,
                },
            )

    ok, bad_seq = audit_verify(gw.store.conn)
    assert ok is True
    assert bad_seq is None

    # Tamper row 500 body and verify exact sequence detection
    gw.store.conn.execute(
        "UPDATE audit SET body = REPLACE(body, 'synthetic check 499', 'tampered check 499') WHERE seq = 500"
    )
    ok_after, tampered_seq = audit_verify(gw.store.conn)
    assert ok_after is False
    assert tampered_seq == 500
    gw.close()


def test_audit_narrator_contains_who_what_why_no_plaintext_leak() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    secret_phrase = "CONFIDENTIAL_LACTATE_NOTE_XYZ"
    gw.observe(
        agent="triage-01",
        role_name="triage",
        purpose="intake",
        patient_id="SYN-00002",
        kind="note",
        body=f"Patient intake note {secret_phrase}",
        valid_from=day_to_iso(2),
        tx_from=day_to_iso(2),
    )
    logs = gw.narrate_audit(
        agent="clin-01",
        role_name="clinician",
        purpose="audit",
        patient_id="SYN-00002",
    )
    assert len(logs) == 1
    sentence = logs[0]["sentence"]
    assert "triage-01" in sentence
    assert "triage" in sentence
    assert "intake" in sentence
    assert secret_phrase not in sentence
    assert secret_phrase not in str(logs[0]["entry"])
    gw.close()
