from carememory.gateway import MemoryGateway
from carememory.models import day_to_iso
from carememory.reader import answer_from_packet


def test_reader_withholds_a_missing_value_and_keeps_documented_negatives():
    gateway = MemoryGateway(embed_backend="hashed")
    caller = dict(agent="clin", role_name="clinician", purpose="care_planning", patient_id="synthetic")
    timestamp = day_to_iso(1)
    try:
        gateway.observe(**caller, kind="observation", csu_id="note",
                        body="The arrival time was not recorded. Vehicle access was refused.",
                        valid_from=timestamp, tx_from=timestamp)
        packet = gateway.assemble(**caller, t=timestamp, x=timestamp, query="arrival time vehicle access")
        grouped = answer_from_packet(
            packet, ["What was the arrival time?", "Was vehicle access allowed?"],
            lambda _: '[{"evidence_id":"note","excerpt":"arrival time was not recorded"},'
                      '{"evidence_id":"note","excerpt":"Vehicle access was refused"}]',
        )
        assert [item.excerpt if item else None for item in grouped.excerpts] == [
            None, "Vehicle access was refused",
        ]
        assert grouped.absence_evidence[0].evidence_id == "note"

        outputs = iter((
            '{"has_concrete_value":false,"evidence_id":null,"extracted_value":null}',
            '{"has_concrete_value":true,"evidence_id":"note","extracted_value":"Vehicle access was refused"}',
            '{"has_concrete_value":true,"evidence_id":"note","extracted_value":"10:30"}',
        ))
        classified = answer_from_packet(
            packet, ["What was the arrival time?", "Was vehicle access allowed?", "When was pickup?"],
            lambda _: next(outputs), require_concrete_value=True,
        )
        assert classified.excerpts[0] is None
        assert classified.excerpts[1].excerpt == "Vehicle access was refused"
        assert classified.excerpts[2] is None and classified.invalid_response
    finally:
        gateway.close()
