"""Local receipt simulation only. No notification, network or clinical writer."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json

from ..contracts import EffectProposal
from ..run_store import digest


def now_utc():
    return datetime.now(timezone.utc)


def approval_for(proposal):
    """Binding only. Approval must independently come from the trusted fixture host."""
    body = proposal.model_dump(mode="json", exclude={"approval"})
    return digest(json.dumps(body, sort_keys=True, separators=(",", ":")))


@dataclass(frozen=True)
class Authority:
    plan: str
    basis: frozenset[str]
    approval: str
    valid_from: datetime
    valid_until: datetime
    enabled: bool
    conflict: bool = False


@dataclass(frozen=True)
class Lease:
    key: str
    fence: int


class Simulation:
    """Requires serialized access and no outer transaction. The clock and authority are host inputs."""
    def __init__(self, db, current, clock=now_utc):
        self.db, self.current, self.clock = db, current, clock
        db.executescript("""
        CREATE TABLE IF NOT EXISTS intents(
            id TEXT PRIMARY KEY, fingerprint TEXT, state TEXT, due REAL, expires REAL,
            lease_until REAL DEFAULT 0, fence INTEGER DEFAULT 0, last_clock REAL);
        CREATE TABLE IF NOT EXISTS local_receipts(
            id TEXT PRIMARY KEY, fingerprint TEXT, emitted REAL);
        CREATE TABLE IF NOT EXISTS effect_events(id TEXT, state TEXT, fence INTEGER);
        """)

    def _time(self):
        now = self.clock()
        if now.utcoffset() is None:
            raise ValueError("timezone required")
        return now.timestamp()

    def _state(self, key, state):
        self.db.execute("UPDATE intents SET state=? WHERE id=?", (state, key))
        self.db.execute("INSERT INTO effect_events SELECT id,state,fence FROM intents WHERE id=?",
                        (key,))
        return state

    def enqueue(self, proposal: EffectProposal):
        if (proposal.actor != "owner" or proposal.scope != "synthetic"
                or proposal.due >= proposal.expiry or approval_for(proposal) != proposal.approval):
            raise PermissionError("invalid proposal")
        key = digest(proposal.idempotency_key)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT fingerprint,state FROM intents WHERE id=?", (key,)).fetchone()
            if row:
                if row[0] != proposal.approval:
                    raise ValueError("changed payload")
                return row[1]
            self.db.execute("""INSERT INTO intents(id,fingerprint,due,expires,last_clock)
                               VALUES(?,?,?,?,?)""", (key, proposal.approval,
                            proposal.due.timestamp(), proposal.expiry.timestamp(), self._time()))
            return self._state(key, "PENDING")

    def claim(self, proposal):
        key = digest(proposal.idempotency_key)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("""SELECT fingerprint,state,due,expires,lease_until,
                                     fence,last_clock FROM intents WHERE id=?""", (key,)).fetchone()
            if not row or row[0] != approval_for(proposal) or row[0] != proposal.approval:
                raise ValueError("unbound payload")
            fingerprint, state, due, expires, until, fence, last = row
            if state in {"SIMULATED", "CANCELLED", "UNKNOWN_EFFECT"}:
                return state
            if state == "SENDING":
                receipt = self.db.execute("SELECT fingerprint FROM local_receipts WHERE id=?",
                                          (key,)).fetchone()
                return self._state(key, "SIMULATED" if receipt and receipt[0] == fingerprint else "UNKNOWN_EFFECT")
            now = self._time()
            if now < last or now >= expires:
                return self._state(key, "CANCELLED")
            if now < due or now < until:
                return None
            self.db.execute("UPDATE intents SET fence=fence+1, lease_until=?, last_clock=? WHERE id=?",
                            (now + 20, now, key))
            self._state(key, "LEASED")
            return Lease(key, fence + 1)

    def dispatch(self, proposal, lease, *, checkpoint=lambda stage: None):
        key = digest(proposal.idempotency_key)
        if key != lease.key or approval_for(proposal) != proposal.approval:
            raise ValueError("changed payload")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            changed = self.db.execute("""UPDATE intents SET state='SENDING'
                WHERE id=? AND fence=? AND state='LEASED' AND fingerprint=?""",
                (key, lease.fence, proposal.approval))
            if not changed.rowcount:
                return "FENCED"
            self._state(key, "SENDING")
        checkpoint("before_effect")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("""SELECT last_clock,lease_until FROM intents
                WHERE id=? AND fence=? AND state='SENDING'""", (key, lease.fence)).fetchone()
            if not row:
                return "FENCED"
            authority = self.current()
            now = self._time()
            if not (authority.enabled and not authority.conflict
                    and authority.plan == proposal.plan_version
                    and authority.basis == frozenset(proposal.basis)
                    and authority.approval == proposal.approval
                    and authority.valid_from.utcoffset() is not None
                    and authority.valid_until.utcoffset() is not None
                    and authority.valid_from.timestamp() <= now < authority.valid_until.timestamp()
                    and proposal.due.timestamp() <= now < proposal.expiry.timestamp()
                    and row[0] <= now < row[1]):
                return self._state(key, "CANCELLED")
            self.db.execute("INSERT INTO local_receipts VALUES(?,?,?)", (key, proposal.approval, now))
        checkpoint("after_effect")
        return self.claim(proposal)
