"""Trusted synthetic sources, never loaded from user requests."""
from carememory.models import day_to_iso
from carememory.visit_fields import visit_field_slot

from ..contracts import DEMO, Session, WorkflowRequest
from ..gateway import VisitReader


def demo_request():
    return WorkflowRequest.model_validate_json("""{
      "schema_version":"1","request_id":"demo-1","intent":"visit_prep","visit":"v1",
      "effective":"2025-01-04T00:00:00Z","recorded":"2025-01-04T00:00:00Z",
      "sections":["blood_pressure","arrival_time","pulse","dizziness"],
      "audience":"patient","report":"I felt dizzy."
    }""")


def owner():
    return Session("owner", "patient", frozenset({"read"}))


def demo_reader():
    gw = DEMO.gateway()
    actor = dict(agent="fixture", patient_id=DEMO.subject, role_name="clinician",
                 purpose="care_planning", kind="observation", valid_from=day_to_iso(1))

    def add(visit, field, source, text, recorded=1, replaces=None):
        args = dict(**actor, slot=visit_field_slot(visit, field), csu_id=source,
                    body=text, tx_from=day_to_iso(recorded))
        if replaces:
            gw.propose_revision(**args, supersedes_id=replaces)
        else:
            gw.observe(**args)

    add("v1", "blood_pressure", "bp1", "BP: 118/76 mmHg.")
    add("v1", "discharge_time", "exit1", "Discharge time: 16:30.")
    add("v2", "pulse", "pulse2", "Pulse: 79 bpm.")
    add("v2", "note", "desk2", "Desk note.")
    add("v1", "blood_pressure", "bp1b", "BP: 119/78 mmHg.", 5, "bp1")
    add("v3", "blood_pressure", "bp3", "BP: 122/80 mmHg.")
    add("v3", "blood_pressure", "bp3b", "BP: 141/82 mmHg.")
    return VisitReader(gw, owner)
