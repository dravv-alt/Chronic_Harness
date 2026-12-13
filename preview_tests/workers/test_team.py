import sqlite3
from contextlib import closing
import pytest

from chronic_preview.demo import demo_reader, demo_request
from chronic_preview.workers.runtime import Team
from chronic_preview.workflow import run_workflow


def test_deadline_order_and_scope():
    r = demo_reader()
    with closing(r.gateway):
        with pytest.raises(TimeoutError):
            Team(r, demo_request(), 50, seconds=0).intake()
        team = Team(r, demo_request(), 50)
        with pytest.raises(PermissionError):
            team.verify()
        team.intake()
        team.prepare()
        with pytest.raises(PermissionError):
            team.prepare()


def test_partial_and_audit():
    r = demo_reader()
    old = r.read
    def limited(req, field, budget):
        assert req.report is None and budget == 256
        if field == "pulse":
            raise ConnectionError()
        return old(req, field, budget)
    r.read = limited
    with closing(r.gateway), closing(sqlite3.connect(":memory:")) as db:
        result = run_workflow(r, db, demo_request().model_dump_json())
        assert "118/76" in str(result["documented"])
        assert "EXECUTION_FAILURE" in str(result["questions"])
        assert db.execute("select role,outcome from worker_trace order by rowid").fetchall() == [
            ("triage","OK"), ("decision_support","PARTIAL"), ("validator","PARTIAL")]
        assert "dizzy" not in str(list(db.iterdump()))
