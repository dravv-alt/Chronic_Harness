"""Independent relational control for the structured, single-governing-condition benchmark."""

from sqlalchemy import exists, select
from .db import events, qualifiers
from .memory import day, enabled, evidence, Fault, ranking, receipt, tokens
from .types import ROLES


def assemble_temporal(conn, patient, role, q):
    if not enabled(conn, patient, role):
        raise Fault(403, "Outside assigned scope")
    now = day(conn, patient)
    effective = now if q.effective is None else q.effective
    known = now if q.known is None else q.known
    if max(effective, known) > now:
        raise Fault(422, "Query exceeds simulation clock")
    claim = events.alias("claim")
    revision = events.alias("revision")
    condition = events.alias("condition")
    visible_categories = ROLES[role][1]
    successor_exists = exists(
        select(revision.c.id).where(
            revision.c.patient == patient,
            revision.c.kind == "instruction",
            revision.c.target == claim.c.id,
            revision.c.effective <= effective,
            revision.c.recorded <= known,
        )
    )
    # A left join also admits documented instructions without a primary condition.
    join = claim.outerjoin(
        condition,
        (claim.c.guard == condition.c.id)
        & (condition.c.patient == patient)
        & (condition.c.effective <= effective)
        & (condition.c.recorded <= known)
        & (condition.c.visibility == "available")
        & condition.c.category.in_(visible_categories),
    )
    stmt = (
        select(claim, *[col.label("rule_" + col.name) for col in condition.c])
        .select_from(join)
        .where(
            claim.c.patient == patient,
            claim.c.kind == "instruction",
            claim.c.effective <= effective,
            claim.c.recorded <= known,
            claim.c.visibility == "available",
            claim.c.category.in_(visible_categories),
            ~successor_exists,
            ~exists(
                select(qualifiers.c.id).where(qualifiers.c.instruction == claim.c.id)
            ),
            (claim.c.guard == "") | condition.c.id.is_not(None),
        )
    )
    available = list(conn.execute(stmt).mappings())
    items = []
    used = set()
    for row in ranking(available, q.text):
        entry = evidence(row)
        bundle = [entry]
        if row["guard"]:
            entry["governed_by"] = row["guard"]
            if row["guard"] not in used:
                bundle.append(
                    evidence({c.name: row["rule_" + c.name] for c in condition.c})
                )
        if row["target"]:
            # Admit only provenance references still visible under the current grant.
            ref = conn.scalar(
                select(events.c.id).where(
                    events.c.id == row["target"],
                    events.c.visibility == "available",
                    events.c.category.in_(visible_categories),
                    events.c.effective <= effective,
                    events.c.recorded <= known,
                )
            )
            if ref:
                entry["supersedes"] = ref
        if tokens(items + bundle) <= q.budget:
            items.extend(bundle)
            used.update(i["id"] for i in bundle)
    decision = receipt(
        conn,
        patient,
        role,
        "benchmark/temporal-join",
        "single-condition SQL control",
        [i["id"] for i in items],
    )
    return {
        "items": items,
        "tokens": tokens(items) if items else 0,
        "status": "available" if items else "insufficient",
        "decision": decision,
    }
