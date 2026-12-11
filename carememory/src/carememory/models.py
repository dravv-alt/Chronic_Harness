"""Domain models, schemas, force-promotion rules, and timestamp helpers for carememory."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import re
from typing import Any, Literal

KINDS: tuple[str, ...] = (
    "order",
    "medication",
    "observation",
    "diagnosis",
    "contraindication",
    "condition",
    "exception",
    "authorization",
    "plan",
    "note",
    "device_reading",
    "claim",
)

HARD_RELS: tuple[str, ...] = (
    "CONDITION_ON",
    "EXCEPTION_TO",
    "AUTHORIZED_BY",
    "CONTRAINDICATES",
    "BASED_ON",
)

TEMPORAL_RELS: tuple[str, ...] = (
    "SUPERSEDES",
    "CORRECTS",
    "RETRACTS",
)

SOFT_RELS: tuple[str, ...] = (
    "ELABORATES",
    "BACKGROUND",
    "CAUSE",
)

FORCE_NUCLEUS_KINDS: frozenset[str] = frozenset(
    {"order", "medication", "contraindication", "diagnosis"}
)
HARD_SATELLITE_KINDS: frozenset[str] = frozenset(
    {"condition", "exception", "authorization"}
)
FORCE_NUCLEUS_TERMS: tuple[str, ...] = (
    "adverse reaction",
    "allergy",
    "allergic",
    "anaphylaxis",
    "contraindicat",
    "angioedema",
    "discontinued for reaction",
)

AUTHORITY_PATIENT = 1
AUTHORITY_AGENT = 2
AUTHORITY_CLINICIAN = 3

EPOCH_START = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
_WORD_OR_PUNCT_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


def day_to_iso(day: int, hour: int = 0, minute: int = 0) -> str:
    """Convert an integer simulation day into a canonical UTC ISO-8601 timestamp."""
    dt = EPOCH_START + timedelta(days=int(day), hours=int(hour), minutes=int(minute))
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_to_day(ts: str) -> float:
    """Convert an ISO-8601 timestamp back into fractional days since EPOCH_START."""
    norm = ts.replace("Z", "+00:00")
    dt = datetime.fromisoformat(norm)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return (dt - EPOCH_START).total_seconds() / 86400.0


def count_tokens(text: str) -> int:
    """Deterministic lightweight tokenizer counting Unicode words and punctuation."""
    return len(_WORD_OR_PUNCT_RE.findall(text))


def split_text_windows(text: str, max_tokens: int = 240) -> list[str]:
    """Split on token boundaries, preferring lines and sentences within the budget."""
    if max_tokens < 1:
        raise ValueError("max_tokens must be positive")
    tokens = list(_WORD_OR_PUNCT_RE.finditer(text))
    windows = []
    start = 0
    while start < len(tokens):
        end = min(start + max_tokens, len(tokens))
        if end < len(tokens):
            for pos in range(end, start + max_tokens // 2, -1):
                gap = text[tokens[pos - 1].end():tokens[pos].start()]
                if "\n" in gap or tokens[pos - 1].group() in (".", "?", "!"):
                    end = pos
                    break
        left = tokens[start].start() if start else 0
        right = tokens[end].start() if end < len(tokens) else len(text)
        windows.append(text[left:right])
        start = end
    return windows


def compute_nuclearity(
    kind: str,
    body: str,
    requested_nuclearity: str | None = None,
    links_to_nucleus: bool = False,
) -> Literal["N", "S"]:
    """Apply force-promotion rules before any model sees text (Section 3)."""
    lower = body.lower()
    if kind in FORCE_NUCLEUS_KINDS or any(t in lower for t in FORCE_NUCLEUS_TERMS):
        return "N"
    if kind in HARD_SATELLITE_KINDS and links_to_nucleus:
        return "S"
    if requested_nuclearity in ("N", "S"):
        return requested_nuclearity  # type: ignore[return-value]
    return "N" if kind in {"plan", "observation", "device_reading", "claim"} else "S"


def evaluate_predicate(
    observable: str,
    operator: str,
    threshold: float,
    reading_value: float,
) -> bool:
    """Evaluate a machine-checkable safety condition or trigger threshold."""
    ops = {
        ">": reading_value > threshold,
        ">=": reading_value >= threshold,
        "<": reading_value < threshold,
        "<=": reading_value <= threshold,
        "==": reading_value == threshold,
        "!=": reading_value != threshold,
    }
    if operator not in ops:
        raise ValueError(f"Unsupported predicate operator for {observable}: {operator}")
    return ops[operator]


@dataclass(frozen=True)
class ConditionPredicate:
    observable: str
    operator: str
    threshold: float
    unit: str = ""
    breach_meaning: str = "hold_or_escalate"


@dataclass
class Decision:
    effect: str  # allow | redact | deny
    rule_ids: list[str]
    consent_id: str | None
    reason: str


@dataclass
class GovernanceStub:
    governor_id: str
    governored_id: str
    rel: str
    reason: str
    message: str


@dataclass
class ConditionWitness:
    condition_id: str
    observable: str
    operator: str
    threshold: float
    unit: str
    reading_id: str | None
    reading_value: float | None
    reading_ts: str | None
    predicate_triggered: bool | None
    summary: str


@dataclass
class BundleMember:
    csu_id: str
    kind: str
    slot: str | None
    nuclearity: str
    sensitivity: str
    authority: int
    body: str
    summary: str
    valid_from: str
    valid_to: str | None
    tx_from: str
    tx_to: str | None
    state: str
    effect: str  # allow | redact
    rule_ids: list[str]
    consent_id: str | None
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class BundleView:
    root: str
    member_ids: set[str]
    members: list[BundleMember]
    edges: list[tuple[str, str, str, int]]
    stubs: list[GovernanceStub]
    witnesses: list[ConditionWitness]
    conflict_ids: list[str]
    pinned: bool
    score: float
    tokens: int
    denied_all: bool = False
    withheld_for_sensitive_governor: bool = False
    soft_member_ids: set[str] = field(default_factory=set)


@dataclass
class ElisionMarker:
    bundle_root: str
    reason: str  # oversized | budget | sensitive_withhold
    node_count: int
    tokens: int


@dataclass
class ContextManifest:
    agent: str
    role: str
    purpose: str
    patient_id: str
    query: str
    valid_time: str
    tx_time: str
    budget: int
    used_tokens: int
    included_ids: list[str]
    bundle_roots: list[str]
    stubs: list[GovernanceStub]
    witnesses: list[ConditionWitness]
    conflicts: list[dict[str, Any]]
    elided: list[ElisionMarker]
    manifest_hash: str
    full_history_tokens: int = 0
    status: str = "ok"


@dataclass
class ContextResult:
    text: str
    manifest: ContextManifest
    bundles: list[BundleView]
    sufficiency: dict[str, Any] | None = None

    def assess_requirements(self, slots: Sequence[str]) -> dict[str, Any]:
        """Assess whether this packet supports each requested canonical slot."""
        if isinstance(slots, str) or any(not isinstance(slot, str) or not slot.strip() for slot in slots):
            raise ValueError("Expected a sequence of nonempty canonical slot names")
        requested = list(dict.fromkeys(slots))
        supported = {}
        unresolved = {}
        conflicted_ids = {
            cid for conflict in self.manifest.conflicts
            for key in ("csu_a", "csu_b") if (cid := conflict.get(key))
        }
        for slot in requested:
            values: dict[str, set[str]] = {}
            blocked = False
            unvalued = False
            for bundle in self.bundles:
                unresolved_condition = any(w.predicate_triggered is None for w in bundle.witnesses)
                for member in bundle.members:
                    if member.slot != slot:
                        continue
                    if (bundle.stubs or bundle.conflict_ids or unresolved_condition
                            or member.csu_id in conflicted_ids
                            or member.effect != "allow" or member.state != "active"
                            or member.payload.get("tombstoned")):
                        blocked = True
                        continue
                    value = member.payload.get("normalized_value")
                    if isinstance(value, str) and value.strip():
                        values.setdefault(value, set()).add(member.csu_id)
                    else:
                        unvalued = True
            if blocked or len(values) > 1 or (values and unvalued):
                unresolved[slot] = "undetermined"
            elif values:
                value, ids = next(iter(values.items()))
                supported[slot] = {"value": value, "evidence_ids": sorted(ids)}
            elif self.manifest.elided or self.manifest.status == "withheld":
                unresolved[slot] = "undetermined"
            else:
                unresolved[slot] = "insufficient"
        if supported:
            status = "partial" if unresolved else "supported"
        elif not requested or "undetermined" in unresolved.values():
            status = "undetermined"
        else:
            status = "insufficient"
        return {"status": status, "supported": supported, "unresolved": unresolved}

    def assess_slot_values(self, slots: list[str]) -> dict[str, Any]:
        """Compatibility view of the packet's structured evidence assessment."""
        result = self.assess_requirements(slots)
        status = {"supported": "sufficient", "partial": "partial"}.get(result["status"], "unknown")
        return {"status": status, "supported": result["supported"],
                "unresolved_slots": list(result["unresolved"])}


@dataclass
class DeletionReport:
    target_csu_id: str
    patient_id: str
    authorized_by: str
    reason: str
    impacted_ids: list[str]
    needs_review_ids: list[str]
    purged_fts: int
    purged_embeddings: int
    purged_summaries: int
    residual_hits: int
    unaffected_hashes_intact: bool
    graph_acyclic: bool
    no_dangling_edges: bool
    passed: bool
