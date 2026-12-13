from importlib import import_module

from carememory.gateway import MemoryGateway
from carememory.models import day_to_iso


def test_explicit_slots_reserve_complete_bundles_before_optional_notes(monkeypatch):
    gw = MemoryGateway(embed_backend="hashed")
    gw.embedder = None
    actor = dict(agent="clin", role_name="clinician", purpose="care_planning", patient_id="synthetic")
    ts = day_to_iso(1)

    def record(csu_id, body, **fields):
        gw.observe(**actor, csu_id=csu_id, body=body, valid_from=ts, tx_from=ts,
                   kind=fields.pop("kind", "observation"), **fields)

    try:
        record("guard", "Use the confirmed entrance only.", kind="condition")
        record("location", "Visit entrance is east lobby.", kind="order",
               slot="visit:location", payload_extra={"normalized_value": "east lobby"},
               edges_in=[("guard", "CONDITION_ON")])
        record("time", "Confirmed arrival time is 10:30.", slot="visit:time",
               payload_extra={"normalized_value": "10:30"})
        record("extra", "Visit context " + "routine discussion with the coordinator. " * 3)
        module = import_module("carememory.assemble")
        monkeypatch.setattr(module, "fts_search",
                            lambda *a, **kw: [("extra", 20.0), ("location", 0.1), ("time", 0.05)])
        args = dict(actor, query="visit entrance and arrival time", t=ts, x=ts)
        reference = gw.assemble(**args, budget=800)
        required = {"location", "time"}
        budget = sum(b.tokens for b in reference.bundles if required & set(b.member_ids))
        assert budget > 0
        baseline = gw.assemble(**args, budget=budget)
        assert not required <= set(baseline.manifest.included_ids)

        packet = gw.assemble(**args, budget=budget, requested_slots=["visit:location", "visit:time"])
        assert packet.sufficiency["status"] == "supported"
        assert set(packet.manifest.included_ids) == {"guard", "location", "time"}
        assert packet.manifest.used_tokens <= budget
        short = gw.assemble(**args, budget=budget - 1, requested_slots=["visit:location", "visit:time"])
        assert short.sufficiency["status"] != "supported"
        assert ("guard" in short.manifest.included_ids) or ("location" not in short.manifest.included_ids)
    finally:
        gw.close()
