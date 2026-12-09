"""YAML-backed Policy Decision Point (PDP), two-layer SQL filter compilation, and governance stubs (P3)."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
from typing import Any
import yaml

from .models import Decision, GovernanceStub

_DEFAULT_ROLES_PATH = Path(__file__).resolve().parents[2] / "config" / "roles.yaml"


class PolicyDisagreementError(RuntimeError):
    """Raised if compiled SQL filter and row-level decide() ever diverge."""


def decide(
    role: dict[str, Any],
    purpose: str,
    csu: sqlite3.Row | dict[str, Any],
    consents: list[sqlite3.Row | dict[str, Any]],
    now: str,
) -> Decision:
    """Exact Section 6 row-level Policy Decision Point."""
    if purpose not in role.get("purposes", []):
        return Decision("deny", ["R-PURPOSE"], None, "purpose not permitted for role")

    kinds = role.get("kinds", [])
    if kinds != "all" and csu["kind"] not in kinds:
        return Decision("deny", ["R-KIND"], None, "kind outside role scope")

    if csu["sensitivity"] in role.get("deny_sensitivity", []):
        return Decision("deny", ["R-SENS"], None, "category barred for role")

    cid: str | None = None
    if csu["sensitivity"] != "general":
        matched = None
        for c in consents:
            purposes = (
                json.loads(c["purposes"])
                if isinstance(c["purposes"], str)
                else c["purposes"]
            )
            sensitivities = (
                json.loads(c["sensitivities"])
                if isinstance(c["sensitivities"], str)
                else c["sensitivities"]
            )
            if (
                purpose in purposes
                and csu["sensitivity"] in sensitivities
                and c["granted_tx"] <= now
                and (c["expires_tx"] is None or now < c["expires_tx"])
                and c["revoked_tx"] is None
            ):
                matched = c
                break
        if matched is None:
            return Decision(
                "deny",
                ["R-CONSENT"],
                None,
                "no active consent for category and purpose",
            )
        cid = matched["consent_id"]

    detail_cfg = role.get("detail", {})
    level = detail_cfg.get(csu["kind"], detail_cfg.get("default", "full"))
    if level == "none":
        return Decision("deny", ["R-DETAIL"], cid, "no detail permitted for this kind")
    if level in ("existence", "summary"):
        return Decision("redact", ["R-DETAIL"], cid, "reduced detail level")
    return Decision("allow", ["R-ALLOW"], cid, "within role, purpose and consent")


class PolicyEngine:
    """Loads roles from YAML and enforces dual-layer SQL + Python authorization."""

    def __init__(self, roles_path: Path | str | None = None):
        self.roles_path = Path(roles_path) if roles_path else _DEFAULT_ROLES_PATH
        raw = yaml.safe_load(self.roles_path.read_text(encoding="utf-8"))
        self.roles: dict[str, dict[str, Any]] = raw["roles"]

    def get_role(self, role_name: str) -> dict[str, Any]:
        if role_name not in self.roles:
            raise PermissionError(f"Unknown role: {role_name}")
        return self.roles[role_name]

    def active_consents(
        self, db: sqlite3.Connection, patient_id: str
    ) -> list[sqlite3.Row]:
        return db.execute(
            "SELECT consent_id, patient_id, purposes, sensitivities, granted_tx, expires_tx, revoked_tx "
            "FROM consent WHERE patient_id=?",
            (patient_id,),
        ).fetchall()

    def active_sensitivities_for(
        self, consents: list[sqlite3.Row | dict[str, Any]], purpose: str, now: str
    ) -> set[str]:
        allowed: set[str] = set()
        for c in consents:
            purposes = (
                json.loads(c["purposes"])
                if isinstance(c["purposes"], str)
                else c["purposes"]
            )
            if (
                purpose in purposes
                and c["granted_tx"] <= now
                and (c["expires_tx"] is None or now < c["expires_tx"])
                and c["revoked_tx"] is None
            ):
                sens = (
                    json.loads(c["sensitivities"])
                    if isinstance(c["sensitivities"], str)
                    else c["sensitivities"]
                )
                allowed.update(sens)
        return allowed

    def compile_sql_filter(
        self,
        role_name: str,
        purpose: str,
        patient_id: str,
        consents: list[sqlite3.Row | dict[str, Any]],
        now: str,
        table_alias: str = "csu",
    ) -> tuple[str, list[Any]]:
        """Compile role + purpose + consent into parameterized SQL WHERE clauses."""
        role = self.get_role(role_name)
        prefix = f"{table_alias}." if table_alias else ""
        if purpose not in role.get("purposes", []):
            return "1 = 0", []

        clauses = [f"{prefix}patient_id = ?"]
        params: list[Any] = [patient_id]

        detail_cfg = role.get("detail", {})
        blocked_detail_kinds = [k for k, lvl in detail_cfg.items() if k != "default" and lvl == "none"]
        if detail_cfg.get("default") == "none":
            allowed_override_kinds = [
                k for k, lvl in detail_cfg.items() if k != "default" and lvl != "none"
            ]
            if not allowed_override_kinds:
                return "1 = 0", []
            ph = ",".join("?" for _ in allowed_override_kinds)
            clauses.append(f"{prefix}kind IN ({ph})")
            params.extend(allowed_override_kinds)

        kinds = role.get("kinds", [])
        if kinds != "all":
            permitted_kinds = [k for k in kinds if k not in blocked_detail_kinds]
            if not permitted_kinds:
                return "1 = 0", []
            ph = ",".join("?" for _ in permitted_kinds)
            clauses.append(f"{prefix}kind IN ({ph})")
            params.extend(permitted_kinds)
        elif blocked_detail_kinds:
            ph = ",".join("?" for _ in blocked_detail_kinds)
            clauses.append(f"{prefix}kind NOT IN ({ph})")
            params.extend(blocked_detail_kinds)

        denied_sens = list(role.get("deny_sensitivity", []))
        if denied_sens:
            ph = ",".join("?" for _ in denied_sens)
            clauses.append(f"{prefix}sensitivity NOT IN ({ph})")
            params.extend(denied_sens)

        consented_sens = sorted(self.active_sensitivities_for(consents, purpose, now))
        if consented_sens:
            ph = ",".join("?" for _ in consented_sens)
            clauses.append(
                f"({prefix}sensitivity = 'general' OR {prefix}sensitivity IN ({ph}))"
            )
            params.extend(consented_sens)
        else:
            clauses.append(f"{prefix}sensitivity = 'general'")

        return " AND ".join(clauses), params

    def evaluate_row(
        self,
        role_name: str,
        purpose: str,
        csu: sqlite3.Row | dict[str, Any],
        consents: list[sqlite3.Row | dict[str, Any]],
        now: str,
    ) -> Decision:
        return decide(self.get_role(role_name), purpose, csu, consents, now)

    def fetch_authorized_csus(
        self,
        db: sqlite3.Connection,
        role_name: str,
        purpose: str,
        patient_id: str,
        now: str,
        extra_where: str = "",
        extra_params: tuple[Any, ...] = (),
        verify_alignment: bool = True,
    ) -> list[tuple[sqlite3.Row, Decision]]:
        """Layer 1 SQL filter + Layer 2 Python decide() double-check."""
        consents = self.active_consents(db, patient_id)
        where_sql, params = self.compile_sql_filter(
            role_name, purpose, patient_id, consents, now
        )
        sql = f"SELECT * FROM csu WHERE {where_sql}"
        if extra_where:
            sql += f" AND ({extra_where})"
        sql += " ORDER BY valid_from, tx_from, csu_id"
        rows = db.execute(sql, tuple(params) + tuple(extra_params)).fetchall()

        results: list[tuple[sqlite3.Row, Decision]] = []
        for r in rows:
            dec = self.evaluate_row(role_name, purpose, r, consents, now)
            if dec.effect == "deny":
                raise PolicyDisagreementError(
                    f"SQL filter admitted {r['csu_id']} but decide() denied it ({dec.rule_ids})"
                )
            results.append((r, dec))

        if verify_alignment:
            sql_ids = {r["csu_id"] for r, _ in results}
            full_sql = "SELECT * FROM csu WHERE patient_id = ?"
            full_params: list[Any] = [patient_id]
            if extra_where:
                full_sql += f" AND ({extra_where})"
            all_rows = db.execute(full_sql, tuple(full_params) + tuple(extra_params)).fetchall()
            py_ids = {
                r["csu_id"]
                for r in all_rows
                if self.evaluate_row(role_name, purpose, r, consents, now).effect != "deny"
            }
            if sql_ids != py_ids:
                raise PolicyDisagreementError(
                    f"SQL filter and Python decide() diverged: sql={sorted(sql_ids)} vs py={sorted(py_ids)}"
                )
        return results

    def redact_body(
        self,
        csu: sqlite3.Row | dict[str, Any],
        payload: dict[str, Any],
        decision: Decision,
    ) -> tuple[str, str]:
        """Return (display_body, summary_text) honoring allow vs redact detail levels."""
        raw_body = str(payload.get("body", ""))
        summary = str(
            payload.get("summary")
            or f"[{csu['kind']}] summary only (author={csu['author_agent']}, slot={csu['slot']})"
        )
        if decision.effect == "redact":
            role_summary = summary
            return role_summary, role_summary
        return raw_body, summary

    def should_withhold_governed(
        self, role_name: str, denied_governor: sqlite3.Row | dict[str, Any]
    ) -> bool:
        """Per-category strict override: withhold governed fact if governor sensitivity is ultra-sensitive."""
        role = self.get_role(role_name)
        strict_cats = set(role.get("withhold_governed_on_deny_sensitivity", []))
        return denied_governor["sensitivity"] in strict_cats

    def build_stub(
        self,
        governor: sqlite3.Row | dict[str, Any],
        governed_id: str,
        rel: str,
        decision: Decision,
    ) -> GovernanceStub:
        """Existence-only governance stub preserving zero clinical details."""
        if governor["state"] == "tombstoned":
            msg = (
                f"[GOVERNANCE_REDACTED: governing constraint {governor['csu_id']} "
                f"({rel}) was crypto-shredded; clinical review required before acting on {governed_id}]"
            )
            reason = "governor_tombstoned"
        else:
            msg = (
                f"[GOVERNANCE_STUB: a governing {rel} constraint ({governor['csu_id']}) exists "
                f"outside your role/consent scope ({','.join(decision.rule_ids)}); escalate before acting on {governed_id}]"
            )
            reason = ",".join(decision.rule_ids)
        return GovernanceStub(
            governor_id=governor["csu_id"],
            governored_id=governed_id,
            rel=rel,
            reason=reason,
            message=msg,
        )
