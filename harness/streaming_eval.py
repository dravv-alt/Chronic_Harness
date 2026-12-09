"""One hand-authored six-month trajectory through the public, authenticated API."""

import json
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from .api import application
from .auth import token
from .db import database, meta, transaction
from .memory import initialize


def evaluate_stream(output):
    patient = "six-month-replay"
    checks = []
    current_day = 0
    with TemporaryDirectory() as tmp, ExitStack() as cleanup:
        engine = database("sqlite:///" + (Path(tmp) / "case.db").as_posix())
        cleanup.callback(engine.dispose)
        meta.create_all(engine)
        with transaction(engine, patient) as c:
            initialize(c, patient)
        with TestClient(application(engine)) as client:

            def request(role, path, body=None):
                url = f"/api/patients/{patient}/{path}"
                headers = {"Authorization": "Bearer " + token(patient, role)}
                return (
                    client.get(url, headers=headers)
                    if body is None
                    else client.post(url, headers=headers, json=body)
                )

            def post(role, path, body):
                response = request(role, path, body)
                response.raise_for_status()
                return response.json()

            def clock(at):
                nonlocal current_day
                post("reviewer", "clock", {"day": at})
                current_day = at

            def add(role, id_, kind, category, body, **other):
                return post(
                    role,
                    "events",
                    dict(
                        id=id_,
                        kind=kind,
                        category=category,
                        effective=current_day,
                        body=body,
                    )
                    | other,
                )

            def context(role="coordination", **query):
                return post(role, "context", {"text": "clinic booking"} | query)

            def ids(packet):
                return sorted(r["id"].split("/")[-1] for r in packet["items"])

            def check(name, observed, expected):
                checks.append(
                    dict(
                        day=current_day,
                        case=name,
                        observed=observed,
                        expected=expected,
                        passed=observed == expected,
                    )
                )

            def workspace():
                return request("reviewer", "workspace").json()

            clock(1)
            add(
                "monitoring",
                "condition",
                "condition",
                "condition",
                "Only use the documented clinic contact.",
            )
            add(
                "reviewer",
                "r1",
                "instruction",
                "schedule",
                "Clinic booking by telephone.",
                guard="condition",
            )
            check("initial version and condition", ids(context()), ["condition", "r1"])
            check("scope missing required condition", ids(context("triage")), [])
            clock(20)
            add(
                "triage",
                "missed",
                "report",
                "report",
                "Caregiver reports a missed visit.",
            )
            check(
                "report preserves author",
                next(
                    x["actor"]
                    for x in workspace()["timeline"]
                    if x["id"].endswith("/missed")
                ),
                "triage",
            )
            before = len(workspace()["timeline"])
            check(
                "unrelated hypothetical has no support",
                ids(context("triage", text="imaginary condition ZZZ")),
                [],
            )
            check("asking changes no assertions", len(workspace()["timeline"]), before)
            clock(30)
            add(
                "reviewer",
                "exception",
                "condition",
                "condition",
                "Documented temporary clinic exception.",
            )
            add(
                "reviewer",
                "r1b",
                "instruction",
                "schedule",
                "Clinic booking under temporary arrangement.",
                target="r1",
                guard="condition",
                qualifiers=[
                    dict(
                        evidence="exception",
                        relation="temporary-exception",
                        until_day=50,
                    )
                ],
            )
            packet = context()
            check(
                "authorized complete temporary exception",
                ids(packet),
                ["condition", "exception", "r1b"],
            )
            check(
                "documented expiry is explicit",
                next(
                    r["qualifiers"][0]["until_day"]
                    for r in packet["items"]
                    if "qualifiers" in r
                ),
                50,
            )
            clock(45)
            add(
                "monitoring",
                "reading",
                "observation",
                "observation",
                "Diary collection recorded at the visit.",
            )
            check(
                "monitoring can retrieve its observation",
                ids(context("monitoring", text="diary")),
                ["reading"],
            )
            clock(60)
            for i in range(32):
                add(
                    "monitoring",
                    f"noise-{i}",
                    "condition",
                    "condition",
                    "Clinic booking register reviewed.",
                )
            check(
                "complete after adjacent noise",
                ids(context()),
                ["condition", "exception", "r1b"],
            )
            check("whole-bundle budget abstention", ids(context(budget=10)), [])
            clock(90)
            add(
                "monitoring",
                "new-rule",
                "condition",
                "condition",
                "Only use the confirmed booking channel.",
                effective=85,
            )
            add(
                "reviewer",
                "r2",
                "instruction",
                "schedule",
                "Clinic booking instruction corrected.",
                effective=85,
                target="r1b",
                guard="new-rule",
            )
            clock(100)
            last = next(
                d for d in workspace()["deliveries"] if d["role"] == "coordination"
            )
            check("agent still holds superseded version", last["stale"], True)
            check(
                "last delivered version is traceable",
                last["delivered"].split("/")[-1],
                "r1b",
            )
            clock(120)
            check(
                "belief before late correction",
                ids(context(effective=86, known=89)),
                ["condition", "exception", "r1b"],
            )
            check(
                "retrospective correction",
                ids(context(effective=86, known=90)),
                ["new-rule", "r2"],
            )
            check("current live handoff", ids(context()), ["new-rule", "r2"])
            check(
                "agent checkpoint refreshed",
                workspace()["deliveries"][0]["stale"],
                False,
            )
            clock(150)
            add(
                "triage",
                "old-quote",
                "report",
                "report",
                "Caregiver repeats the earlier appointment.",
                target="r1",
            )
            check("discrepancy opens", len(workspace()["conflicts"]), 1)
            check(
                "triage cannot resolve discrepancy",
                request(
                    "triage", "conflicts/old-quote/resolve?active=r2", {}
                ).status_code,
                403,
            )
            clock(180)
            receipt = post("reviewer", "evidence/exception/delete", {})["decision"]
            check(
                "historical claim withheld after governing deletion",
                ids(context(effective=45, known=45)),
                [],
            )
            check(
                "unaffected current instruction survives",
                ids(context()),
                ["new-rule", "r2"],
            )
            check(
                "deletion actor is attributable",
                request("reviewer", "audit?decision=" + receipt).json()[0]["actor"],
                "reviewer",
            )
    dest = Path(output)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "streaming.json").write_text(
        json.dumps({"trajectory_days": 180, "checks": checks}, indent=2),
        encoding="utf8",
    )
    errors = [c["case"] for c in checks if not c["passed"]]
    if errors:
        raise RuntimeError("Streaming checks failed: " + ", ".join(errors))
    return len(checks)
