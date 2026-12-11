import hmac
from fastapi import FastAPI, Header, HTTPException, Query as Param
from sqlalchemy import desc, select

from . import memory as m
from .auth import token
from .db import audit, conflicts, database, events, grants, rows, tasks, transaction
from .types import Clock, Event, Grant, Query, ROLES


def application(engine=None):
    engine = engine if engine is not None else database()
    app = FastAPI(title="Care Ledger • synthetic research workspace")

    def run(patient, authorization, roles, operation, action):
        bearer = (authorization or "").removeprefix("Bearer ")
        role = next(
            (r for r in ROLES if hmac.compare_digest(bearer, token(patient, r))), None
        )
        if role is None:
            raise HTTPException(401, "A valid patient-scoped demo key is required")
        error = None
        with transaction(engine, patient) as conn:
            if role not in roles or not m.enabled(conn, patient, role):
                error = m.Fault(403, "Outside assigned scope")
            else:
                try:
                    with conn.begin_nested():
                        result = action(conn, role)
                except m.Fault as exc:
                    error = exc
            if error:
                decision = m.receipt(
                    conn, patient, role, operation, "denied or invalid request"
                )
        if error:
            raise HTTPException(
                error.status, {"message": str(error), "decision": decision}
            )
        return result

    root = "/api/patients/{patient}"
    auth = Header(default="")

    @app.get("/health")
    def health():
        with engine.connect() as conn:
            conn.execute(select(events.c.id).limit(1))
        return {"status": "ready"}

    @app.post(root + "/events")
    def post(patient: str, event: Event, authorization: str = auth):
        return run(
            patient,
            authorization,
            ROLES,
            "ingest",
            lambda c, r: m.ingest(c, patient, r, event),
        )

    @app.post(root + "/context")
    def context(patient: str, query: Query, authorization: str = auth):
        return run(
            patient,
            authorization,
            ROLES,
            "context",
            lambda c, r: m.assemble(c, patient, r, query, track=True),
        )

    @app.post(root + "/compare")
    def compare(patient: str, query: Query, authorization: str = auth):
        def replay(c, r):
            if not m.enabled(c, patient, "coordination"):
                return reject()
            result = {
                method: m.assemble(c, patient, "coordination", query, method)
                for method in ("bm25", "governed")
            }
            m.receipt(
                c,
                patient,
                r,
                "compare",
                "reviewer replay using coordination grant",
                [v["decision"] for v in result.values()],
            )
            return result

        return run(patient, authorization, {"reviewer"}, "compare", replay)

    def reject():
        raise m.Fault(403, "Preview grant unavailable")

    @app.get(root + "/workspace")
    def workspace(patient: str, authorization: str = auth):
        def inspect(c, r):
            is_reviewer = r == "reviewer"
            snap = m.snapshot(c, patient, m.day(c, patient), m.day(c, patient))
            authorized = {k for k, v in snap.items() if m.readable(v, r)}
            edges = m.dependencies(c, patient)
            complete = {
                k
                for k in authorized
                if set(m.requirements(snap[k], edges)) <= authorized
            }
            if not is_reviewer:
                packet = m.assemble(
                    c, patient, r, Query(mode="current", budget=512), track=True
                )
                complete.intersection_update(item["id"] for item in packet["items"])
            decision = m.receipt(
                c,
                patient,
                r,
                "workspace",
                "purpose-scoped inspection",
                sorted(complete),
            )
            return {
                "day": m.day(c, patient),
                "deliveries": (
                    m.delivery_status(c, patient, snap, complete) if is_reviewer else []
                ),
                "role": r,
                "purpose": ROLES[r][0],
                "decision": decision,
                "timeline": [
                    m.evidence(snap[k])
                    | {
                        "guard": snap[k]["guard"],
                        "condition": " ".join(
                            [snap[snap[k]["guard"]]["body"]] if snap[k]["guard"] else []
                        )
                        + " ".join(
                            " "
                            + snap[e["evidence"]]["body"]
                            + (
                                f" (through day {e['until_day']})"
                                if e["until_day"] >= 0
                                else ""
                            )
                            for e in edges.get(k, [])
                        ),
                        "target": (
                            snap[k]["target"] if snap[k]["target"] in complete else ""
                        ),
                        "current": k in {x["id"] for x in m.current(snap)},
                    }
                    for k in sorted(
                        complete, key=lambda k: (snap[k]["recorded"], k), reverse=True
                    )
                    if snap[k]["kind"] != "report"
                    or not snap[k]["target"]
                    or snap[k]["target"] in complete
                ],
                "tasks": [
                    dict(t)
                    for t in rows(c, tasks, patient=patient)
                    if t["trigger_id"] in complete and r in {"coordination", "reviewer"}
                ],
                "conflicts": [
                    dict(f)
                    for f in rows(c, conflicts, patient=patient)
                    if is_reviewer and {f["reported"], f["current"]} <= complete
                ],
                "grants": (
                    [
                        dict(g) | {"categories": sorted(ROLES[g["role"]][1])}
                        for g in rows(c, grants, patient=patient)
                    ]
                    if is_reviewer
                    else []
                ),
            }

        return run(patient, authorization, ROLES, "workspace", inspect)

    @app.get(root + "/audit")
    def inspect_audit(patient: str, authorization: str = auth, decision: str = ""):
        def get(c, r):
            m.receipt(c, patient, r, "audit", "reviewer inspection")
            stmt = select(audit).where(audit.c.patient == patient)
            if decision:
                stmt = stmt.where(audit.c.id == decision)
            return [
                dict(x)
                for x in c.execute(
                    stmt.order_by(desc(audit.c.at)).limit(250)
                ).mappings()
            ]

        return run(patient, authorization, {"reviewer"}, "audit", get)

    @app.post(root + "/clock")
    def clock(patient: str, body: Clock, authorization: str = auth):
        return run(
            patient,
            authorization,
            {"reviewer"},
            "clock",
            lambda c, r: {"decision": m.advance(c, patient, body.day)},
        )

    @app.post(root + "/evidence/{event}/{operation}")
    def retention(patient: str, event: str, operation: str, authorization: str = auth):
        def change(c, r):
            if operation not in {"delete", "restrict"}:
                raise m.Fault(422, "Unknown operation")
            return {
                "decision": m.forget(
                    c, patient, r, m.key(patient, event), operation == "delete"
                )
            }

        return run(patient, authorization, {"reviewer"}, operation, change)

    @app.post(root + "/grants/{agent}")
    def grant(patient: str, agent: str, body: Grant, authorization: str = auth):
        def change(c, r):
            return {"decision": m.set_grant(c, patient, agent, body.enabled)}

        return run(patient, authorization, {"reviewer"}, "grant", change)

    @app.post(root + "/categories/{category}/{operation}")
    def category_retention(
        patient: str, category: str, operation: str, authorization: str = auth
    ):
        def change(c, r):
            if category not in ROLES["reviewer"][1] or operation not in {
                "restrict",
                "delete",
            }:
                raise m.Fault(422, "Invalid retention request")
            refs = [
                e["id"] for e in rows(c, events, patient=patient, category=category)
            ]
            for ref in refs:
                m.forget(c, patient, r, ref, operation == "delete")
            return {
                "affected": len(refs),
                "decision": m.receipt(
                    c,
                    patient,
                    r,
                    operation + " category",
                    "applied to existing category records",
                    refs,
                ),
            }

        return run(patient, authorization, {"reviewer"}, "category retention", change)

    @app.post(root + "/conflicts/{report}/resolve")
    def resolve(
        patient: str, report: str, active: str = Param(), authorization: str = auth
    ):
        def change(c, r):
            identity = m.key(patient, report) + "~" + m.key(patient, active)
            if not rows(c, conflicts, id=identity, patient=patient):
                raise m.Fault(404, "Unknown discrepancy")
            snap = m.snapshot(c, patient, m.day(c, patient), m.day(c, patient))
            edges = m.dependencies(c, patient)
            relevant = [m.key(patient, report), m.key(patient, active)]
            for ref in relevant:
                if any(
                    not m.readable(snap[k], r)
                    for k in [ref, *m.requirements(snap[ref], edges)]
                ):
                    raise m.Fault(409, "Evidence unavailable for review")
            c.execute(
                conflicts.update()
                .where(conflicts.c.id == identity)
                .values(state="resolved")
            )
            c.execute(
                tasks.update()
                .where(
                    tasks.c.trigger_id == m.key(patient, active),
                    tasks.c.state == "waiting",
                )
                .values(state="pending")
            )
            return {
                "decision": m.receipt(
                    c, patient, r, "resolve", "documented version confirmed", [identity]
                )
            }

        return run(patient, authorization, {"reviewer"}, "resolve", change)

    @app.post(root + "/preview/{agent}")
    def preview(patient: str, agent: str, authorization: str = auth):
        def issue(c, r):
            if agent not in ROLES or not m.enabled(c, patient, agent):
                return reject()
            return {
                "token": token(patient, agent),
                "decision": m.receipt(
                    c, patient, r, "preview", "issued scoped demo identity", [agent]
                ),
            }

        return run(patient, authorization, {"reviewer"}, "preview", issue)

    return app


app = application()
