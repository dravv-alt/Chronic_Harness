"""Pydantic extraction validation gate routing uncertain edges/schemas to review_queue (O3)."""

from __future__ import annotations

import re
from typing import Any
import uuid

from pydantic import BaseModel, Field, field_validator, model_validator

from ..audit import audit_append
from ..gateway import MemoryGateway
from ..models import HARD_RELS, KINDS, SOFT_RELS, TEMPORAL_RELS
from ..store import canonical_json

_SLOT_RE = re.compile(r"^[a-z0-9_]+(?::[a-z0-9_.-]+)+$")
_ALL_RELS = frozenset(HARD_RELS + TEMPORAL_RELS + SOFT_RELS)


class ProposedCSU(BaseModel):
    local_id: str = Field(min_length=1)
    kind: str
    body: str = Field(min_length=3)
    slot: str | None = None
    sensitivity: str = "general"
    nuclearity: str | None = None
    valid_from: str
    valid_to: str | None = None
    basis_ids: list[str] = Field(default_factory=list)
    supersedes_id: str | None = None
    supersedes_slot: str | None = None
    payload_extra: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("kind")
    @classmethod
    def _check_kind(cls, v: str) -> str:
        if v not in KINDS:
            raise ValueError(f"Unknown CSU kind: {v}")
        return v

    @field_validator("slot")
    @classmethod
    def _check_slot(cls, v: str | None) -> str | None:
        if v is not None and not _SLOT_RE.match(v):
            raise ValueError(f"Malformed slot key: {v}")
        return v

    @model_validator(mode="after")
    def _check_interval(self) -> "ProposedCSU":
        if self.valid_to is not None and self.valid_to <= self.valid_from:
            raise ValueError(
                f"Impossible interval: valid_to ({self.valid_to}) <= valid_from ({self.valid_from})"
            )
        return self


class ProposedEdge(BaseModel):
    src_ref: str = Field(min_length=1)
    dst_ref: str = Field(min_length=1)
    rel: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("rel")
    @classmethod
    def _check_rel(cls, v: str) -> str:
        if v not in _ALL_RELS:
            raise ValueError(f"Unknown edge relation: {v}")
        return v


class ExtractionResult(BaseModel):
    csus: list[ProposedCSU]
    edges: list[ProposedEdge] = Field(default_factory=list)
    overall_confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class ValidationVerdict(BaseModel):
    accepted: bool
    reason: str
    written_ids: list[str] = Field(default_factory=list)
    queue_id: str | None = None
    conflicts_opened: list[str] = Field(default_factory=list)


def _route_to_review_queue(
    gateway: MemoryGateway,
    *,
    patient_id: str,
    author_agent: str,
    raw_text: str,
    proposed_obj: Any,
    reason: str,
    confidence: float,
    tx_from: str,
) -> ValidationVerdict:
    qid = f"revq-{uuid.uuid4().hex[:12]}"
    with gateway.store.transaction() as db:
        db.execute(
            "INSERT INTO review_queue(queue_id, patient_id, author_agent, raw_text, proposed_json, reason, confidence, created_tx, status) "
            "VALUES (?,?,?,?,?,?,?,?,'pending')",
            (
                qid,
                patient_id,
                author_agent,
                raw_text,
                canonical_json(proposed_obj),
                reason,
                float(confidence),
                tx_from,
            ),
        )
        audit_append(
            db,
            tx_from,
            {
                "agent": author_agent,
                "role": "ingestion_validator",
                "purpose": "validation",
                "op": "review_queue",
                "patient": patient_id,
                "object_ids": [qid],
                "decision": "queued_for_review",
                "rule_ids": ["INGEST-VAL"],
                "consent_id": None,
                "reason": reason,
                "manifest_hash": None,
            },
        )
    return ValidationVerdict(accepted=False, reason=reason, queue_id=qid)


class _StaleProposal(Exception):
    pass


def validate_and_commit(
    gateway: MemoryGateway,
    *,
    patient_id: str,
    agent: str,
    role_name: str,
    purpose: str,
    raw_text: str,
    proposed_payload: dict[str, Any] | ExtractionResult,
    tx_from: str,
    authority: int | None = None,
    min_confidence: float = 0.70,
    min_edge_confidence: float = 0.75,
) -> ValidationVerdict:
    """Validate extracted CSUs/edges; reject schema/interval errors or low-confidence edges safely."""
    try:
        parsed = (
            proposed_payload
            if isinstance(proposed_payload, ExtractionResult)
            else ExtractionResult.model_validate(proposed_payload)
        )
    except Exception as exc:
        return _route_to_review_queue(
            gateway,
            patient_id=patient_id,
            author_agent=agent,
            raw_text=raw_text,
            proposed_obj=proposed_payload,
            reason=f"schema_validation_failed: {exc}",
            confidence=0.0,
            tx_from=tx_from,
        )

    if parsed.overall_confidence < min_confidence:
        return _route_to_review_queue(
            gateway,
            patient_id=patient_id,
            author_agent=agent,
            raw_text=raw_text,
            proposed_obj=parsed.model_dump(),
            reason=f"low_overall_confidence ({parsed.overall_confidence:.2f} < {min_confidence:.2f})",
            confidence=parsed.overall_confidence,
            tx_from=tx_from,
        )

    for edge in parsed.edges:
        if edge.rel in HARD_RELS and edge.confidence < min_edge_confidence:
            return _route_to_review_queue(
                gateway,
                patient_id=patient_id,
                author_agent=agent,
                raw_text=raw_text,
                proposed_obj=parsed.model_dump(),
                reason=f"uncertain_hard_edge ({edge.rel} conf={edge.confidence:.2f})",
                confidence=edge.confidence,
                tx_from=tx_from,
            )

    try:
        with gateway.store.transaction():
            # Resolve symbolic slot targets for supersession and @slot: edge refs before committing
            resolved_supersedes: dict[str, str] = {}
            for csu in parsed.csus:
                if csu.supersedes_id:
                    resolved_supersedes[csu.local_id] = csu.supersedes_id
                elif csu.supersedes_slot:
                    matches = gateway.store.conn.execute(
                        "SELECT csu_id FROM csu WHERE patient_id=? AND slot=? AND kind=? "
                        "AND tx_to IS NULL AND state != 'tombstoned'",
                        (patient_id, csu.supersedes_slot, csu.kind),
                    ).fetchall()
                    if len(matches) == 1:
                        resolved_supersedes[csu.local_id] = matches[0]["csu_id"]
                    elif len(matches) > 1:
                        return _route_to_review_queue(
                            gateway,
                            patient_id=patient_id,
                            author_agent=agent,
                            raw_text=raw_text,
                            proposed_obj=parsed.model_dump(),
                            reason=f"ambiguous_supersedes_slot ({csu.supersedes_slot} -> {len(matches)} active candidates)",
                            confidence=csu.confidence,
                            tx_from=tx_from,
                        )

            resolved_edges: list[ProposedEdge] = []
            local_map: dict[str, str] = {}
            proposed_local_ids = {c.local_id for c in parsed.csus}

            def _resolve_ref(ref: str) -> tuple[str | None, str | None]:
                if ref in proposed_local_ids:
                    return ref, None
                if ref.startswith("@slot:"):
                    slot_key = ref[len("@slot:") :]
                    matches = gateway.store.conn.execute(
                        "SELECT csu_id FROM csu WHERE patient_id=? AND slot=? AND tx_to IS NULL AND state != 'tombstoned'",
                        (patient_id, slot_key),
                    ).fetchall()
                    if len(matches) == 1:
                        return matches[0]["csu_id"], None
                    if len(matches) > 1:
                        return None, f"ambiguous_slot_ref: {ref} ({len(matches)} matches)"
                    return None, f"unresolved_slot_ref: {ref}"
                exists = gateway.store.conn.execute(
                    "SELECT 1 FROM csu WHERE csu_id=? AND patient_id=?",
                    (ref, patient_id),
                ).fetchone()
                if exists is None:
                    return None, f"unknown_edge_reference: {ref}"
                return ref, None

            for edge in parsed.edges:
                s_res, s_err = _resolve_ref(edge.src_ref)
                if s_err:
                    return _route_to_review_queue(
                        gateway,
                        patient_id=patient_id,
                        author_agent=agent,
                        raw_text=raw_text,
                        proposed_obj=parsed.model_dump(),
                        reason=s_err,
                        confidence=parsed.overall_confidence,
                        tx_from=tx_from,
                    )
                d_res, d_err = _resolve_ref(edge.dst_ref)
                if d_err:
                    return _route_to_review_queue(
                        gateway,
                        patient_id=patient_id,
                        author_agent=agent,
                        raw_text=raw_text,
                        proposed_obj=parsed.model_dump(),
                        reason=d_err,
                        confidence=parsed.overall_confidence,
                        tx_from=tx_from,
                    )
                resolved_edges.append(
                    ProposedEdge(
                        src_ref=s_res or edge.src_ref,
                        dst_ref=d_res or edge.dst_ref,
                        rel=edge.rel,
                        confidence=edge.confidence,
                    )
                )

            written_ids: list[str] = []
            conflicts_opened: list[str] = []

            for csu in parsed.csus:
                if csu.confidence < min_confidence:
                    return _route_to_review_queue(
                        gateway,
                        patient_id=patient_id,
                        author_agent=agent,
                        raw_text=raw_text,
                        proposed_obj=parsed.model_dump(),
                        reason=f"low_csu_confidence ({csu.local_id}: {csu.confidence:.2f})",
                        confidence=csu.confidence,
                        tx_from=tx_from,
                    )

            for csu in parsed.csus:
                desired_id = csu.local_id
                # Map any edges referencing already-created local CSUs or DB CSUs
                edges_out: list[tuple[str, str]] = []
                edges_in: list[tuple[str, str]] = []
                for edge in resolved_edges:
                    if edge.src_ref == csu.local_id:
                        target = local_map.get(edge.dst_ref)
                        if target is None and edge.dst_ref not in proposed_local_ids:
                            target = edge.dst_ref
                        if target is not None:
                            edges_out.append((target, edge.rel))
                    elif edge.dst_ref == csu.local_id:
                        source = local_map.get(edge.src_ref)
                        if source is None and edge.src_ref not in proposed_local_ids:
                            source = edge.src_ref
                        if source is not None:
                            edges_in.append((source, edge.rel))

                sup_target = resolved_supersedes.get(csu.local_id)
                if sup_target:
                    res = gateway.propose_revision(
                        agent=agent,
                        role_name=role_name,
                        purpose=purpose,
                        patient_id=patient_id,
                        supersedes_id=sup_target,
                        kind=csu.kind,
                        body=csu.body,
                        valid_from=csu.valid_from,
                        tx_from=tx_from,
                        valid_to=csu.valid_to,
                        authority=authority,
                        slot=csu.slot,
                        sensitivity=csu.sensitivity,
                        basis_ids=csu.basis_ids,
                        payload_extra=csu.payload_extra,
                        edges_out=edges_out,
                        edges_in=edges_in,
                        csu_id=desired_id,
                    )
                else:
                    res = gateway.observe(
                        agent=agent,
                        role_name=role_name,
                        purpose=purpose,
                        patient_id=patient_id,
                        kind=csu.kind,
                        body=csu.body,
                        valid_from=csu.valid_from,
                        tx_from=tx_from,
                        authority=authority,
                        slot=csu.slot,
                        sensitivity=csu.sensitivity,
                        nuclearity=csu.nuclearity,
                        valid_to=csu.valid_to,
                        basis_ids=csu.basis_ids,
                        payload_extra=csu.payload_extra,
                        edges_out=edges_out,
                        edges_in=edges_in,
                        csu_id=desired_id,
                    )
                if res.get("status") == "STALE_BASIS":
                    raise _StaleProposal(f"STALE_BASIS on {res.get('superseding_ids')}")
                cid = res["csu_id"]
                local_map[csu.local_id] = cid
                written_ids.append(cid)
                conflicts_opened.extend(res.get("conflicts_opened", []))
    except _StaleProposal as exc:
        with gateway.store.transaction() as db:
            audit_append(
                db, tx_from,
                {
                    "agent": agent, "role": role_name, "purpose": purpose,
                    "op": "ingest", "patient": patient_id, "object_ids": [],
                    "decision": "deny", "rule_ids": ["STALE_BASIS"],
                    "consent_id": None, "reason": "proposal rejected for stale basis",
                    "manifest_hash": None,
                },
            )
        return ValidationVerdict(accepted=False, reason=str(exc))


    return ValidationVerdict(
        accepted=True,
        reason="validated_and_committed",
        written_ids=written_ids,
        conflicts_opened=conflicts_opened,
    )


def ingest_event(
    gateway: MemoryGateway,
    event: dict[str, Any],
    *,
    mode: str = "oracle",
    slm_extractor: Any = None,
) -> ValidationVerdict:
    """Ingest a generated/simulated agent event under Phase 1 (oracle) or Phase 2 (rules / slm)."""
    from .rules import extract_rules
    from .slm import extract_slm

    if mode == "oracle":
        proposed = ExtractionResult(
            csus=[ProposedCSU.model_validate(c) for c in event["gold_csus"]],
            edges=[ProposedEdge.model_validate(e) for e in event.get("gold_edges", [])],
            overall_confidence=1.0,
        )
    elif mode == "rules":
        proposed = extract_rules(event)
    elif mode == "slm":
        proposed = extract_slm(event, slm_backend=slm_extractor)
    else:
        raise ValueError(f"Unsupported ingestion mode: {mode}")

    return validate_and_commit(
        gateway,
        patient_id=event["patient_id"],
        agent=event["agent"],
        role_name=event["role"],
        purpose=event["purpose"],
        raw_text=event.get("raw_text", ""),
        proposed_payload=proposed,
        tx_from=event["tx_from"],
        authority=event.get("authority"),
    )
