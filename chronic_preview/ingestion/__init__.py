"""Bounded synthetic import. Never accept identity, authority or plan instructions."""
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
from typing import Literal

from pydantic import AwareDatetime, Field

from ..contracts import CanonicalEvent, Contract, DEMO, Id, SourceRef, Text
from ..run_store import digest


class Row(Contract):
    record: Id
    revision: int = Field(ge=1)
    metric: Literal["steps", "weight", "pulse", "blood_pressure", "sleep", "nutrition"]
    start: AwareDatetime
    end: AwareDatetime | None
    recorded: AwareDatetime
    value: Text = Field(pattern=r"^[0-9]{1,10}(?:\.[0-9]{1,6})?(?:/[0-9]{1,3})?$")
    unit: Literal["1", "kg", "/min", "mm[Hg]", "min", "kcal"]


@dataclass(frozen=True)
class Candidate:
    event: CanonicalEvent
    raw: bytes

    @property
    def review_id(self):
        return digest(self.event.model_dump_json())

    def approved(self, confirmation):
        if confirmation != self.review_id:
            raise PermissionError("review required")
        return self.event.model_copy(update={"verification": "reviewed"})


def prepare(row: Row, raw: bytes, origin: str, locator: str, *, device=False):
    if len(raw) > 8192:
        raise ValueError("source too large")
    if row.metric in ("steps", "sleep") and not row.end:
        raise ValueError("interval required")
    if row.metric == "sleep" and float(row.value)*60 > (row.end-row.start).total_seconds():
        raise ValueError("sleep exceeds interval")
    if row.start.microsecond or row.recorded.microsecond:
        raise ValueError("whole-second cutoffs required")
    key = digest(origin + "/" + row.record)
    def event_id(revision):
        return digest(key + "/" + str(revision))
    source = SourceRef(schema_version="1", source_id=row.record, origin=origin,
        digest=sha256(raw).hexdigest(), revision=row.revision, captured=row.recorded,
        locator=locator, excerpt_available=True, retention="until_deleted")
    event = CanonicalEvent(schema_version="1", installation_id=DEMO.installation,
        subject=DEMO.subject, event_id=event_id(row.revision), event_type=row.metric,
        predecessor=event_id(row.revision-1) if row.revision > 1 else None,
        effective=row.start, end=row.end, recorded_at=row.recorded, source=source,
        original=row.value, original_unit=row.unit, unit=row.unit,
        components=tuple(map(float,row.value.split("/"))), verification="candidate",
        provenance=(row.record,), author="adapter" if device else "owner",
        assertion="device" if device else "patient", quality="estimated" if device else "reported")
    return Candidate(event, raw)


def manual(payload: bytes, *, consent=False):
    if consent is not True:
        raise PermissionError("capture refused")
    if len(payload) > 8192:
        raise ValueError("input limit")
    return prepare(Row.model_validate_json(payload), payload, "manual", "form")


def commit_review(vault, candidate, confirmation):
    event = candidate.approved(confirmation)
    return vault.commit(event, candidate.raw, approved_hash=digest(event.model_dump_json()))
