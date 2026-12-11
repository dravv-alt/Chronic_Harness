import sqlite3
import subprocess
import sys

import pytest

from carememory.audit import audit_append
from carememory.gateway import MemoryGateway
from carememory.ingest.validate import validate_and_commit
from carememory.models import day_to_iso


def observation(gw, **fields):
    request = dict(agent="clin", role_name="clinician", purpose="care_planning",
                   patient_id="synthetic", kind="observation", body="Synthetic note",
                   valid_from=day_to_iso(1), tx_from=day_to_iso(1))
    return gw.observe(**(request | fields))


def test_batch_failure_rolls_back_database_and_keys(tmp_path):
    path = tmp_path / "memory.db"
    gw = MemoryGateway(path, embed_backend="hashed")
    observation(gw, csu_id="existing")
    before = gw.store.keystore.key_ids()
    proposed = [
        dict(local_id=cid, kind="observation", body="Synthetic input", valid_from=day_to_iso(2))
        for cid in ("new", "existing")
    ]
    with pytest.raises(sqlite3.IntegrityError):
        validate_and_commit(gw, patient_id="synthetic", agent="clin", role_name="clinician",
                            purpose="care_planning", raw_text="Synthetic input",
                            proposed_payload={"csus": proposed}, tx_from=day_to_iso(2))
    gw.close()
    gw = MemoryGateway(path, embed_backend="hashed")
    assert gw.store.keystore.key_ids() == before
    assert [r[0] for r in gw.store.conn.execute("SELECT csu_id FROM csu")] == ["existing"]
    gw.close()


def test_replay_checks_payload_revocation_and_erasure():
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    grant = gw.grant_consent(patient_id="synthetic", purposes=["care_planning"],
                             sensitivities=["mental_health"], granted_tx=day_to_iso(1))
    request = dict(operation_id="request", sensitivity="mental_health",
                   payload_extra={"normalized_value": "first"})
    first = observation(gw, **request)
    assert observation(gw, **request)["idempotent_replay"]
    with pytest.raises(ValueError, match="Idempotency conflict"):
        observation(gw, **(request | {"payload_extra": {"normalized_value": "second"}}))
    gw.revoke_consent(patient_id="synthetic", consent_id=grant, revoked_tx=day_to_iso(2))
    with pytest.raises(PermissionError, match="consent"):
        observation(gw, **request)
    gw.request_delete(agent="clin", role_name="clinician", purpose="deletion",
                      patient_id="synthetic", target_csu_id=first["csu_id"],
                      reason="synthetic erasure", tx_now=day_to_iso(3))
    with pytest.raises(PermissionError, match="erasure"):
        observation(gw, **request)
    gw.close()


def test_restart_drops_key_from_abruptly_terminated_write(tmp_path):
    path = tmp_path / "memory.db"
    gw = MemoryGateway(path, embed_backend="hashed")
    observation(gw)
    before = gw.store.keystore.key_ids()
    gw.close()
    crashed = subprocess.run(
        [sys.executable, "-c", """import os, sys
from carememory.store import MemoryStore
store = MemoryStore(sys.argv[1])
with store.transaction():
    store.create_transaction_key()
    os._exit(73)
""", str(path)],
        check=False, timeout=30,
    )
    assert crashed.returncode == 73
    gw = MemoryGateway(path, embed_backend="hashed")
    assert gw.store.keystore.key_ids() == before
    row = gw.store.conn.execute("SELECT * FROM csu").fetchone()
    assert gw.store.decode_csu(row)["body"] == "Synthetic note"
    gw.close()


def test_future_valid_basis_cannot_support_current_write():
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    future = observation(gw, valid_from=day_to_iso(10))
    result = observation(gw, basis_ids=[future["csu_id"]], valid_from=day_to_iso(2),
                         tx_from=day_to_iso(2))
    assert result["status"] == "STALE_BASIS"
    assert gw.store.conn.execute("SELECT COUNT(*) FROM csu").fetchone()[0] == 1
    gw.close()


def test_audit_covers_timestamp_and_rejects_missing_checkpoint():
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    db = gw.store.conn
    with gw.store.transaction():
        audit_append(db, "first", {"op": "one"})
        tip = audit_append(db, "second", {"op": "two"})
    assert gw.verify_audit(checkpoint=(2, tip)) == (True, None)
    with gw.store.transaction():
        db.execute("UPDATE audit SET ts='changed' WHERE seq=1")
    assert gw.verify_audit() == (False, 1)
    with gw.store.transaction():
        db.execute("UPDATE audit SET ts='first' WHERE seq=1")
        db.execute("DELETE FROM audit WHERE seq=2")
    assert gw.verify_audit(checkpoint=(2, tip)) == (False, 2)
    gw.close()


def test_two_open_stores_preserve_new_keys_and_do_not_restore_erased_keys(tmp_path):
    path = tmp_path / "memory.db"
    first = MemoryGateway(path, embed_backend="hashed")
    second = MemoryGateway(path, embed_backend="hashed")
    try:
        old = observation(first, csu_id="old")
        surviving = observation(second, csu_id="surviving")
        row = first.store.conn.execute("SELECT * FROM csu WHERE csu_id='surviving'").fetchone()
        assert first.store.decode_csu(row)["body"] == "Synthetic note"

        first.request_delete(agent="clin", role_name="clinician", purpose="deletion",
                             patient_id="synthetic", target_csu_id="old",
                             reason="synthetic erasure", tx_now=day_to_iso(3))
        latest = observation(second, csu_id="latest")
        with sqlite3.connect(path) as db:
            assert db.execute("SELECT key_id FROM csu WHERE csu_id='old'").fetchone()[0] is None
        reopened = MemoryGateway(path, embed_backend="hashed")
        try:
            assert reopened.store.keystore.key_ids() == {surviving["key_id"], latest["key_id"]}
            assert old["key_id"] not in reopened.store.keystore.key_ids()
        finally:
            reopened.close()
    finally:
        second.close()
        first.close()


def test_revoked_evidence_cannot_authorize_a_new_write():
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    try:
        grant = gw.grant_consent(patient_id="synthetic", purposes=["care_planning"],
                                 sensitivities=["mental_health"], granted_tx=day_to_iso(1))
        basis = observation(gw, sensitivity="mental_health")
        observation(gw, kind="order", basis_ids=[basis["csu_id"]],
                    valid_from=day_to_iso(2), tx_from=day_to_iso(2))
        gw.revoke_consent(patient_id="synthetic", consent_id=grant, revoked_tx=day_to_iso(3))
        with pytest.raises(PermissionError, match="basis"):
            observation(gw, kind="order", basis_ids=[basis["csu_id"]],
                        valid_from=day_to_iso(4), tx_from=day_to_iso(4))
        assert gw.store.conn.execute("SELECT COUNT(*) FROM csu").fetchone()[0] == 2
    finally:
        gw.close()
