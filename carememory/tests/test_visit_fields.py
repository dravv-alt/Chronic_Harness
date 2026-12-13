import pytest

from carememory.gateway import MemoryGateway
from carememory.ingest.validate import ingest_event
from carememory.models import day_to_iso
from carememory.visit_fields import VisitFieldProposal, visit_field_slot


ACTOR = {"agent": "clin", "role_name": "clinician", "purpose": "care_planning", "patient_id": "synthetic"}


@pytest.mark.parametrize("field, body, expected", [
    ("arrival_time", "I checked in at 07:42 for this visit.", "07:42"),
    ("arrival_time", "Main 07:42 baje clinic pahuncha.", "07:42"),
    ("arrival_time", "Arrival time pending; discharge time 16:15.", None),
    ("blood_pressure", "BP check kiya toh 117/76 tha.", "117/76"),
    ("blood_pressure", "My blood pressure measured 117/76 mmHg during triage.", "117/76"),
    ("blood_pressure", "My blood pressure measured 117/76 during triage per an unconfirmed report.", None),
    ("pulse", "Mera pulse 71 bpm tha.", "71"),
    ("blood_pressure", "BP: 117/76 mmHg; BP: 132 over 82 undocumented unit.", None),
])
def test_visit_prose_requires_an_explicit_field_value_binding(field, body, expected):
    gw = MemoryGateway(embed_backend="hashed")
    try:
        put(gw, "v", "prose", body)
        result = answer(gw, "v", field)
        assert (result.evidence.extracted_value if result.evidence else None) == expected
    finally:
        gw.close()


def test_visit_evidence_distinguishes_intent_multiple_readings_and_extractor_failure():
    from contextlib import closing
    import json

    with closing(MemoryGateway(embed_backend="hashed")) as gw:
        put(gw, "v", "one", "At 2025-01-01T08:00Z, BP: 118/78 mmHg.\nDizziness was not assessed.")
        assert answer(gw, "v", "dizziness", intent="presence").status == "UNVERIFIED"
        assert answer(gw, "v", "dizziness", intent="documented").evidence.extracted_value == "NO"

    with closing(MemoryGateway(embed_backend="hashed")) as gw:
        put(gw, "v", "r", "At 2025-01-01T08:00Z, BP: 118/78 mmHg.\n"
            "At 2025-01-01T17:00Z, BP: 132/83 mmHg.\nPulse: 81 bpm.\nPatient denies dizziness.")
        assert answer(gw, "v", "dizziness", intent="presence").evidence.extracted_value == "NO"
        result = answer(gw, "v", "blood_pressure")
        assert result.status == "MULTI_OBSERVATION"
        assert [r.extracted_value for r in result.observations] == ["118/78", "132/83"]
        assert answer(gw, "v", "blood_pressure", generate=lambda _: "{").status == "INVALID"
        wrong_field = json.dumps({"candidates": [{"chunk_id": "r", "exact_quote": "Pulse: 81 bpm"}]})
        assert answer(gw, "v", "blood_pressure", generate=lambda _: wrong_field).reason == "unverified_field"


def test_complementary_visit_notes_preserve_answer_but_conflicting_values_block_it():
    gw = MemoryGateway(single_patient_id="synthetic", embed_backend="hashed")
    ts = day_to_iso(1)
    event = {"agent": "clin", "role": "clinician", "purpose": "care_planning",
             "patient_id": "synthetic", "valid_from": ts, "tx_from": ts}
    try:
        bp = ingest_event(gw, {**event, "raw_text": "Blood pressure: 129 / 81 mmHg."},
                          mode="visit_note", visit_id="v")
        expected = VisitFieldProposal(bp.written_ids[0], "Blood pressure: 129 / 81 mmHg", "129/81")
        assert answer(gw, "v", "blood_pressure").evidence == expected
        for body in ("Pulse: 90 beats/minute.", "Entry checked by desk staff.",
                     "BP was not recorded; Pulse: 90 bpm."):
            ingest_event(gw, {**event, "raw_text": body}, mode="visit_note", visit_id="v")
        assert answer(gw, "v", "blood_pressure").evidence == expected
        assert answer(gw, "v", "pulse").evidence.extracted_value == "90"
        assert gw.store.conn.execute("SELECT COUNT(*) FROM conflict").fetchone()[0] == 0
        ingest_event(gw, {**event, "raw_text": "BP reading | 150 over 95"},
                     mode="visit_note", visit_id="v")
        assert answer(gw, "v", "blood_pressure").status == "UNVERIFIED"
    finally:
        gw.close()


def put(gw, visit, evidence_id, body, *, field="note", day=1, **extra):
    ts = day_to_iso(day)
    return gw.observe(**ACTOR, kind="observation", csu_id=evidence_id, body=body,
                      slot=visit_field_slot(visit, field), valid_from=ts, tx_from=ts, **extra)


def answer(gw, visit, field, *, valid_day=3, recorded_day=3, **extra):
    return gw.answer_visit_field(**ACTOR, visit_id=visit, field=field,
                                 t=day_to_iso(valid_day), x=day_to_iso(recorded_day), **extra)


def test_visit_binding_and_explicit_field_binding_precede_quote_verification():
    gw = MemoryGateway(embed_backend="hashed")
    try:
        put(gw, "visit-1", "older", "Return locker code: 9412. Arrival time: 09:00.")
        put(gw, "visit-2", "current",
            "Outgoing locker code: 9412. Return locker code: 0042. Discharge time: 09:00. Arrival time: 4:15 PM.")
        assert answer(gw, "visit-2", "arrival_time").evidence == VisitFieldProposal(
            "current", "Arrival time: 4:15 PM", "16:15"
        )
        exact = VisitFieldProposal("current", "Arrival time: 4:15 PM", "16:15")
        assert answer(gw, "visit-2", "arrival_time", proposal=exact).evidence == exact
        assert answer(gw, "visit-2", "return_locker_code").evidence.extracted_value == "0042"
        wrong_proposals = [
            VisitFieldProposal("older", "Arrival time: 09:00", "09:00"),
            VisitFieldProposal("current", "Discharge time: 09:00", "09:00"),
            VisitFieldProposal("current", "Arrival time: 4:15 PM", "04:15"),
            VisitFieldProposal("current", "Arrival time: 5:15 PM", "17:15"),
            VisitFieldProposal("current", "4:15 PM", "16:15"),
        ]
        for proposal in wrong_proposals:
            assert answer(gw, "visit-2", "arrival_time", proposal=proposal).status == "UNVERIFIED"
        assert answer(gw, "visit-2", "arrival_time", budget=1).status == "UNVERIFIED"
        assert answer(gw, "visit-3", "arrival_time").status == "NO_RECORD"
        assert answer(gw, "visit-2", "arrival_time", valid_day=0).status == "NO_RECORD"
    finally:
        gw.close()


def test_visit_field_respects_recorded_time_for_backdated_corrections():
    gw = MemoryGateway(embed_backend="hashed")
    try:
        put(gw, "v", "first", "Arrival time: 09:00.", field="arrival_time")
        gw.propose_revision(
            **ACTOR, supersedes_id="first", kind="observation", csu_id="corrected",
            body="Arrival time: 10:30.", slot=visit_field_slot("v", "arrival_time"),
            valid_from=day_to_iso(1), tx_from=day_to_iso(2),
        )
        assert answer(gw, "v", "arrival_time", valid_day=1, recorded_day=1).evidence.extracted_value == "09:00"
        assert answer(gw, "v", "arrival_time", valid_day=1, recorded_day=2).evidence.extracted_value == "10:30"
    finally:
        gw.close()


@pytest.mark.parametrize(
    "field, body, value",
    [
        ("pickup_time", "Pickup ka time record nahi hua.", None),
        ("pickup_time", "Pickup ka time: 9:30 AM.", "09:30"),
        ("arrival_time", "Patient 4:15 PM ko ward mein shift hua.", None),
        ("arrival_time", "Arrival time: 25:99.", None),
        ("arrival_time", "Arrival time: 12:00 AM.", "00:00"),
        ("arrival_time", "Arrival time: 12:00 PM.", "12:00"),
        ("arrival_time", "Arrival time: 09:00 and 16:00.", None),
        ("blood_pressure", "Pulse: 72 bpm; BP: 120/80.", "120/80"),
        ("blood_pressure", "Pulse: 72 bpm.", None),
        ("blood_pressure", "BP: 72.", None),
        ("symptoms", "Symptoms: explicitly absent.", "EXPLICITLY_ABSENT"),
        ("symptoms", "Symptoms: present.", "PRESENT"),
        ("symptoms", "Symptoms: not mentioned.", "NOT_MENTIONED"),
    ],
)
def test_only_a_valid_value_bound_to_that_field_is_returned(field, body, value):
    gw = MemoryGateway(embed_backend="hashed")
    try:
        put(gw, "v", "evidence", body)
        result = answer(gw, "v", field)
        if value is None:
            assert result.status == "UNVERIFIED" and result.evidence is None
        else:
            assert result.status == ("NO_RECORD" if value == "NOT_MENTIONED" else "SUPPORTED")
            assert result.evidence.extracted_value == value
            assert result.evidence.verbatim_quote in body
    finally:
        gw.close()


def test_conflict_restricted_evidence_and_legacy_notes_do_not_become_answers():
    gw = MemoryGateway(embed_backend="hashed")
    try:
        put(gw, "same", "one", "Arrival time: 09:00.")
        put(gw, "same", "two", "Arrival time: 10:00.")
        assert answer(gw, "same", "arrival_time").status == "UNVERIFIED"
        put(gw, "restricted", "private", "Arrival time: 09:00.", sensitivity="mental_health")
        blocked = answer(gw, "restricted", "arrival_time")
        assert blocked.status == "UNVERIFIED" and blocked.evidence is None
        ts = day_to_iso(1)
        gw.observe(**ACTOR, kind="observation", body="Arrival time: 05:00.", valid_from=ts, tx_from=ts)
        assert answer(gw, "unmapped", "arrival_time").status == "UNVERIFIED"
    finally:
        gw.close()


def test_visit_ingestion_binds_trusted_scope_and_retries_idempotently():
    gw = MemoryGateway(single_patient_id="synthetic", embed_backend="hashed")
    ts = day_to_iso(1)
    try:
        event = {
            "agent": "clin", "role": "clinician", "purpose": "care_planning",
            "patient_id": "synthetic", "valid_from": ts, "tx_from": ts,
            "raw_text": "Visit ID: visit-1. Arrival time: 16:15. Discharge time: 18:00.",
        }
        with pytest.raises(ValueError, match="trusted visit ID"):
            ingest_event(gw, {**event, "visit_id": "visit-1"}, mode="visit_note")
        first = ingest_event(gw, event, mode="visit_note", visit_id="visit-2")
        retry = ingest_event(gw, event, mode="visit_note", visit_id="visit-2")
        assert first.accepted and retry.written_ids == first.written_ids
        assert gw.store.conn.execute("SELECT COUNT(*) FROM csu").fetchone()[0] == 1
        result = answer(gw, "visit-2", "arrival_time")
        assert result.evidence == VisitFieldProposal(first.written_ids[0], "Arrival time: 16:15", "16:15")
        assert answer(gw, "visit-1", "arrival_time").status == "NO_RECORD"
    finally:
        gw.close()
