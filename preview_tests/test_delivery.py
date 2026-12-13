from contextlib import closing
import sqlite3

import pytest
from carememory.models import day_to_iso
from chronic_preview.contracts import DEMO
from chronic_preview.demo import demo_reader, demo_request, owner
from chronic_preview.gateway import VisitReader
from chronic_preview.workflow import run_workflow
from .test_gateway import put


def test_replacement_does_not_revive_expired_grant():
    with closing(DEMO.gateway()) as gw, closing(sqlite3.connect(":memory:")) as db:
        reader = VisitReader(gw, owner)
        args = dict(patient_id=DEMO.subject, purposes=["care_planning"],
                    sensitivities=["mental_health"])
        gw.grant_consent(**args, granted_tx=day_to_iso(1), expires_tx=day_to_iso(4))
        put(gw, "BP: 107/77 mmHg.", sensitivity="mental_health")
        gw.grant_consent(**args, granted_tx=day_to_iso(5))
        req = demo_request()
        with pytest.raises(PermissionError):
            reader.coverage(req)
        with pytest.raises(PermissionError):
            reader.read(req, "blood_pressure")
        assert run_workflow(reader, db, req.model_dump_json()) == {"status": "BLOCKED"}


def test_midrun_revocation(monkeypatch):
    with closing(DEMO.gateway()) as gw, closing(sqlite3.connect(":memory:")) as db:
        reader = VisitReader(gw, owner)
        grant = gw.grant_consent(patient_id=DEMO.subject, purposes=["care_planning"],
            sensitivities=["mental_health"], granted_tx=day_to_iso(1))
        put(gw, "BP: 106/74 mmHg.", sensitivity="mental_health")
        original = reader.read
        def read(*args):
            item = original(*args)
            if item.value:
                gw.revoke_consent(patient_id=DEMO.subject, consent_id=grant,
                                  revoked_tx=day_to_iso(4))
            return item
        monkeypatch.setattr(reader, "read", read)
        result = run_workflow(reader, db, demo_request().model_dump_json())
        assert result["status"] == "PARTIAL" and not result["documented"]
        assert "106/74" not in str(list(db.iterdump()))


def test_restart_from_retrieval(monkeypatch):
    reader = demo_reader()
    with closing(reader.gateway), closing(sqlite3.connect(":memory:")) as db:
        def interrupt(*args):
            raise InterruptedError()
        monkeypatch.setattr(reader, "read", interrupt)
        payload = demo_request().model_dump_json()
        with pytest.raises(InterruptedError):
            run_workflow(reader, db, payload)
        assert db.execute("SELECT state FROM runs").fetchone()[0] == "RETRIEVAL"
        snapshot = db.serialize()
    fresh = demo_reader()
    with closing(fresh.gateway), closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(snapshot)
        assert run_workflow(fresh, db, payload)["documented"] == [
            "BP: 118/76 mmHg [v1/bp1, 2025-01-02T00:00:00Z]"]
