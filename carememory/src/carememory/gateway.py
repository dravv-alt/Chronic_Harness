"""Memory Gateway: single entry door enforcing policy, dual SQL+PDP checks, and audit logging."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import uuid

from .assemble import assemble as _assemble
from .audit import audit_append, audit_verify, narrate_audit_log
from .closure import apply_policy_to_bundle, hard_bundle, verify_closure
from .conflicts import list_conflicts, resolve_conflict as _resolve_conflict
from .models import BundleView, ContextResult, DeletionReport, day_to_iso
from .policy import PolicyEngine
from .retention import apply_retention_rules, delete_csu
from .revision import believed_at as _believed_at
from .revision import current_belief as _current_belief
from .revision import true_at as _true_at
from .revision import write_csu
from .search.embed import Embedder
from .store import MemoryStore, canonical_json


class MemoryGateway:
    """Single governed gateway wrapping SQLite store, PolicyEngine, Embedder, and audit chain."""

    def __init__(
        self,
        db_path: Path | str = ":memory:",
        *,
        roles_path: Path | str | None = None,
        retention_path: Path | str | None = None,
        key_path: Path | str | None = None,
        embed_backend: str = "auto",
        embedder: Embedder | None = None,
    ):
        self.store = MemoryStore(db_path=db_path, key_path=key_path)
        self.policy = PolicyEngine(roles_path=roles_path)
        self.retention_path = retention_path
        self.embedder = embedder if embedder is not None else Embedder(backend=embed_backend)

    def close(self) -> None:
        self.store.close()

    def _require_purpose(self, agent: str, role_name: str, purpose: str, op: str, patient_id: str, now: str) -> dict[str, Any]:
        role = self.policy.get_role(role_name)
        if purpose not in role.get("purposes", []):
            with self.store.transaction() as db:
                audit_append(
                    db,
                    now,
                    {
                        "agent": agent,
                        "role": role_name,
                        "purpose": purpose,
                        "op": op,
                        "patient": patient_id,
                        "object_ids": [],
                        "decision": "deny",
                        "rule_ids": ["R-PURPOSE"],
                        "consent_id": None,
                        "reason": f"purpose {purpose} not permitted for role {role_name}",
                        "manifest_hash": None,
                    },
                )
            raise PermissionError(f"Role '{role_name}' cannot act under purpose '{purpose}'")
        return role

    def grant_consent(
        self,
        *,
        patient_id: str,
        purposes: list[str],
        sensitivities: list[str],
        granted_tx: str,
        expires_tx: str | None = None,
        role_names: list[str] | None = None,
        actor: str = "patient",
        role_name: str = "clinician",
        consent_id: str | None = None,
    ) -> str:
        cid = consent_id or f"cns-{uuid.uuid4().hex[:10]}"
        encoded_roles = canonical_json(role_names) if role_names else None
        with self.store.transaction() as db:
            db.execute(
                "INSERT INTO consent(consent_id, patient_id, purposes, sensitivities, role_names, granted_tx, expires_tx, revoked_tx) "
                "VALUES (?,?,?,?,?,?,?,NULL)",
                (
                    cid,
                    patient_id,
                    canonical_json(purposes),
                    canonical_json(sensitivities),
                    encoded_roles,
                    granted_tx,
                    expires_tx,
                ),
            )
            audit_append(
                db,
                granted_tx,
                {
                    "agent": actor,
                    "role": role_name,
                    "purpose": "consent",
                    "op": "consent",
                    "patient": patient_id,
                    "object_ids": [cid],
                    "decision": "allow",
                    "rule_ids": ["CONSENT-GRANT"],
                    "consent_id": cid,
                    "reason": f"granted consent for {sensitivities} under {purposes}",
                    "manifest_hash": None,
                },
            )
        return cid

    def revoke_consent(
        self,
        *,
        patient_id: str,
        consent_id: str,
        revoked_tx: str,
        actor: str = "patient",
        role_name: str = "clinician",
    ) -> None:
        with self.store.transaction() as db:
            cur = db.execute(
                "UPDATE consent SET revoked_tx=? WHERE consent_id=? AND patient_id=?",
                (revoked_tx, consent_id, patient_id),
            )
            if cur.rowcount == 0:
                raise KeyError(f"Consent not found: {consent_id}")
            audit_append(
                db,
                revoked_tx,
                {
                    "agent": actor,
                    "role": role_name,
                    "purpose": "consent",
                    "op": "consent",
                    "patient": patient_id,
                    "object_ids": [consent_id],
                    "decision": "revoked",
                    "rule_ids": ["CONSENT-REVOKE"],
                    "consent_id": consent_id,
                    "reason": "patient consent revoked",
                    "manifest_hash": None,
                },
            )

    def observe(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        kind: str,
        body: str,
        valid_from: str,
        tx_from: str,
        authority: int | None = None,
        slot: str | None = None,
        sensitivity: str = "general",
        nuclearity: str | None = None,
        valid_to: str | None = None,
        basis_ids: list[str] | None = None,
        derived_from: list[str] | None = None,
        payload_extra: dict[str, Any] | None = None,
        edges_out: list[tuple[str, str]] | None = None,
        edges_in: list[tuple[str, str]] | None = None,
        csu_id: str | None = None,
        operation_id: str | None = None,
    ) -> dict[str, Any]:
        role = self._require_purpose(agent, role_name, purpose, "observe", patient_id, tx_from)
        auth = int(authority if authority is not None else role.get("default_authority", 2))
        return write_csu(
            self.store,
            patient_id=patient_id,
            kind=kind,
            body=body,
            author_agent=agent,
            author_role=role_name,
            purpose=purpose,
            valid_from=valid_from,
            tx_from=tx_from,
            authority=auth,
            slot=slot,
            sensitivity=sensitivity,
            nuclearity=nuclearity,
            valid_to=valid_to,
            basis_ids=basis_ids,
            derived_from=derived_from,
            payload_extra=payload_extra,
            edges_out=edges_out,
            edges_in=edges_in,
            csu_id=csu_id,
            operation_id=operation_id,
            policy=self.policy,
            embedder=self.embedder,
        )

    def propose_revision(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        supersedes_id: str,
        kind: str,
        body: str,
        valid_from: str,
        tx_from: str,
        valid_to: str | None = None,
        authority: int | None = None,
        slot: str | None = None,
        sensitivity: str = "general",
        temporal_rel: str = "SUPERSEDES",
        basis_ids: list[str] | None = None,
        payload_extra: dict[str, Any] | None = None,
        edges_out: list[tuple[str, str]] | None = None,
        edges_in: list[tuple[str, str]] | None = None,
        csu_id: str | None = None,
        operation_id: str | None = None,
    ) -> dict[str, Any]:
        role = self._require_purpose(
            agent, role_name, purpose, "propose_revision", patient_id, tx_from
        )
        auth = int(authority if authority is not None else role.get("default_authority", 2))
        return write_csu(
            self.store,
            patient_id=patient_id,
            kind=kind,
            body=body,
            author_agent=agent,
            author_role=role_name,
            purpose=purpose,
            valid_from=valid_from,
            tx_from=tx_from,
            authority=auth,
            slot=slot,
            sensitivity=sensitivity,
            valid_to=valid_to,
            supersedes_id=supersedes_id,
            temporal_rel=temporal_rel,
            basis_ids=basis_ids,
            payload_extra=payload_extra,
            edges_out=edges_out,
            edges_in=edges_in,
            csu_id=csu_id,
            operation_id=operation_id,
            policy=self.policy,
            embedder=self.embedder,
        )

    def assemble(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        query: str,
        t: str,
        x: str,
        budget: int = 800,
        enable_closure: bool = True,
        include_full_history: bool = False,
        enable_soft_expansion: bool = True,
        enable_nuclearity_shedding: bool = True,
        redundancy_policy: str = "linear",
        requested_slots: list[str] | None = None,
    ) -> ContextResult:
        """Assemble context and optionally assess explicit structured evidence requirements."""
        if requested_slots is not None and not enable_closure:
            raise ValueError("Structured evidence assessment requires governed closure")
        self._require_purpose(agent, role_name, purpose, "assemble", patient_id, x)
        result = _assemble(
            self.store,
            self.policy,
            agent=agent,
            role_name=role_name,
            purpose=purpose,
            patient_id=patient_id,
            query=query,
            t=t,
            x=x,
            budget=budget,
            embedder=self.embedder,
            enable_closure=enable_closure,
            include_full_history=include_full_history,
            enable_soft_expansion=enable_soft_expansion,
            enable_nuclearity_shedding=enable_nuclearity_shedding,
            redundancy_policy=redundancy_policy,
        )
        if requested_slots is not None:
            result.sufficiency = result.assess_requirements(requested_slots)
        return result

    def _filter_and_decode(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        rows: list[Any],
        op: str,
        now_tx: str,
    ) -> list[dict[str, Any]]:
        self._require_purpose(agent, role_name, purpose, op, patient_id, now_tx)
        consents = self.policy.active_consents(self.store.conn, patient_id)
        allowed_rows: list[dict[str, Any]] = []
        allowed_ids: list[str] = []
        for r in rows:
            dec = self.policy.evaluate_row(role_name, purpose, r, consents, now_tx)
            if dec.effect == "deny":
                continue
            payload = self.store.decode_csu(r)
            display, summary = self.policy.redact_body(r, payload, dec)
            allowed_rows.append(
                {
                    "csu_id": r["csu_id"],
                    "kind": r["kind"],
                    "slot": r["slot"],
                    "nuclearity": r["nuclearity"],
                    "sensitivity": r["sensitivity"],
                    "authority": r["authority"],
                    "body": display,
                    "summary": summary,
                    "valid_from": r["valid_from"],
                    "valid_to": r["valid_to"],
                    "tx_from": r["tx_from"],
                    "tx_to": r["tx_to"],
                    "state": r["state"],
                    "effect": dec.effect,
                }
            )
            allowed_ids.append(r["csu_id"])
        with self.store.transaction() as db:
            audit_append(
                db,
                now_tx,
                {
                    "agent": agent,
                    "role": role_name,
                    "purpose": purpose,
                    "op": op,
                    "patient": patient_id,
                    "object_ids": allowed_ids,
                    "decision": "allow",
                    "rule_ids": ["BITEMP-QUERY"],
                    "consent_id": None,
                    "reason": f"{op} returned {len(allowed_ids)} authorized CSU(s)",
                    "manifest_hash": None,
                },
            )
        return allowed_rows

    def current_belief(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        now_tx: str,
    ) -> list[dict[str, Any]]:
        rows = _current_belief(self.store.conn, patient_id, now_tx=now_tx)
        return self._filter_and_decode(
            agent=agent,
            role_name=role_name,
            purpose=purpose,
            patient_id=patient_id,
            rows=rows,
            op="current_belief",
            now_tx=now_tx,
        )

    def true_at(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        t: str,
        now_tx: str,
    ) -> list[dict[str, Any]]:
        rows = _true_at(self.store.conn, patient_id, t, now_tx=now_tx)
        return self._filter_and_decode(
            agent=agent,
            role_name=role_name,
            purpose=purpose,
            patient_id=patient_id,
            rows=rows,
            op="true_at",
            now_tx=now_tx,
        )

    def believed_at(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        tau: str,
        t: str | None = None,
    ) -> list[dict[str, Any]]:
        rows = _believed_at(self.store.conn, patient_id, tau, t=t)
        return self._filter_and_decode(
            agent=agent,
            role_name=role_name,
            purpose=purpose,
            patient_id=patient_id,
            rows=rows,
            op="believed_at",
            now_tx=tau,
        )

    def resolve_conflict(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        conflict_id: str,
        resolution_csu_id: str,
        tx_now: str,
    ) -> dict[str, Any]:
        role = self._require_purpose(
            agent, role_name, purpose, "resolve_conflict", patient_id, tx_now
        )
        if not role.get("can_resolve_conflicts", False):
            raise PermissionError(f"Role {role_name} cannot resolve conflicts")
        with self.store.transaction() as db:
            return _resolve_conflict(
                db,
                conflict_id=conflict_id,
                patient_id=patient_id,
                resolution_csu_id=resolution_csu_id,
                actor_agent=agent,
                actor_role=role_name,
                actor_authority=int(role.get("default_authority", 3)),
                tx_now=tx_now,
            )

    def request_delete(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        target_csu_id: str,
        reason: str,
        tx_now: str,
        t_valid: str | None = None,
    ) -> DeletionReport:
        role = self._require_purpose(agent, role_name, purpose, "delete", patient_id, tx_now)
        return delete_csu(
            self.store,
            patient_id=patient_id,
            target_csu_id=target_csu_id,
            authorized_by=agent,
            actor_role=role_name,
            can_delete=bool(role.get("can_delete", False)),
            reason=reason,
            tx_now=tx_now,
            t_valid=t_valid,
        )

    def apply_retention(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str,
        now_iso: str,
    ) -> dict[str, Any]:
        role = self._require_purpose(agent, role_name, purpose, "retention", patient_id, now_iso)
        return apply_retention_rules(
            self.store,
            patient_id=patient_id,
            now_iso=now_iso,
            authorized_by=agent,
            actor_role=role_name,
            can_delete=bool(role.get("can_delete", False)),
            retention_path=self.retention_path,
        )

    def list_conflicts(self, patient_id: str, status: str | None = "open") -> list[dict[str, Any]]:
        return list_conflicts(self.store.conn, patient_id, status=status)

    def verify_audit(self, *, checkpoint: tuple[int, str] | None = None) -> tuple[bool, int | None]:
        return audit_verify(self.store.conn, checkpoint=checkpoint)

    def narrate_audit(
        self,
        *,
        agent: str,
        role_name: str,
        purpose: str,
        patient_id: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        role = self.policy.get_role(role_name)
        if not role.get("can_read_audit", False):
            raise PermissionError(f"Role {role_name} cannot read audit trail")
        if purpose not in role.get("purposes", []):
            raise PermissionError(f"Purpose {purpose} not permitted for audit access")
        return narrate_audit_log(self.store.conn, patient_id=patient_id, limit=limit)
