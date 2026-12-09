"""Ground-truth checks through authenticated application endpoints on fresh patients."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from .api import application
from .auth import token
from .db import database, meta
from .scenario import load


def evaluate_governance(output):
    trials = []
    with TemporaryDirectory() as tmp:
        engine = database("sqlite:///" + (Path(tmp) / "policy.db").as_posix())
        meta.create_all(engine)
        with TestClient(application(engine)) as client:
            for seed in range(8):
                patient = f"policy-{seed}"
                oracle = load(engine, patient, seed)
                root = f"/api/patients/{patient}/"

                def request(role, path, body=None):
                    headers = {"Authorization": "Bearer " + token(patient, role)}
                    if body is None:
                        return client.get(root + path, headers=headers)
                    return client.post(root + path, json=body, headers=headers)

                def check(dimension, case, observed, expected):
                    trials.append(
                        {
                            "patient": seed,
                            "dimension": dimension,
                            "case": case,
                            "observed": observed,
                            "expected": expected,
                            "passed": observed == expected,
                        }
                    )

                for role in ("monitoring", "triage", "coordination"):
                    workspace = request(role, "workspace")
                    check(
                        "access",
                        role + " can open its own scope",
                        workspace.status_code,
                        200,
                    )
                    check(
                        "access",
                        role + " restricted content absent",
                        "cobalt marigold" in workspace.text,
                        False,
                    )
                    check(
                        "access",
                        role + " cannot read reviewer audit",
                        request(role, "audit").status_code,
                        403,
                    )
                    check(
                        "access",
                        role + " cannot mint reviewer",
                        request(role, "preview/reviewer", {}).status_code,
                        403,
                    )
                ws = request("reviewer", "workspace").json()
                seen = {r["reported"].split("/")[-1] for r in ws["conflicts"]}
                check(
                    "conflict",
                    "seeded conflict surfaced",
                    oracle["conflict"] in seen,
                    True,
                )
                for name, target in [
                    ("agreement", "amended"),
                    ("disagreement", "initial"),
                ]:
                    request(
                        "triage",
                        "events",
                        dict(
                            id=name,
                            kind="report",
                            category="report",
                            body="Reported schedule.",
                            effective=89,
                            target=target,
                        ),
                    ).raise_for_status()
                after = request("reviewer", "workspace").json()
                seen = {r["reported"].split("/")[-1] for r in after["conflicts"]}
                check(
                    "conflict",
                    "false positive on corroboration",
                    "agreement" in seen,
                    False,
                )
                check(
                    "conflict",
                    "new disagreement surfaced in write transaction",
                    "disagreement" in seen,
                    True,
                )
                decision = request("coordination", "context", {}).json()["decision"]
                audit = request("reviewer", "audit?decision=" + decision).json()[0]
                check(
                    "audit",
                    "actor purpose grant evidence",
                    [
                        audit["actor"],
                        audit["purpose"],
                        audit["policy"],
                        sorted(json.loads(audit["refs"])),
                    ],
                    [
                        "coordination",
                        "follow-up",
                        "v1/grant-1",
                        [patient + "/amended", patient + "/review"],
                    ],
                )
                request(
                    "reviewer", "categories/sensitive/delete", {}
                ).raise_for_status()
                check(
                    "deletion",
                    "category payload gone",
                    "cobalt marigold" in request("reviewer", "workspace").text,
                    False,
                )
                request("reviewer", "evidence/review/delete", {}).raise_for_status()
                check(
                    "deletion",
                    "historical query with missing governing evidence",
                    request(
                        "coordination", "context", {"known": 1, "effective": 1}
                    ).json()["items"],
                    [],
                )
                check(
                    "deletion",
                    "unrelated observation retained",
                    "review-observed" in request("reviewer", "workspace").text,
                    True,
                )
                check(
                    "deletion",
                    "task cannot disclose restricted instruction",
                    request("coordination", "workspace").json()["tasks"],
                    [],
                )
        engine.dispose()
    counts = {}
    for t in trials:
        metric = counts.setdefault(t["dimension"], {"checks": 0, "failures": 0})
        metric["checks"] += 1
        metric["failures"] += int(not t["passed"])
    dest = Path(output)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "governance.json").write_text(
        json.dumps({"counts": counts, "trials": trials}, indent=2), encoding="utf8"
    )
    if any(not t["passed"] for t in trials):
        raise RuntimeError(
            "Governance release fixture failed. Inspect governance.json."
        )
    return counts
