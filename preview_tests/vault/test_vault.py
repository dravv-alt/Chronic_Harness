import hashlib
from contextlib import closing
from datetime import datetime
import json

import pytest
from carememory.gateway import MemoryGateway
from chronic_preview.contracts import DEMO, Session, CanonicalEvent
from chronic_preview.vault import Vault, digest
from ..test_contracts import fixture


def owner():
    return Session("owner", "patient", frozenset({"read","approve","delete","propose"}))


def sample():
    data = json.loads(fixture("event"))
    data["verification"] = "reviewed"
    data["source"]["digest"] = hashlib.sha256(b"synthetic-zero").hexdigest()
    return CanonicalEvent.model_validate_json(json.dumps(data))


def write(v, e):
    return v.commit(e, b"synthetic-zero", approved_hash=digest(e.model_dump_json()))


def test_commit_rollback():
    with closing(DEMO.gateway()) as gw:
        v = Vault(gw, owner)
        e = sample()
        with pytest.raises(RuntimeError):
            with gw.store.transaction():
                write(v,e)
                raise RuntimeError()
        assert not v.measurements() and not gw.store.keystore.key_ids()
        assert write(v,e) == "COMMITTED"
        assert write(v,e) == "REPLAY"
        assert v.measurements() == (e,)
        with pytest.raises(PermissionError):
            v.commit(e,b"tampered",approved_hash=digest(e.model_dump_json()))
        with pytest.raises(PermissionError):
            v.commit(e,b"synthetic-zero",approved_hash="wrong")
        v.current = lambda: Session("owner","patient",frozenset())
        with pytest.raises(PermissionError):
            v.measurements()


def test_restart_revision(tmp_path):
    path = tmp_path/"synthetic.db"
    def connect():
        return MemoryGateway(path, single_patient_id=DEMO.subject, embed_backend="hashed")
    e = sample()
    with closing(connect()) as gw:
        write(Vault(gw,owner),e)
    with closing(connect()) as gw:
        v = Vault(gw,owner)
        assert v.measurements() == (e,)
        second = e.model_copy(update=dict(event_id="e2", predecessor=e.event_id,
            source=e.source.model_copy(update=dict(revision=2)),
            recorded_at=datetime.fromisoformat("2025-01-03T00:00:00Z")))
        write(v,second)
        assert v.measurements() == (second,)
        assert v.measurements(recorded=e.recorded_at) == (e,)
        gw.store.conn.execute("UPDATE csu SET payload_enc=? WHERE csu_id='e2'", (b"broken",))
        gw.store.conn.commit()
        with pytest.raises(PermissionError):
            v.measurements()

def test_stale_key_copy_after_erasure(tmp_path):
    path = tmp_path/"synthetic.db"
    keys = tmp_path/"synthetic.db.keys.json"
    with closing(MemoryGateway(path, single_patient_id=DEMO.subject, embed_backend="hashed")) as gw:
        v = Vault(gw,owner)
        write(v,sample())
        old = keys.read_bytes()
        gw.request_delete(agent="fixture", role_name="clinician", purpose="deletion",
              patient_id=DEMO.subject, target_csu_id="e1", reason="synthetic", tx_now="2025-02-01T00:00:00Z")
    keys.write_bytes(old)
    with closing(MemoryGateway(path, single_patient_id=DEMO.subject, embed_backend="hashed")) as gw:
        v = Vault(gw,owner)
        assert not v.measurements() and not gw.store.keystore.key_ids()
        with pytest.raises(PermissionError):
            write(v,sample())
