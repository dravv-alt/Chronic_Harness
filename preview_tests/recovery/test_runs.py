import sqlite3
from contextlib import closing
from chronic_preview.demo import demo_reader, demo_request
from chronic_preview.workflow import run_workflow


def test_cancel_fences_running_attempt():
    r = demo_reader()
    with closing(r.gateway), closing(sqlite3.connect(":memory:")) as db:
        data = demo_request().model_dump_json()
        old = r.read

        def interleave(*args):
            r.read = old
            assert run_workflow(r, db, data, cancel=True)["status"] == "CANCELLED"
            return old(*args)

        r.read = interleave
        assert run_workflow(r, db, data)["error"] == "SUPERSEDED"
        assert db.execute("select state from runs").fetchone()[0] == "CANCELLED"
        assert db.execute("select max(attempt) from attempts").fetchone()[0] == 2


def test_disk_full_and_metadata():
    r = demo_reader()
    with closing(r.gateway), closing(sqlite3.connect(":memory:")) as db:
        data = demo_request().model_dump_json()
        db.execute("PRAGMA max_page_count=1")
        assert run_workflow(r, db, data)["error"] == "STORAGE_FAILURE"
        db.execute("PRAGMA max_page_count=100")
        assert run_workflow(r, db, data)["status"] == "PARTIAL"
        version, budget, refs = db.execute("SELECT version,budget,refs FROM attempts").fetchone()
        assert (version, budget) == ("1", 1024) and len(refs) == 68 and "bp1" not in refs

def test_unauthorized_cancel_and_error_journal(monkeypatch):
    from chronic_preview.contracts import Session
    from chronic_preview.demo import owner
    r = demo_reader()
    with closing(r.gateway), closing(sqlite3.connect(":memory:")) as db:
        data = demo_request().model_dump_json()
        assert run_workflow(r, db, data)["status"] == "PARTIAL"
        r.current = lambda: Session("owner", "patient", frozenset())
        assert run_workflow(r, db, data, cancel=True)["status"] == "BLOCKED"
        assert db.execute("SELECT state FROM runs").fetchone()[0] == "PARTIAL"
        r.current = owner

        def timeout(*args):
            raise TimeoutError("do not store this")

        monkeypatch.setattr(r, "read", timeout)
        assert run_workflow(r, db, data)["status"] == "FAILED"
        assert db.execute("SELECT step,error FROM attempts WHERE attempt=2").fetchone() == (
            "FAILED", "TIMEOUT")
        assert "do not store this" not in str(list(db.iterdump()))
