"""Synthetic, evaluator-only V3.1 Phase 0 reproductions."""
import json
import sqlite3

from carememory.audit import audit_append, audit_verify
from carememory.conflicts import check_stale_basis
from carememory.gateway import MemoryGateway
from carememory.ingest.validate import validate_and_commit
from carememory.models import day_to_iso


def observe(gw, patient, cid, **kwargs):
    return gw.observe(agent="clin", role_name="clinician", purpose="care_planning",
                      patient_id=patient, kind="observation", body="synthetic shared topic",
                      valid_from=day_to_iso(1), tx_from=day_to_iso(1), csu_id=cid, **kwargs)


def isolation(rel):
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    observe(gw, "patient-b", "other", payload_extra={"normalized_value": "secret-b"})
    observe(gw, "patient-a", "target", edges_in=[("other", rel)])
    result = gw.assemble(agent="clin", role_name="clinician", purpose="care_planning",
                         patient_id="patient-a", query="synthetic shared topic",
                         t=day_to_iso(2), x=day_to_iso(2), budget=800)
    ids = result.manifest.included_ids
    gw.close()
    return {"other_patient_id_disclosed": "other" in ids, "returned_ids": ids}


def replay():
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    a = observe(gw, "patient-a", "same", operation_id="op", payload_extra={"normalized_value": "one"})
    b = observe(gw, "patient-a", "same", operation_id="op", payload_extra={"normalized_value": "two"})
    gw.close()
    return {"first_id": a["csu_id"], "changed_payload_accepted_as_replay": b.get("idempotent_replay", False)}


def future_basis():
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    gw.observe(agent="clin", role_name="clinician", purpose="care_planning", patient_id="patient-a",
               kind="observation", body="future observation", valid_from=day_to_iso(10),
               tx_from=day_to_iso(1), csu_id="future")
    ok, details = check_stale_basis(gw.store.conn, "patient-a", ["future"], day_to_iso(2), day_to_iso(2))
    gw.close()
    return {"future_valid_basis_accepted": ok, "details": details}


def partial_ingestion():
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    proposal = {"csus": [{"local_id": "duplicate", "kind": "observation", "body": "first synthetic note", "valid_from": day_to_iso(1)},
                         {"local_id": "duplicate", "kind": "observation", "body": "second synthetic note", "valid_from": day_to_iso(1)}], "edges": []}
    error = None
    try:
        validate_and_commit(gw, patient_id="patient-a", agent="clin", role_name="clinician",
                            purpose="care_planning", raw_text="synthetic input", proposed_payload=proposal,
                            tx_from=day_to_iso(1))
    except Exception as exc:
        error = type(exc).__name__ + ": " + str(exc)
    count = gw.store.conn.execute("SELECT COUNT(*) FROM csu WHERE patient_id=?", ("patient-a",)).fetchone()[0]
    gw.close()
    return {"error": error, "committed_rows": count}


def audit():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE audit (seq INTEGER PRIMARY KEY, ts TEXT, body TEXT, prev_hash TEXT, entry_hash TEXT)")
    audit_append(db, "t1", {"event": "one"})
    audit_append(db, "t2", {"event": "two"})
    db.execute("UPDATE audit SET ts='changed' WHERE seq=1")
    timestamp = audit_verify(db)
    db.execute("DELETE FROM audit WHERE seq=2")
    tail = audit_verify(db)
    db.close()
    return {"timestamp_tamper_verified": timestamp, "tail_removal_verified": tail}


if __name__ == "__main__":
    results = {}
    for name, fn in [("hard_cross_patient", lambda: isolation("CONDITION_ON")),
                     ("soft_cross_patient", lambda: isolation("ELABORATES")),
                     ("changed_payload_replay", replay), ("future_basis", future_basis),
                     ("partial_ingestion", partial_ingestion), ("audit_integrity", audit)]:
        try:
            results[name] = fn()
        except Exception as exc:
            results[name] = {"probe_error": type(exc).__name__ + ": " + str(exc)}
    print(json.dumps(results, indent=2))
