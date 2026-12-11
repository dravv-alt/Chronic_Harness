"""Reproduce three boundary transitions identified by the source audit."""

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_REPO_ROOT / "careledger"), str(_REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fastapi.testclient import TestClient
from harness.api import application
from harness.auth import token
from harness.db import conflicts, database, meta, rows, tasks, transaction
from harness.memory import advance, claim, finish
from harness.scenario import load
from harness.worker import drain


def main():
    e = database("sqlite://")
    meta.create_all(e)
    findings = {}
    with TestClient(application(e)) as client:

        def post(patient, route, data=None):
            return client.post(
                f"/api/patients/{patient}/{route}",
                headers={"Authorization": "Bearer " + token(patient, "reviewer")},
                json=data or {},
            )

        p = "expiry"
        load(e, p)
        with transaction(e, p) as c:
            advance(c, p, 90)
            lease = claim(c, p, wall=0)
            finish(c, p, *lease)
            state = rows(c, tasks, id=lease[0])[0]["state"]
            assert state == "cancelled"
            findings["expired_unreclaimed_finish"] = {
                "attempt": lease[1],
                "result": state,
            }
        p = "requeue"
        load(e, p)
        route = "conflicts/quotation/resolve?active=amended"
        post(p, route).raise_for_status()
        post(p, "clock", {"day": 96}).raise_for_status()
        drain(e, p)
        with e.connect() as c:
            prior = rows(c, tasks, id=p + "/amended")[0]
        post(p, route).raise_for_status()
        with e.connect() as c:
            following = rows(c, tasks, id=p + "/amended")[0]["state"]
        assert (prior["reason"], following) == (
            "governing evidence requires review",
            "pending",
        )
        findings["repeat_resolution"] = {
            "before": prior["state"],
            "before_reason": prior["reason"],
            "after": following,
        }
        p = "withdrawal"
        load(e, p, seed=8)
        post(p, "evidence/quotation/delete").raise_for_status()
        post(p, "clock", {"day": 96}).raise_for_status()
        drain(e, p)
        status = post(p, route).status_code
        with e.connect() as c:
            state = rows(c, conflicts, patient=p)[0]["state"]
            task = rows(c, tasks, id=p + "/amended")[0]
        assert (status, state, task["reason"]) == (
            409,
            "open",
            "unresolved discrepancy",
        )
        findings["deletion_during_conflict"] = {
            "review_response": status,
            "conflict": state,
            "task": task["state"],
            "reason": task["reason"],
        }
    e.dispose()
    out = Path("careledger/evidence/state-transitions.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(findings, indent=2), encoding="utf8")
    print(json.dumps(findings, indent=2))


if __name__ == "__main__":
    main()
