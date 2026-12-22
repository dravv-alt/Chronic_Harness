"""Single synthetic plan writer. The host supplies the clock and reviewer identity."""
from typing import Literal
from pydantic import AwareDatetime, Field, model_validator

from ..contracts import Contract, DEMO, Id, Text
from ..gateway import utc
from ..run_store import digest


class Schedule(Contract):
    source_name: Text
    strength: Text
    units: Text
    prn: bool
    times: tuple[AwareDatetime,...] = ()

    @model_validator(mode="after")
    def validate_times(self):
        stamps = [t.timestamp() for t in self.times]
        if self.prn == bool(stamps) or stamps != sorted(set(stamps)):
            raise ValueError("separate PRN from explicit ordered occurrences")
        return self


class Task(Contract):
    kind: Literal["follow_up","refill","test","goal_review","appointment"]
    due: AwareDatetime


class CarePlan(Contract):
    effective: AwareDatetime
    expires: AwareDatetime
    previous: Id | None = None
    goals: tuple[Text,...]
    instructions: tuple[Text,...]
    restrictions: tuple[Text,...]
    monitoring: tuple[Text,...]
    obligations: tuple[Task,...]
    review_conditions: tuple[Text,...]
    evidence: tuple[Id,...] = Field(min_length=1)
    medications: tuple[Schedule,...]

    @property
    def version(self):
        return digest(self.model_dump_json())

    @model_validator(mode="after")
    def validate_window(self):
        start, end = self.effective.timestamp(), self.expires.timestamp()
        times = [t.due for t in self.obligations]+[t for m in self.medications for t in m.times]
        if start >= end or any(not start <= t.timestamp() < end for t in times):
            raise ValueError("outside plan")
        keys = [(t.kind,t.due.timestamp()) for t in self.obligations]
        names = [m.source_name.strip().casefold() for m in self.medications]
        if len(set(keys))!=len(keys) or len(set(names))!=len(names):
            raise ValueError("ambiguous schedule")
        return self


def stamp(t):
    if t.utcoffset() is None or t.microsecond:
        raise ValueError("aware whole seconds required")
    return int(t.timestamp())


class Plans:
    def __init__(self, vault, reviewer, clock):
        self.vault, self.reviewer, self.clock = vault, reviewer, clock
        self.store = vault.store
        with self.store.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS plan_log(
                seq INTEGER PRIMARY KEY, version TEXT, state TEXT, actor TEXT,
                effective INTEGER, recorded INTEGER, UNIQUE(version,state))""")

    def _append(self, db, version, state, actor, effective, now):
        if db.execute("SELECT 1 FROM plan_log WHERE recorded>?",(stamp(now),)).fetchone():
            raise ValueError("clock rollback")
        db.execute("INSERT INTO plan_log VALUES(NULL,?,?,?,?,?)",
                   (version,state,actor,stamp(effective),stamp(now)))

    def propose(self, plan):
        actor = self.vault.require("propose").actor
        plan = CarePlan.model_validate_json(plan.model_dump_json())
        now = self.clock()
        with self.store.transaction() as db:
            if db.execute("SELECT 1 FROM plan_log WHERE version=?",(plan.version,)).fetchone():
                raise ValueError("existing version")
            result = self.vault.gateway.observe(agent=actor,role_name="triage",purpose="intake",
                patient_id=DEMO.subject,kind="observation",body="Synthetic plan proposal",
                slot="proposal:"+plan.version,valid_from=utc(now),tx_from=utc(now),authority=1,
                operation_id="proposal-"+plan.version,csu_id=plan.version,
                payload_extra={"proposal":plan.model_dump_json()})
            if result["status"]!="ok" or result["conflicts_opened"]:
                raise ValueError("proposal rejected")
            self._append(db,plan.version,"PROPOSED",actor,now,now)

    def read(self, version):
        self.vault.require("read")
        with self.store.transaction() as db:
            row = db.execute("SELECT * FROM csu WHERE csu_id=? AND slot=? AND state='active'",
                             (version,"proposal:"+version)).fetchone()
            if not row or not self.store.verify_csu_integrity(row):
                raise PermissionError("unavailable version")
            plan = CarePlan.model_validate_json(self.store.decode_csu(row)["proposal"])
            if plan.version != version:
                raise PermissionError("version mismatch")
            return plan

    def state(self, version, valid, known):
        self.vault.require("read")
        with self.store.transaction() as db:
            row = db.execute("""SELECT state FROM plan_log WHERE version=? AND effective<=?
                AND recorded<=? ORDER BY seq DESC LIMIT 1""",
                (version,stamp(valid),stamp(known))).fetchone()
            if not row:
                return None
            try:
                plan = self.read(version)
            except PermissionError:
                return "UNAVAILABLE"
            if row[0]=="ACTIVE" and valid>=plan.expires:
                return "EXPIRED"
            return row[0]

    def _basis(self, plan):
        now = self.clock()
        return set(plan.evidence) <= {e.event_id for e in self.vault.measurements()
                                      if e.effective <= now and e.recorded_at <= now}

    def active(self):
        now = self.clock()
        self.vault.require("read")
        with self.store.transaction() as db:
            if db.execute("SELECT 1 FROM plan_log WHERE recorded>?",(stamp(now),)).fetchone():
                return None
            rows = db.execute("SELECT version FROM plan_log WHERE state='ACTIVE'").fetchall()
            current = [r[0] for r in rows if self.state(r[0],now,now)=="ACTIVE"]
            if len(current)!=1:
                return None
            plan = self.read(current[0])
            return plan if self._basis(plan) else None

    def _prescriber(self):
        reviewer = self.reviewer()
        if (reviewer.role,reviewer.actor)!=("clinician","fixture_prescriber"):
            raise PermissionError("fixture prescriber required")
        reviewer.require("correct")
        return reviewer

    def transition(self, version, state, *, confirmed=None):
        reviewer = self._prescriber()
        now = self.clock()
        with self.store.transaction() as db:
            plan = self.read(version)
            last = db.execute("SELECT state FROM plan_log WHERE version=? ORDER BY seq DESC",
                              (version,)).fetchone()[0]
            allowed = {"PROPOSED":{"REVIEWED","ENTERED_IN_ERROR"},
                       "REVIEWED":{"ACTIVE","WITHDRAWN","ENTERED_IN_ERROR"},
                       "ACTIVE":{"WITHDRAWN","ENTERED_IN_ERROR"}}
            if state not in allowed.get(last,set()):
                raise ValueError("invalid transition")
            effective = now
            if state in {"REVIEWED","ACTIVE"}:
                if confirmed!=version or not self._basis(plan) or now>=plan.expires:
                    raise PermissionError("unverified source or extraction")
            if state=="ACTIVE":
                head = db.execute("""SELECT version FROM plan_log WHERE state='ACTIVE'
                                    ORDER BY seq DESC LIMIT 1""").fetchone()
                if plan.previous != (head[0] if head else None):
                    raise ValueError("conflicting predecessor")
                effective = plan.effective
                if head:
                    start = db.execute("SELECT effective FROM plan_log WHERE version=? AND state='ACTIVE'",
                                       (head[0],)).fetchone()[0]
                    if stamp(effective)<start:
                        raise ValueError("overlapping predecessor review required")
                    prior = db.execute("SELECT state FROM plan_log WHERE version=? ORDER BY seq DESC",
                                       (head[0],)).fetchone()[0]
                    if prior=="ACTIVE":
                        self._append(db,head[0],"SUPERSEDED",reviewer.actor,effective,now)
            self._append(db,version,state,reviewer.actor,effective,now)

    def erase(self, version):
        self.vault.require("delete")
        actor = self._prescriber().actor
        self.read(version)
        self.vault.gateway.request_delete(agent=actor,role_name="clinician",purpose="deletion",
            patient_id=DEMO.subject,target_csu_id=version,reason="synthetic",tx_now=utc(self.clock()))
