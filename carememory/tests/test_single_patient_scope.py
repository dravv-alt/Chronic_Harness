import pytest

from carememory.gateway import MemoryGateway
from carememory.ingest.validate import ingest_event
from carememory.models import day_to_iso


def test_bound_gateway_accepts_multiple_agents_for_one_patient():
    gateway = MemoryGateway(single_patient_id="patient-a", embed_backend="hashed")
    timestamp = day_to_iso(1)
    try:
        gateway.observe(
            agent="clin", role_name="clinician", purpose="care_planning",
            patient_id="patient-a", kind="observation", body="Synthetic follow-up note",
            valid_from=timestamp, tx_from=timestamp, csu_id="note",
        )
        request = dict(agent="ds", role_name="decision_support", purpose="care_planning",
                       query="follow-up note", t=timestamp, x=timestamp)
        assert gateway.assemble(**request, patient_id="patient-a").manifest.included_ids == ["note"]
        with pytest.raises(PermissionError, match="installation patient"):
            gateway.assemble(**request, patient_id="patient-b")
        with pytest.raises(PermissionError, match="installation patient"):
            gateway.grant_consent(patient_id="patient-b", purposes=["care_planning"],
                                  sensitivities=["mental_health"], granted_tx=timestamp)
        with pytest.raises(PermissionError, match="installation patient"):
            ingest_event(gateway, {"patient_id": "patient-b"})
    finally:
        gateway.close()


def test_bound_gateway_rejects_an_existing_incompatible_store(tmp_path):
    path = tmp_path / "memory.db"
    gateway = MemoryGateway(path, single_patient_id="patient-b", embed_backend="hashed")
    try:
        gateway.grant_consent(patient_id="patient-b", purposes=["care_planning"],
                              sensitivities=["mental_health"], granted_tx=day_to_iso(1))
    finally:
        gateway.close()
    with pytest.raises(ValueError, match="configured patient"):
        MemoryGateway(path, single_patient_id="patient-a", embed_backend="hashed")
