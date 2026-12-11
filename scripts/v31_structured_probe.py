"""Exercise structured assessment with a governed synthetic value across time."""

import json

from carememory.gateway import MemoryGateway
from carememory.models import day_to_iso


def main():
    gateway = MemoryGateway(":memory:", embed_backend="hashed")
    actor = {"agent": "author", "role_name": "clinician",
             "purpose": "care_planning", "patient_id": "synthetic"}

    def observe(csu_id, kind, body, day, **kwargs):
        now = day_to_iso(day)
        return gateway.observe(**actor, csu_id=csu_id, kind=kind, body=body,
                               valid_from=now, tx_from=now, **kwargs)

    def assess(t, x, budget=800):
        packet = gateway.assemble(**actor, query="follow-up messaging format",
                                  t=day_to_iso(t), x=day_to_iso(x), budget=budget,
                                  requested_slots=["follow_up:format", "follow_up:time"])
        return {"sufficiency": packet.sufficiency, "ids": packet.manifest.included_ids,
                "witnesses": [w.predicate_triggered for w in packet.manifest.witnesses]}

    try:
        observe("condition", "condition", "Confirm messaging format only within the tested threshold.", 1,
                payload_extra={"predicate": {"observable": "synthetic_metric", "operator": ">",
                                              "threshold": 5, "unit": "units"}})
        observe("format", "observation", "Follow-up messaging format is large print.", 1,
                slot="follow_up:format", edges_in=[("condition", "CONDITION_ON")],
                payload_extra={"normalized_value": "large print"})
        observe("reading", "device_reading", "Synthetic metric was 4 units.", 3,
                payload_extra={"observable": "synthetic_metric", "value": 4, "unit": "units"})
        results = {
            "before_reading": assess(2, 2),
            "after_reading": assess(4, 4),
            "earlier_valid_time_with_later_recorded_time": assess(2, 4),
            "budget_one": assess(4, 4, budget=1),
        }
        observe("competing_format", "observation", "Follow-up messaging format is audio.", 5,
                slot="follow_up:format", payload_extra={"normalized_value": "audio"})
        results["competing_values"] = assess(6, 6)
        print(json.dumps(results, indent=2))
    finally:
        gateway.close()


if __name__ == "__main__":
    main()
