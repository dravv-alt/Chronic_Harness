"""Versioned wire types. Trusted principals never cross the request boundary."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]
Text = Annotated[str, Field(min_length=1, max_length=2048)]
FieldName = Literal["blood_pressure", "arrival_time", "pulse", "dizziness"]
Status = Literal["SUPPORTED", "UNKNOWN", "NOT_ASSESSED", "EXPLICIT_ABSENCE",
                 "REFUTED", "CONFLICT", "RESTRICTED", "BUDGET_LIMITED",
                 "INVALID", "EXECUTION_FAILURE", "MULTI_OBSERVATION", "UNVERIFIED", "NO_RECORD"]
Kind = Literal["patient", "caregiver", "device", "clinician", "inference", "education"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)
    schema_version: Literal["1"]


class SourceRef(Contract):
    source_id: Id
    digest: Digest
    revision: int = Field(ge=1)
    locator: Text
    captured: AwareDatetime
    origin: Id
    excerpt_available: bool
    retention: Literal["session", "until_deleted"]


class CanonicalEvent(Contract):
    event_id: Id
    event_type: Literal["steps", "weight", "pulse", "blood_pressure", "sleep", "nutrition", "report"]
    installation_id: Id
    subject: Id
    effective: AwareDatetime
    end: AwareDatetime | None = None
    recorded_at: AwareDatetime
    source: SourceRef
    predecessor: Id | None = None
    original: Text
    original_unit: str
    components: tuple[float, ...]
    unit: str
    author: Id
    assertion: Kind
    quality: Literal["estimated", "reported", "measured"]
    verification: Literal["candidate", "reviewed"]
    provenance: tuple[Id, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check(self):
        if not self.effective <= self.recorded_at <= datetime.now(timezone.utc):
            raise ValueError("invalid event time")
        if self.source.captured > self.recorded_at or (self.end and not
                self.effective < self.end <= self.recorded_at):
            raise ValueError("invalid interval")
        unit, size = {"steps": ("1", 1), "weight": ("kg", 1), "pulse": ("/min", 1),
                      "blood_pressure": ("mm[Hg]", 2), "sleep": ("min", 1), "nutrition": ("kcal", 1), "report": ("", 0)}[self.event_type]
        if self.original_unit != unit or self.unit != unit or len(self.components) != size:
            raise ValueError("unsupported unit or components")
        if size and tuple(map(float, self.original.split("/"))) != self.components:
            raise ValueError("value mismatch")
        if any(v < 0 for v in self.components) or (self.event_type == "steps"
                                                   and not self.components[0].is_integer()):
            raise ValueError("invalid count")
        if self.assertion in ("education", "inference"):
            raise ValueError("derived information is not a source event")
        return self


class WorkflowRequest(Contract):
    request_id: Id
    intent: Literal["visit_prep"]
    visit: Id
    effective: AwareDatetime
    recorded: AwareDatetime
    sections: tuple[FieldName, ...] = Field(min_length=1, max_length=4)
    audience: Literal["patient"]
    report: Text | None = None

    @model_validator(mode="after")
    def check(self):
        if max(self.effective, self.recorded) > datetime.now(timezone.utc):
            raise ValueError("future request")
        if len(set(self.sections)) != len(self.sections):
            raise ValueError("duplicate section")
        return self


class WorkerTask(Contract):
    run_id: Id
    task_id: Id
    step: Id
    role: Literal["triage", "decision_support", "validator"]
    purpose: Literal["intake", "care_planning", "verify"]
    effective: AwareDatetime
    recorded: AwareDatetime
    refs: tuple[Id, ...]
    budget: int = Field(ge=0, le=2048)
    deadline: AwareDatetime
    workflow_version: Literal["1"]


class EvidencePacket(Contract):
    refs: tuple[Id, ...]
    spans: tuple[Text, ...]
    field: FieldName
    value: Text | None
    unit: str | None
    effective: AwareDatetime
    recorded: AwareDatetime
    dependencies: tuple[Id, ...]
    contradictions: tuple[Id, ...]
    omitted: tuple[Id, ...]
    tokens: int = Field(ge=0)
    status: Status


class VerifiedClaim(Contract):
    subject: Id
    visit: Id
    field: FieldName
    value: Text
    unit: str | None
    effective: AwareDatetime
    recorded: AwareDatetime
    assertion: Kind
    support: tuple[Id, ...] = Field(min_length=1)
    opposing: tuple[Id, ...] = Field(max_length=0)
    decision: Literal["SUPPORTED", "EXPLICIT_ABSENCE"]


class WorkerResult(Contract):
    task_id: Id
    status: Status
    proposals: tuple[EvidencePacket, ...]
    reports: tuple[Text, ...]
    questions: tuple[Text, ...]
    refs: tuple[Id, ...]
    receipts: tuple[Id, ...]
    errors: tuple[Id, ...]


class VerifiedBrief(Contract):
    run_id: Id
    audience: Literal["patient"]
    access_checked: Literal[True]
    reports: tuple[Text, ...]
    readings: tuple[VerifiedClaim, ...]
    gaps: tuple[Text, ...]
    provenance: tuple[Id, ...]
    partial: bool
    model: Literal["none"]


class ToolRequest(Contract):
    name: Id
    version: Literal["1"]
    args: dict[str, str]
    idempotency_key: Id


class ToolResult(Contract):
    status: Status
    data: dict[str, str]
    units: tuple[str, ...]
    freshness: AwareDatetime | None
    provenance: tuple[Id, ...]
    error: Id | None
    continuation: Id | None


class EffectProposal(Contract):
    action: Literal["simulate_reminder"]
    plan_version: Id
    basis: tuple[Id, ...] = Field(min_length=1)
    actor: Id
    scope: Id
    approval: Digest
    expiry: AwareDatetime
    due: AwareDatetime
    idempotency_key: Id


class Receipt(Contract):
    proposal: EffectProposal
    status: Literal["SIMULATED", "UNKNOWN_EFFECT", "CANCELLED"]
    reconciliation: Text


class SyncEnvelope(Contract):
    device: Id
    sequence: int = Field(gt=0)
    event_id: Id
    payload_hash: Digest
    predecessor: Id | None
    cursor: Id
    tombstone: bool


@dataclass(frozen=True)
class Installation:
    installation: str = "local-demo"
    subject: str = "SYN-preview"

    def gateway(self):
        from carememory.gateway import MemoryGateway
        return MemoryGateway(single_patient_id=self.subject, embed_backend="hashed")


DEMO = Installation()
GRANTS = {"patient": frozenset(("read", "propose", "approve", "audit", "delete")),
          "caregiver": frozenset(("propose",)), "clinician": frozenset(("read", "correct"))}


@dataclass(frozen=True)
class Session:
    """Created by trusted host only. Demo binds OS-local launch to patient."""
    actor: str
    role: str
    grants: frozenset[str]

    def require(self, permission):
        if permission not in self.grants.intersection(GRANTS.get(self.role, ())):
            raise PermissionError("restricted")

    def worker(self):
        self.require("read")
        return dict(patient_id=DEMO.subject, agent=self.actor,
                    role_name="decision_support", purpose="care_planning")


def accept(event: CanonicalEvent, existing: dict[str, CanonicalEvent], session: Session):
    """Validate against the canonical writer's index. No writes or activation here."""
    session.require("propose" if event.verification == "candidate" else "correct")
    if (event.installation_id, event.subject) != (DEMO.installation, DEMO.subject):
        raise PermissionError("wrong scope")
    if event.author != session.actor or event.assertion != session.role:
        raise PermissionError("wrong attribution")
    if event.event_id in existing:
        if existing[event.event_id] != event:
            raise ValueError("collision")
        return False
    chain = [v for v in existing.values() if (v.source.origin, v.source.source_id)
             == (event.source.origin, event.source.source_id)]
    head = max(chain, key=lambda x: x.source.revision, default=None)
    if (event.predecessor, event.source.revision) != (
            head.event_id if head else None, head.source.revision + 1 if head else 1):
        raise ValueError("stale revision")
    if head and (event.recorded_at < head.recorded_at or event.event_type != head.event_type):
        raise ValueError("invalid revision")
    return True
