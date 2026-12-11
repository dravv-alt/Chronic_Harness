import pytest

from carememory.gateway import MemoryGateway
from carememory.ingest.rules import extract_rules
from carememory.models import day_to_iso


def test_structured_query_abstains_on_missing_value_without_discarding_context():
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    actor = dict(agent="clin", role_name="clinician", purpose="care_planning", patient_id="synthetic")
    ts = day_to_iso(2)
    try:
        gw.observe(**actor, kind="observation", body="Follow-up format is large print.",
                   slot="follow_up:format", csu_id="format", valid_from=ts, tx_from=ts,
                   payload_extra={"normalized_value": "large print"})
        gw.observe(**actor, kind="observation", body="Follow-up arrival time is unrecorded.",
                   slot="follow_up:time", csu_id="time", valid_from=ts, tx_from=ts)
        def retrieve(*slots, budget=800):
            return gw.assemble(**actor, query="follow-up", t=ts, x=ts,
                               requested_slots=list(slots), budget=budget)

        complete = retrieve("follow_up:format")
        assert complete.sufficiency == {
            "status": "supported",
            "supported": {"follow_up:format": {"value": "large print", "evidence_ids": ["format"]}},
            "unresolved": {},
        }
        missing = retrieve("follow_up:time")
        assert "time" in missing.manifest.included_ids
        assert missing.sufficiency == {
            "status": "insufficient", "supported": {}, "unresolved": {"follow_up:time": "insufficient"},
        }
        both = retrieve("follow_up:format", "follow_up:time")
        assert both.sufficiency["status"] == "partial"
        assert both.sufficiency["supported"] == complete.sufficiency["supported"]
        assert retrieve("follow_up:format", budget=1).sufficiency["status"] == "undetermined"
        with pytest.raises(ValueError, match="requires governed closure"):
            gw.assemble(**actor, query="follow-up", t=ts, x=ts,
                        requested_slots=["follow_up:time"], enable_closure=False)
    finally:
        gw.close()


def test_conditional_extraction_does_not_fabricate_a_normalized_value():
    ts = day_to_iso(1)
    event = {
        "patient_id": "synthetic", "tx_from": ts, "valid_from": ts,
        "raw_text": "Continue lisinopril unless potassium exceeds 5.5 mEq/L.",
    }
    order = next(csu for csu in extract_rules(event)["csus"] if csu["kind"] == "order")
    assert order["payload_extra"]["normalized_value"] is None
