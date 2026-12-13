"""Synthetic measurements held only inside the existing CareMemory record store."""
from datetime import datetime, timezone
from hashlib import sha256
from typing import Callable

from ..contracts import CanonicalEvent, DEMO, Session
from ..gateway import utc
from ..run_store import digest


def identity(event):
    return digest(event.source.origin + "/" + event.source.source_id)


class Vault:
    def __init__(self, gateway, current: Callable[[], Session]):
        if gateway._single_patient_id != DEMO.subject:
            raise PermissionError("unbound vault")
        self.gateway = gateway
        self.store = gateway.store
        self.current = current

    def require(self, operation):
        session = self.current()
        if (session.role, session.actor) != ("patient", "owner"):
            raise PermissionError("owner only")
        session.require(operation)
        return session

    def _withdrawn(self, db, slot):
        return (db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='withdrawn'").fetchone()
                and db.execute("SELECT 1 FROM withdrawn WHERE source=?", (slot[7:],)).fetchone())

    def _decode(self, row):
        if not self.store.verify_csu_integrity(row):
            raise PermissionError("integrity failure")
        payload = self.store.decode_csu(row)
        event = CanonicalEvent.model_validate_json(payload["event"])
        raw = bytes.fromhex(payload["source_bytes"])
        if (event.subject != DEMO.subject or event.installation_id != DEMO.installation
                or event.event_id != row["csu_id"] or row["slot"] != "metric:"+identity(event)
                or event.source.digest != sha256(raw).hexdigest()):
            raise PermissionError("invalid source")
        return event

    def commit(self, event, raw, *, approved_hash):
        self.require("approve")
        event = CanonicalEvent.model_validate_json(event.model_dump_json())
        fingerprint = digest(event.model_dump_json())
        if (approved_hash != fingerprint or event.subject != DEMO.subject
                or event.installation_id != DEMO.installation or event.verification != "reviewed"
                or (event.assertion, event.author) not in {("patient", "owner"), ("device", "adapter")}
                or not 0 < len(raw) <= 8192 or event.source.digest != sha256(raw).hexdigest()
                or event.event_type == "report"):
            raise PermissionError("unapproved measurement")
        slot = "metric:" + identity(event)
        with self.store.transaction() as db:
            if self._withdrawn(db, slot):
                raise PermissionError("withdrawn source")
            rows = db.execute("SELECT * FROM csu WHERE slot=?", (slot,)).fetchall()
            if any(row["state"] == "tombstoned" for row in rows):
                raise PermissionError("erased source")
            history = [self._decode(row) for row in rows]
            prior = next((x for x in history if x.event_id == event.event_id), None)
            if prior:
                if prior != event:
                    raise ValueError("changed payload")
                return "REPLAY"
            head = max(history, key=lambda x: x.source.revision, default=None)
            if (event.predecessor != (head.event_id if head else None)
                    or event.source.revision != (head.source.revision+1 if head else 1)
                    or (head and (event.recorded_at <= head.recorded_at
                        or event.event_type != head.event_type or event.effective != head.effective))):
                raise ValueError("invalid predecessor")
            params = dict(agent=event.author, role_name="triage", purpose="intake",
                patient_id=DEMO.subject, kind="observation", body="Reviewed synthetic measurement",
                slot=slot, valid_from=utc(event.effective), tx_from=utc(event.recorded_at),
                authority=1, operation_id="metric-"+event.event_id, csu_id=event.event_id,
                payload_extra={"event": event.model_dump_json(), "source_bytes": raw.hex()})
            result = (self.gateway.propose_revision(**params, supersedes_id=head.event_id)
                      if head else self.gateway.observe(**params))
            if result["status"] != "ok" or result["conflicts_opened"]:
                raise ValueError("unresolved write")
            self.require("approve")
            return "COMMITTED"

    def measurements(self, effective=None, recorded=None, *, device_access=None):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        effective, recorded = effective or now, recorded or now
        if max(effective, recorded) > now:
            raise ValueError("future cutoff")
        with self.store.transaction() as db:
            rows = self.gateway.believed_at(**self.require("read").worker(),
                                            t=utc(effective), tau=utc(recorded))
            events = []
            for item in rows:
                if (item["effect"] != "allow" or item["state"] != "active"
                        or not (item["slot"] or "").startswith("metric:")):
                    continue
                if self._withdrawn(db, item["slot"]):
                    continue
                row = db.execute("SELECT * FROM csu WHERE csu_id=?", (item["csu_id"],)).fetchone()
                if row["sensitivity"] != "general":
                    raise PermissionError("unsupported sensitive record")
                event = self._decode(row)
                if event.assertion == "device" and (not device_access or not device_access(event)):
                    continue
                events.append(event)
            self.require("read")
            return tuple(events)
