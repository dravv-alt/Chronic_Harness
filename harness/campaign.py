"""Multi-year simulation with revisions, delayed posting, restarts and grant changes."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from . import memory as m
from .db import database, meta, outbox, rows, tasks, transaction
from .types import Event, Query
from .worker import drain


def run_campaign(output, months=(6, 12, 24)):
    results = []
    for horizon in months:
        with TemporaryDirectory() as tmp:
            engine = database("sqlite:///" + (Path(tmp) / "long.db").as_posix())
            meta.create_all(engine)
            patient = f"synthetic-{horizon}m"
            with transaction(engine, patient) as c:
                m.initialize(c, patient)
                due_day = horizon * 30 - 5
                m.ingest(
                    c,
                    patient,
                    "reviewer",
                    Event(
                        id="recall-channel",
                        kind="condition",
                        category="condition",
                        effective=0,
                        body="Documented permission for a clinic telephone recall remains active.",
                    ),
                )
                m.ingest(
                    c,
                    patient,
                    "reviewer",
                    Event(
                        id="recall",
                        kind="instruction",
                        category="schedule",
                        effective=0,
                        body="Coordinate the longitudinal kidney-clinic recall.",
                        guard="recall-channel",
                        due=due_day,
                    ),
                )
                m.ingest(
                    c,
                    patient,
                    "reviewer",
                    Event(
                        id="old-handoff",
                        kind="instruction",
                        category="schedule",
                        effective=0,
                        body="Arrange the original records handoff.",
                        guard="recall-channel",
                        due=due_day,
                    ),
                )
            expected_effects = {m.key(patient, "recall")}
            checks = []
            for month in range(horizon):
                start = month * 30
                name = f"plan-{month}"
                rule = f"rule-{month}"
                prior = f"plan-{month-1}" if month else ""
                blocked = month % 5 == 1
                revoked = month % 6 == 3
                with transaction(engine, patient) as c:
                    m.advance(c, patient, start + 3)
                    if month == horizon // 2:
                        m.ingest(
                            c,
                            patient,
                            "reviewer",
                            Event(
                                id="handoff-withdrawn",
                                kind="instruction",
                                category="schedule",
                                effective=start,
                                body="Records handoff withdrawn by the coordinator.",
                                target="old-handoff",
                            ),
                        )
                    m.ingest(
                        c,
                        patient,
                        "monitoring",
                        Event(
                            id=rule,
                            kind="condition",
                            category="condition",
                            body="Review pending." if blocked else "Review complete.",
                            blocking=blocked,
                            effective=start,
                        ),
                    )
                    m.ingest(
                        c,
                        patient,
                        "reviewer",
                        Event(
                            id=name,
                            kind="instruction",
                            category="schedule",
                            body=f"Documented service follow-up for cycle {month+1}.",
                            effective=start,
                            guard=rule,
                            target=prior,
                            due=start + 25,
                        ),
                    )
                    for n in range(4):
                        m.ingest(
                            c,
                            patient,
                            "monitoring",
                            Event(
                                id=f"visit-{month}-{n}",
                                kind="observation",
                                category="observation",
                                body="Routine synthetic visit.",
                                effective=start,
                            ),
                        )
                    for effective, known, expected in [
                        (start, start + 2, prior),
                        (start, start + 3, name),
                    ]:
                        actual = m.assemble(
                            c,
                            patient,
                            "coordination",
                            Query(
                                text="service follow-up",
                                effective=effective,
                                known=known,
                            ),
                        )
                        ids = {r["id"] for r in actual["items"]}
                        expected_ids = (
                            {
                                m.key(patient, expected),
                                m.key(
                                    patient,
                                    rule if expected == name else f"rule-{month-1}",
                                ),
                            }
                            if expected
                            else set()
                        )
                        checks.append(ids == expected_ids)
                    m.advance(c, patient, start + 25)
                    if revoked:
                        m.set_grant(c, patient, "coordination", False)
                engine.dispose()  # force recovery from the on-disk record between visits
                drain(engine, patient)
                drain(engine, patient)
                if not blocked and not revoked:
                    expected_effects.add(m.key(patient, name))
                with transaction(engine, patient) as c:
                    if revoked:
                        m.set_grant(c, patient, "coordination", True)
            with transaction(engine, patient) as c:
                actual_effects = {r["id"] for r in rows(c, outbox, patient=patient)}
                recall = m.assemble(
                    c, patient, "coordination", Query(text="kidney-clinic recall")
                )
                recall_ids = {r["id"] for r in recall["items"]}
                recall_task = rows(c, tasks, id=m.key(patient, "recall"))[0]
                old_task = rows(c, tasks, id=m.key(patient, "old-handoff"))[0]
                recall_verified = (
                    recall_ids
                    == {m.key(patient, "recall"), m.key(patient, "recall-channel")}
                    and recall_task["state"] == "completed"
                    and old_task["state"] == "cancelled"
                    and rows(c, outbox, id=m.key(patient, "recall"))[0]["day"]
                    == due_day
                )
                history = m.assemble(c, patient, "coordination", Query(), "history")[
                    "tokens"
                ]
                bounded = m.assemble(
                    c, patient, "coordination", Query(text="service follow-up")
                )["tokens"]
                result = {
                    "months": horizon,
                    "day_zero_task_due_after_days": due_day,
                    "oldest_due_task_and_superseded_peer_verified": recall_verified,
                    "simulated_days": m.day(c, patient),
                    "temporal_checks": len(checks),
                    "temporal_failures": checks.count(False),
                    "expected_actions": len(expected_effects),
                    "unexpected_actions": len(actual_effects - expected_effects),
                    "missed_actions": len(expected_effects - actual_effects),
                    "history_tokens": history,
                    "governed_tokens": bounded,
                    "tasks": len(rows(c, tasks, patient=patient)),
                }
                results.append(result)
            engine.dispose()
    Path(output).mkdir(parents=True, exist_ok=True)
    (Path(output) / "long-horizon.json").write_text(
        json.dumps(results, indent=2), encoding="utf8"
    )
    if any(
        r["temporal_failures"]
        or r["missed_actions"]
        or r["unexpected_actions"]
        or not r["oldest_due_task_and_superseded_peer_verified"]
        for r in results
    ):
        raise RuntimeError(
            "Long-horizon release fixture failed. Inspect long-horizon.json."
        )
    return results
