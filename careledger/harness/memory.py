"""Deterministic, patient-serialized memory and task transitions."""

import hashlib
import json
import math
import re
import time
from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import select, text
from .db import deliveries

from .db import (
    audit,
    conflicts,
    events,
    grants,
    outbox,
    patients,
    qualifiers,
    rows,
    tasks,
)
from .types import ROLES, WRITE


class Fault(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def key(patient, suffix):
    return patient + "/" + suffix


def day(conn, patient):
    found = rows(conn, patients, id=patient)
    if not found:
        raise Fault(404, "Unknown synthetic trajectory")
    return found[0]["day"]


def initialize(conn, patient):
    if rows(conn, patients, id=patient):
        return False
    conn.execute(patients.insert().values(id=patient, day=0))
    for role in ROLES:
        conn.execute(
            grants.insert().values(
                id=key(patient, role),
                patient=patient,
                role=role,
                enabled=True,
                version=1,
            )
        )
    return True


def receipt(conn, patient, role, operation, reason, refs=()):
    identity = uuid4().hex
    grant = rows(conn, grants, id=key(patient, role))
    version = str(grant[0]["version"]) if grant else "none"
    conn.execute(
        audit.insert().values(
            id=identity,
            patient=patient,
            actor=role,
            purpose=ROLES.get(role, ("runtime",))[0],
            operation=operation,
            reason=reason,
            refs=json.dumps(list(refs)),
            day=day(conn, patient),
            policy="v1/grant-" + version,
            at=datetime.now(timezone.utc).isoformat(),
        )
    )
    return identity


def enabled(conn, patient, role):
    grant = rows(conn, grants, id=key(patient, role))
    return bool(grant and grant[0]["enabled"])


def set_grant(conn, patient, role, active):
    if role not in ROLES or role == "reviewer":
        raise Fault(422, "Unknown agent grant")
    conn.execute(
        grants.update()
        .where(grants.c.id == key(patient, role))
        .values(enabled=active, version=grants.c.version + 1)
    )
    if active and role == "coordination":
        conn.execute(
            tasks.update()
            .where(
                tasks.c.patient == patient,
                tasks.c.state == "waiting",
                tasks.c.reason == "authorization withdrawn",
            )
            .values(state="pending")
        )
    return receipt(
        conn, patient, "reviewer", "grant", "enabled" if active else "revoked", [role]
    )


def readable(event, role):
    return event["visibility"] == "available" and event["category"] in ROLES[role][1]


def snapshot(conn, patient, effective, known):
    statement = select(events).where(
        events.c.patient == patient,
        events.c.effective <= effective,
        events.c.recorded <= known,
    )
    return {r["id"]: r for r in conn.execute(statement).mappings()}


def topic_matches(conn, patient, query, visible):
    ignored = {
        "a",
        "an",
        "the",
        "to",
        "for",
        "is",
        "in",
        "of",
        "what",
        "was",
        "when",
        "my",
        "and",
        "how",
    }
    words = set(re.findall(r"\w+", query.lower())) - ignored
    if not words:
        return set()
    if conn.dialect.name == "postgresql":
        # Terms consist solely of word characters; the tsquery is a bound parameter.
        statement = text(
            """SELECT id FROM assertions WHERE patient=:patient AND visibility='available'
                     AND to_tsvector('simple', body) @@ to_tsquery('simple', :terms)"""
        )
        matched = set(
            conn.execute(
                statement, {"patient": patient, "terms": " | ".join(sorted(words))}
            ).scalars()
        )
        return {r["id"] for r in visible if r["id"] in matched}
    return {r["id"] for r in visible if words.intersection(terms(r["body"]))}


def current(snap):
    superseded = {r["target"] for r in snap.values() if r["kind"] == "instruction"}
    return [
        r
        for r in snap.values()
        if r["kind"] == "instruction" and r["id"] not in superseded
    ]


def register_conflict(conn, patient, reported, active):
    identity = reported + "~" + active
    if not rows(conn, conflicts, id=identity):
        conn.execute(
            conflicts.insert().values(
                id=identity,
                patient=patient,
                reported=reported,
                current=active,
                state="open",
            )
        )


def ingest(conn, patient, role, event):
    if (
        not enabled(conn, patient, role)
        or event.kind not in WRITE[role]
        or event.category not in ROLES[role][1]
    ):
        raise Fault(403, "Write outside assigned purpose")
    now = day(conn, patient)
    if event.effective > now or (event.expires is not None and event.expires <= now):
        raise Fault(422, "Event is outside the current ingestion window")
    identity = key(patient, event.id)
    digest = hashlib.sha256(event.model_dump_json().encode()).hexdigest()
    old = rows(conn, events, id=identity)
    if old:
        if old[0]["fingerprint"] != digest or old[0]["actor"] != role:
            raise Fault(409, "Event ID unavailable")
        return {
            "event": identity,
            "decision": receipt(conn, patient, role, "ingest", "duplicate", [identity]),
        }
    snap = snapshot(conn, patient, now, now)
    target = key(patient, event.target) if event.target else ""
    guard = key(patient, event.guard) if event.guard else ""
    for ref, kind in [(target, "instruction"), (guard, "condition")]:
        if ref and (
            ref not in snap
            or snap[ref]["kind"] != kind
            or not readable(snap[ref], role)
        ):
            raise Fault(422, "Referenced evidence unavailable")
    if guard and snap[guard]["effective"] > event.effective:
        raise Fault(422, "Condition begins after the instruction")
    for q in event.qualifiers:
        item = snap.get(key(patient, q.evidence))
        if (
            not item
            or item["kind"] != "condition"
            or not readable(item, role)
            or item["effective"] > event.effective
        ):
            raise Fault(422, "Additional governing evidence unavailable")
    heads = {r["id"] for r in current(snap)}
    if (
        event.kind == "instruction"
        and target
        and (target not in heads or event.effective < snap[target]["effective"])
    ):
        # Preserve the incoming assertion as disputed evidence, never as a new current head.
        kind = "proposal"
    else:
        kind = event.kind
    conn.execute(
        events.insert().values(
            id=identity,
            patient=patient,
            actor=role,
            kind=kind,
            category=event.category,
            effective=event.effective,
            recorded=now,
            body=event.body,
            target=target,
            guard=guard,
            visibility="available",
            fingerprint=digest,
            blocking=event.blocking,
            expires=event.expires if event.expires is not None else -1,
        )
    )
    for q in event.qualifiers:
        conn.execute(
            qualifiers.insert().values(
                id=identity + "~" + q.evidence,
                patient=patient,
                instruction=identity,
                evidence=key(patient, q.evidence),
                relation=q.relation,
                until_day=q.until_day if q.until_day is not None else -1,
            )
        )
    if kind == "instruction" and event.due is not None:
        conn.execute(
            tasks.insert().values(
                id=identity,
                patient=patient,
                trigger_id=identity,
                due=event.due,
                state="pending",
                reason="scheduled",
                attempts=0,
                lease=0,
            )
        )
    if kind == "proposal" or (kind == "report" and target and target not in heads):
        successor = target
        while successor not in heads:
            next_id = next(
                (
                    r["id"]
                    for r in snap.values()
                    if r["kind"] == "instruction" and r["target"] == successor
                ),
                None,
            )
            if not next_id:
                break
            successor = next_id
        register_conflict(conn, patient, identity, successor)
    if kind == "instruction" and target:
        conn.execute(
            tasks.update()
            .where(tasks.c.trigger_id == target, tasks.c.state == "waiting")
            .values(state="cancelled", reason="instruction superseded")
        )
        for r in snap.values():
            if r["kind"] == "report" and r["target"] == target:
                register_conflict(conn, patient, r["id"], identity)
    return {
        "event": identity,
        "decision": receipt(conn, patient, role, "ingest", kind, [identity]),
    }


def terms(text):
    return re.findall(r"\w+|[^\w\s]", text.lower())


def tokens(items):
    return len(terms(json.dumps(items, ensure_ascii=False, separators=(",", ":"))))


def evidence(row):
    result = {
        k: row[k] for k in ("id", "kind", "body", "effective", "recorded", "actor")
    }
    if row["kind"] == "condition":
        result["blocks_execution"] = row["blocking"]
    return result


def dependencies(conn, patient):
    grouped = {}
    for edge in rows(conn, qualifiers, patient=patient):
        grouped.setdefault(edge["instruction"], []).append(edge)
    return grouped


def requirements(row, edges):
    refs = [row["guard"]] if row["guard"] else []
    return refs + [edge["evidence"] for edge in edges.get(row["id"], [])]


def ranking(records, query):
    """Okapi BM25 on exactly the role-visible candidate corpus."""
    docs = [Counter(terms(r["body"])) for r in records]
    mean = sum(map(lambda d: sum(d.values()), docs)) / max(len(docs), 1) or 1
    words = set(terms(query))
    idf = {
        w: math.log(
            1
            + (len(docs) - sum(w in d for d in docs) + 0.5)
            / (sum(w in d for d in docs) + 0.5)
        )
        for w in words
    }

    def score(i):
        d = docs[i]
        scale = 1.2 * (0.25 + 0.75 * sum(d.values()) / mean)
        return sum(idf[w] * d[w] * 2.2 / (d[w] + scale) for w in words)

    return [
        records[i]
        for i in sorted(
            range(len(records)),
            key=lambda i: (score(i), records[i]["recorded"], records[i]["id"]),
            reverse=True,
        )
    ]


def lineage(row, snap):
    while row["target"] in snap:
        row = snap[row["target"]]
    return row["id"]


def record_delivery(conn, patient, role, snap, items, decision, now):
    for item in items:
        if item["kind"] != "instruction":
            continue
        root = lineage(snap[item["id"]], snap)
        identity = role + "~" + root
        values = dict(instruction=item["id"], decision=decision, day=now)
        if rows(conn, deliveries, id=identity):
            conn.execute(
                deliveries.update().where(deliveries.c.id == identity).values(**values)
            )
        else:
            conn.execute(
                deliveries.insert().values(
                    id=identity, patient=patient, role=role, lineage=root, **values
                )
            )


def delivery_status(conn, patient, snap, complete):
    active = {lineage(r, snap): r["id"] for r in current(snap)}
    result = []
    for record in rows(conn, deliveries, patient=patient):
        latest = active.get(record["lineage"])
        if record["instruction"] in complete and latest in complete:
            result.append(
                {
                    "role": record["role"],
                    "delivered": record["instruction"],
                    "current": latest,
                    "decision": record["decision"],
                    "day": record["day"],
                    "stale": latest != record["instruction"],
                }
            )
    return result


def assemble(
    conn, patient, role, q, method="governed", top_k=12, track=False, ranker=None
):
    if not enabled(conn, patient, role):
        raise Fault(403, "Outside assigned scope")
    now = day(conn, patient)
    effective = now if q.effective is None else q.effective
    known = now if q.known is None else q.known
    if max(effective, known) > now:
        raise Fault(422, "Query exceeds simulation clock")
    snap = snapshot(conn, patient, effective, known)
    visible = [r for r in snap.values() if readable(r, role)]
    allowed_ids = {r["id"] for r in visible}
    edges = dependencies(conn, patient)
    governed = method == "governed"
    heads = {r["id"] for r in current(snap)}
    if role == "monitoring":
        heads.update(r["id"] for r in visible if r["kind"] == "observation")
    if role == "triage":
        heads.update(
            r["id"] for r in visible if r["kind"] == "report" and not r["target"]
        )
    candidates = (
        ranker.rank(visible, q.text) if method == "vector" else ranking(visible, q.text)
    )
    matches = (
        topic_matches(conn, patient, q.text, visible)
        if q.mode == "topic" and method in {"governed", "ablation"}
        else allowed_ids
    )
    if method in {"bm25", "vector"}:
        candidates = candidates[:top_k]
    items, used, withheld, denied_dependencies = [], set(), [], []
    for row in candidates:
        if governed or method == "ablation":
            if row["id"] not in heads:
                continue
        bundle = [row]
        refs = requirements(row, edges)
        if row["id"] not in matches and not (governed and matches.intersection(refs)):
            continue
        if governed and refs:
            if not set(refs) <= allowed_ids:
                withheld.append(row["id"])
                denied_dependencies.append(row["id"])
                continue
            bundle.extend(snap[ref] for ref in refs)
        extra = []
        for r in bundle:
            if r["id"] in used:
                continue
            item = evidence(r)
            if r["guard"] in allowed_ids:
                item["governed_by"] = r["guard"]
            if r["kind"] == "instruction" and r["target"] in allowed_ids:
                item["supersedes"] = r["target"]
            if r["id"] in edges:
                item["qualifiers"] = [
                    {k: e[k] for k in ("relation", "evidence", "until_day")}
                    for e in edges[r["id"]]
                    if e["evidence"] in allowed_ids
                ]
            extra.append(item)
        if method != "history" and tokens(items + extra) > q.budget:
            withheld.append(row["id"])
            continue
        items.extend(extra)
        used.update(r["id"] for r in bundle)
    reason = f"authorized by purpose and record scope, effective day {effective}, known day {known}, budget {q.budget}"
    if withheld:
        reason += f", {len(denied_dependencies)} incomplete bundles and {len(withheld)-len(denied_dependencies)} over-budget bundles withheld"
    decision = receipt(
        conn, patient, role, "context/" + method, reason, [i["id"] for i in items]
    )
    if track and governed and known == now and effective == now:
        record_delivery(conn, patient, role, snap, items, decision, now)
    return {
        "items": items,
        "status": "available" if items else "insufficient",
        "tokens": tokens(items) if items else 0,
        "decision": decision,
    }


def forget(conn, patient, role, identity, delete=False):
    record = rows(conn, events, id=identity, patient=patient)
    if not record:
        raise Fault(404, "Unknown evidence")
    if record[0]["visibility"] != "deleted":
        values = {"visibility": "restricted"}
        if delete:
            values.update(visibility="deleted", body="", fingerprint="", blocking=False)
        conn.execute(events.update().where(events.c.id == identity).values(**values))
        for quote in rows(
            conn, events, patient=patient, kind="report", target=identity
        ):
            forget(conn, patient, role, quote["id"], delete)
    return receipt(
        conn,
        patient,
        role,
        "delete" if delete else "restrict",
        "payload removed" if delete else "access withdrawn",
        [identity],
    )


def advance(conn, patient, new_day):
    if new_day < day(conn, patient):
        raise Fault(409, "Clock cannot move backwards")
    conn.execute(patients.update().where(patients.c.id == patient).values(day=new_day))
    for r in rows(conn, events, patient=patient):
        if 0 <= r["expires"] <= new_day and r["visibility"] != "deleted":
            forget(conn, patient, "runtime", r["id"], True)
    return receipt(conn, patient, "reviewer", "clock", "simulation advanced")


def claim(conn, patient, wall=None):
    wall = int(time.time()) if wall is None else wall
    now = day(conn, patient)
    for t in sorted(
        rows(conn, tasks, patient=patient), key=lambda r: (r["due"], r["id"])
    ):
        if (
            t["due"] > now
            or t["state"] not in {"pending", "leased"}
            or t["lease"] > wall
        ):
            continue
        attempt = t["attempts"] + 1
        conn.execute(
            tasks.update()
            .where(tasks.c.id == t["id"])
            .values(state="leased", lease=wall + 20, attempts=attempt)
        )
        receipt(conn, patient, "runtime", "claim", "leased for execution", [t["id"]])
        return t["id"], attempt


def finish(conn, patient, identity, attempt):
    task = rows(conn, tasks, id=identity, patient=patient)[0]
    if task["state"] != "leased" or task["attempts"] != attempt:
        return
    now = day(conn, patient)
    snap = snapshot(conn, patient, now, now)
    row = snap[task["trigger_id"]]
    guard = snap.get(row["guard"])
    edges = dependencies(conn, patient)
    extra = edges.get(row["id"], [])
    requires_review = any(
        ref not in snap or not readable(snap[ref], "coordination")
        for ref in requirements(row, edges)
    )
    override = any(
        e["relation"] == "temporary-exception" and now <= e["until_day"] for e in extra
    )
    blocked = (guard and guard["blocking"] and not override) or any(
        e["relation"] == "requires" and snap[e["evidence"]]["blocking"] for e in extra
    )
    if not enabled(conn, patient, "coordination"):
        state, reason = "waiting", "authorization withdrawn"
    elif row["id"] not in {r["id"] for r in current(snap)}:
        state, reason = "cancelled", "instruction superseded"
    elif not readable(row, "coordination") or requires_review or blocked:
        state, reason = "waiting", "governing evidence requires review"
    elif any(
        c["current"] == row["id"]
        for c in rows(conn, conflicts, patient=patient, state="open")
    ):
        state, reason = "waiting", "unresolved discrepancy"
    else:
        state, reason = "completed", "current instruction and authorization verified"
        conn.execute(
            outbox.insert().values(
                id=identity, patient=patient, trigger_id=row["id"], day=now
            )
        )
    conn.execute(
        tasks.update()
        .where(tasks.c.id == identity)
        .values(state=state, reason=reason, lease=0)
    )
    receipt(conn, patient, "coordination", "execute", reason, [identity])
