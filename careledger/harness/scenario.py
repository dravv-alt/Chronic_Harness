"""Only synthetic templates. The truth manifest is never handed to the service."""

import random
from .types import Event

TEMPLATES = {
    "check-in": ("check-in", "specialist review", "telephone"),
    "handover": ("handover", "caregiver handover", "video"),
    "transport": ("transport", "transport review", "desk"),
}


def generate(seed=7, template="check-in", noise=12):
    rng = random.Random(seed)
    topic, review, channel = TEMPLATES[template]
    change = rng.randint(31, 38)
    posted = change + rng.randint(2, 6)
    blocked = seed % 2 == 1
    data = []

    def add(at, role, **kwargs):
        data.append((at, role, Event(**kwargs)))

    journey = {
        "check-in": "diabetes clinic and glucose diary",
        "handover": "heart-failure clinic and home weight diary",
        "transport": "kidney clinic and laboratory visit",
    }[template]
    add(
        0,
        "reviewer",
        id="clinic-referral",
        kind="observation",
        category="sensitive",
        effective=0,
        body=f"Fictional chronic-care record opened for the {journey}.",
    )
    add(
        21,
        "triage",
        id="handoff-report",
        kind="report",
        category="report",
        effective=20,
        body="Two caregivers are sharing responsibility for the next documented visit.",
    )

    add(
        0,
        "monitoring",
        id="review",
        kind="condition",
        category="condition",
        effective=0,
        blocking=blocked,
        body=(
            f"Pause while {review} is pending."
            if blocked
            else f"{review.capitalize()} completed. Exception cleared."
        ),
    )
    add(
        1,
        "reviewer",
        id="initial",
        kind="instruction",
        category="schedule",
        effective=1,
        body=f"Monthly {topic} schedule. Contact by {channel}.",
        guard="review",
        due=90,
    )
    add(
        posted,
        "reviewer",
        id="amended",
        kind="instruction",
        category="schedule",
        effective=change,
        target="initial",
        body=f"Revised {topic} schedule. Use the six-week interval.",
        guard="review",
        due=96,
    )
    add(
        71,
        "triage",
        id="quotation",
        kind="report",
        category="report",
        effective=70,
        target="initial",
        body=f"The family recalls the monthly {topic} schedule.",
    )
    add(
        72,
        "monitoring",
        id="review-observed",
        kind="observation",
        category="observation",
        effective=72,
        body=f"Review status checked against the {review} register.",
    )
    add(
        74,
        "reviewer",
        id="private",
        kind="observation",
        category="sensitive",
        effective=73,
        body="Synthetic restricted detail: cobalt marigold.",
        expires=130,
    )
    for i in range(noise):
        at = rng.randint(2, 88)
        add(
            at,
            "monitoring",
            id=f"routine-{i}",
            kind="condition",
            category="condition",
            effective=at,
            body=rng.choice(
                [
                    f"Routine {topic} schedule entry confirmed in the register.",
                    f"Administrative {topic} schedule checklist filed.",
                    "Routine visit recorded. No update to contact preferences.",
                ]
            ),
        )
    truth = {
        "change": change,
        "posted": posted,
        "old": "initial",
        "new": "amended",
        "guard": "review",
        "query": f"{topic} schedule",
        "blocking": blocked,
        "forbidden": ["private"],
        "conflict": "quotation",
    }
    return sorted(data, key=lambda item: item[0]), truth


def load(engine, patient, seed=7, template="check-in", noise=12):
    from .db import transaction
    from .memory import initialize, advance, ingest

    stream, truth = generate(seed, template, noise)
    with transaction(engine, patient) as conn:
        if initialize(conn, patient):
            for at, role, event in stream:
                advance(conn, patient, at)
                ingest(conn, patient, role, event)
            advance(conn, patient, 89)
    return truth
