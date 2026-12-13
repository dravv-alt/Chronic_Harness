import json
from pathlib import Path

import pytest
from chronic_preview.contracts import CanonicalEvent, WorkflowRequest, Session, accept, DEMO

owner = Session("owner", "patient", frozenset(["propose", "read"]))


def fixture(name):
    return Path(__file__).with_name(name + ".json").read_text()


def event(**kw):
    return CanonicalEvent.model_validate_json(json.dumps(json.loads(fixture("event")) | kw))


@pytest.mark.parametrize("change", [dict(role="clinician"), dict(effective="2025-01-01"),
    dict(components=[1]), dict(unit="kg"), dict(recorded_at="2099-01-01T00:00:00Z"),
    dict(schema_version="0"), dict(assertion="inference"), dict(event_type="query")])
def test_invalid(change):
    with pytest.raises(ValueError):
        event(**change)


def test_replay():
    e = event()
    assert accept(e, {}, owner)
    index = {"e1": e}
    assert not accept(e, index, owner)
    with pytest.raises(ValueError):
        accept(event(original="2", components=[2]), index, owner)
    with pytest.raises(ValueError):
        accept(event(event_id="e2"), index, owner)
    second = event(event_id="e2", predecessor="e1", source=dict(
        json.loads(fixture("event"))["source"], revision=2))
    assert accept(second, index, owner)
    with pytest.raises(ValueError):
        accept(event(event_id="e3"), dict(index, e2=second), owner)


@pytest.mark.parametrize("change", [dict(subject="other"), dict(installation_id="other"),
    dict(author="doctor"), dict(assertion="clinician"), dict(verification="reviewed")])
def test_scope(change):
    with pytest.raises(PermissionError):
        accept(event(**change), {}, owner)


def test_boundary():
    data = fixture("visit")
    assert WorkflowRequest.model_validate_json(data).visit == "v1"
    with pytest.raises(ValueError):
        WorkflowRequest.model_validate_json(json.dumps(dict(json.loads(data), role="clinician")))
    with pytest.raises(PermissionError):
        Session("a", "caregiver", frozenset(["correct"])).require("correct")
    assert owner.worker()["role_name"] == "decision_support"
    gw = DEMO.gateway()
    try:
        gw.require_patient(DEMO.subject)
        with pytest.raises((ValueError, PermissionError)):
            gw.require_patient("other")
    finally:
        gw.close()
