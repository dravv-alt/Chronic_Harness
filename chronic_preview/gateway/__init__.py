"""Read-only adapter for trusted synthetic visit observations. No free text QA."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from carememory.gateway import MemoryGateway
from carememory.visit_fields import visit_field_slot

from ..contracts import DEMO, Session, WorkflowRequest, Status


def utc(dt):
    if dt.microsecond:
        raise ValueError("unsupported precision")
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class Finding:
    status: Status
    value: str | None = None
    unit: str | None = None
    source: str | None = None
    quote: str | None = None
    date: str | None = None
    raw: str | None = None


class VisitReader:
    def __init__(self, gateway: MemoryGateway, current: Callable[[], Session]):
        if gateway._single_patient_id != DEMO.subject:
            raise PermissionError("unbound store")
        self.gateway = gateway
        self.current = current

    def scope(self):
        session = self.current()
        if session.role != "patient" or session.actor != "owner":
            raise PermissionError("not the preview owner")
        return session.worker()

    def authorize_at_delivery(self, request):
        """Fail closed if any historically usable consent has since expired.

        Check grants individually so a replacement grant cannot mask an old one.
        Conservatively block the whole request, including hard dependencies.
        """
        actor = self.scope()
        policy = self.gateway.policy
        grants = policy.active_consents(self.gateway.store.conn, DEMO.subject)
        now = utc(datetime.now(timezone.utc).replace(microsecond=0))
        for grant in grants:
            def allowed(at):
                return policy.active_sensitivities_for(
                    [grant], actor["purpose"], at, role_name=actor["role_name"])
            if allowed(utc(request.recorded)) - allowed(now):
                raise PermissionError("expired consent")
        return actor

    def coverage(self, request: WorkflowRequest, budget=1024, flat=False):
        """Diagnostic only. Never render the assembled packet or use it as proof."""
        slots = [visit_field_slot(request.visit, f) for f in request.sections]
        packet = self.gateway.assemble(**self.authorize_at_delivery(request), query=" ".join(request.sections),
            t=utc(request.effective), x=utc(request.recorded), budget=budget,
            enable_closure=not flat, requested_slots=None if flat else slots)
        self.authorize_at_delivery(request)
        return packet.manifest.used_tokens

    def read(self, request: WorkflowRequest, field: str, budget=1024):
        actor = self.authorize_at_delivery(request)
        if field not in request.sections or not 0 <= budget <= 2048:
            raise ValueError("outside task")
        if not budget:
            return Finding("BUDGET_LIMITED")
        t, x = utc(request.effective), utc(request.recorded)
        args = dict(**actor, visit_id=request.visit, field=field, t=t, x=x, budget=budget)
        answer = self.gateway.answer_visit_field(**args,
            intent="presence" if field == "dizziness" else "value")
        self.authorize_at_delivery(request)
        ev = answer.evidence
        if answer.status == "UNVERIFIED" and answer.reason in (
                "ambiguous_observation", "conflicting_measurement"):
            return Finding("CONFLICT", raw=answer.status)
        if field == "dizziness" and answer.status == "UNVERIFIED":
            answer = self.gateway.answer_visit_field(**args, intent="documented")
            self.authorize_at_delivery(request)
            ev = answer.evidence
            if answer.status != "SUPPORTED" or not ev or ev.verbatim_quote.lower() != "dizziness was not assessed":
                return Finding("UNVERIFIED")
            status, value = "NOT_ASSESSED", None
        elif answer.status != "SUPPORTED" or ev is None:
            return Finding(answer.status, raw=answer.status)
        else:
            value = ev.extracted_value
            status = "EXPLICIT_ABSENCE" if value == "NO" else "SUPPORTED"
        # Only allow canonical single-field sources and explicitly documented units.
        unit = {"blood_pressure": "mmHg", "pulse": "bpm"}.get(field)
        if unit and not ev.verbatim_quote.endswith(" " + unit):
            return Finding("UNVERIFIED", raw=answer.status)
        rows = self.gateway.believed_at(**self.authorize_at_delivery(request), tau=x, t=t)
        self.authorize_at_delivery(request)
        for row in rows:
            if (row["csu_id"] == ev.evidence_id and row["effect"] == "allow"
                    and row["state"] == "active" and row["kind"] == "observation"
                    and row["slot"] == visit_field_slot(request.visit, field)
                    and row["body"].strip().rstrip(".") == ev.verbatim_quote
                    and ev.event_time is None):
                return Finding(status, value, unit, ev.evidence_id, ev.verbatim_quote,
                               row["valid_from"], answer.status)
        return Finding("UNVERIFIED", raw=answer.status)
