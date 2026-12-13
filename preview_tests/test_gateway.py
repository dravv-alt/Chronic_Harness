from contextlib import closing
import pytest
from carememory.models import day_to_iso
from carememory.visit_fields import visit_field_slot
from chronic_preview.contracts import DEMO, Session, WorkflowRequest
from chronic_preview.gateway import VisitReader
from .test_contracts import fixture, owner

actor = dict(agent="fixture", patient_id=DEMO.subject, role_name="clinician", purpose="care_planning")
req = WorkflowRequest.model_validate_json(fixture("visit"))


def put(gw, body, field="blood_pressure", visit="v1", source="reading", **kw):
    gw.observe(**actor, kind="observation", csu_id=source, body=body,
               slot=visit_field_slot(visit, field), valid_from=day_to_iso(1),
               tx_from=day_to_iso(1), **kw)


@pytest.mark.parametrize("body,field,status", [
    ("BP: 115/71 mmHg.", "blood_pressure", "SUPPORTED"),
    ("BP: 115/71.", "blood_pressure", "UNVERIFIED"),
    ("Possible BP: 115/71 mmHg.", "blood_pressure", "UNVERIFIED"),
    ("Discharge time: 11:20.", "arrival_time", "UNVERIFIED"),
    ("Arrival time: 25:60.", "arrival_time", "UNVERIFIED"),
    ("Patient denies dizziness.", "dizziness", "EXPLICIT_ABSENCE"),
    ("Dizziness was not assessed.", "dizziness", "NOT_ASSESSED")])
def test_evidence(body, field, status):
    with closing(DEMO.gateway()) as gw:
        put(gw, body, field)
        result = VisitReader(gw, lambda: owner).read(req, field)
        assert result.status == status
        if status == "UNVERIFIED":
            assert result.quote is result.value is None


def test_scope_budget_and_conflict():
    with closing(DEMO.gateway()) as gw:
        reader = VisitReader(gw, lambda: owner)
        put(gw, "Pulse: 70 bpm.", "pulse", "v2", "other")
        assert reader.read(req, "pulse").status == "NO_RECORD"
        put(gw, "BP: 120/80 mmHg.")
        for b in (0, 1):
            assert reader.read(req, "blood_pressure", b).value is None
        for flat in (True, False):
            assert 0 < reader.coverage(req, flat=flat) <= 1024
        put(gw, "BP: 130/87 mmHg.", source="peer")
        assert reader.read(req, "blood_pressure").value is None


def test_denied_and_rechecked():
    with closing(DEMO.gateway()) as gw:
        put(gw, "BP: 101/65 mmHg.", sensitivity="hiv")
        denied = VisitReader(gw, lambda: owner).read(req, "blood_pressure")
        assert denied.status == "UNVERIFIED" and denied.quote is None
        sessions = iter([owner, Session("owner", "patient", frozenset())])
        with pytest.raises(PermissionError):
            VisitReader(gw, lambda: next(sessions)).read(req, "blood_pressure")
