from contextlib import closing
import json
import sqlite3
from time import perf_counter

import pytest
from carememory.models import day_to_iso
from chronic_preview.__main__ import display, run_demo
from chronic_preview.demo import demo_reader, demo_request, owner
from chronic_preview.gateway import VisitReader
from chronic_preview.workflow import run_workflow, retrieve, render
from .test_gateway import DEMO, put


@pytest.fixture
def local():
    reader = demo_reader()
    with closing(reader.gateway), closing(sqlite3.connect(":memory:")) as db:
        yield reader, db


def payload(**changes):
    return json.dumps(json.loads(demo_request().model_dump_json()) | changes)


def test_cli_and_ui(local):
    reader, db = local
    result = run_demo(db)
    assert result == run_workflow(reader, db, payload())
    assert result["status"] == "PARTIAL"
    assert result["documented"] == ["BP: 118/76 mmHg [v1/bp1, 2025-01-02T00:00:00Z]"]
    assert len(result["questions"]) == 3
    assert result["patient_reports"] == ["I felt dizzy."]
    assert "16:30" not in display(result) and "79 bpm" not in display(result)
    assert run_workflow(reader, db, payload(report="changed"))["error"] == "CHANGED_PAYLOAD"
    trace = list(db.execute("SELECT state FROM transitions"))
    assert [s for s, in trace[:7]] == "RECEIVED SCOPED INTAKE RETRIEVAL DRAFT VERIFY PARTIAL".split()
    assert all(v not in str(list(db.iterdump())) for v in ["118/76", "dizzy", "bp1", "pulse2"])


def test_correction_and_conflict(local):
    r, db = local
    after = run_workflow(r, db, payload(recorded=day_to_iso(6)))
    assert after["documented"] == ["BP: 119/78 mmHg [v1/bp1b, 2025-01-02T00:00:00Z]"]
    assert not run_workflow(r, db, payload(visit="v3", request_id="r3"))["documented"]
    assert not run_workflow(r, db, payload(request_id="tiny"), budget=1)["documented"]


@pytest.mark.parametrize("error", [TimeoutError, ConnectionError])
def test_unavailable(local, monkeypatch, error):
    reader, db = local
    def fail(*args):
        raise error("restricted body")
    monkeypatch.setattr(reader, "read", fail)
    outcome = run_workflow(reader, db, payload())
    assert outcome["status"] == "FAILED" and "restricted" not in str(outcome)


def test_parse_cancel(local):
    reader, db = local
    assert run_workflow(reader, db, "{")["error"] == "INVALID"
    assert run_workflow(reader, db, payload(), cancel=True)["status"] == "CANCELLED"
    assert run_workflow(reader, db, payload())["status"] == "CANCELLED"


@pytest.mark.parametrize("mode", ["revoke", "erase", "expire"])
def test_current(local, mode):
    _, db = local
    with closing(DEMO.gateway()) as gw:
        r = VisitReader(gw, owner)
        grant = gw.grant_consent(patient_id=DEMO.subject, purposes=["care_planning"],
            sensitivities=["mental_health"], granted_tx=day_to_iso(1),
            expires_tx=day_to_iso(5) if mode == "expire" else None)
        put(gw, "BP: 105/75 mmHg.", sensitivity="mental_health")
        if mode != "expire":
            assert run_workflow(r, db, payload())["documented"]
        if mode == "erase":
            gw.request_delete(agent="fixture", role_name="clinician", purpose="deletion",
                patient_id=DEMO.subject, target_csu_id="reading", reason="fixture", tx_now=day_to_iso(4))
        if mode == "revoke":
            gw.revoke_consent(patient_id=DEMO.subject, consent_id=grant, revoked_tx=day_to_iso(4))
        assert "105/75" not in str(run_workflow(r, db, payload()))


def test_matched(local):
    reader, db = local
    req = demo_request()
    start = perf_counter()
    direct = retrieve(reader, req, 1024)
    control = render(req, direct, direct)
    mid = perf_counter()
    actual = run_workflow(reader, db, payload())
    end = perf_counter()
    assert control == actual and len(control["documented"]) == 1 and len(control["questions"]) == 3
    print("direct 1 batch, coordinated 2 batches, 4 fields, 1024 regex units per batch, no model, ms",
          (mid-start)*1000, (end-mid)*1000)
