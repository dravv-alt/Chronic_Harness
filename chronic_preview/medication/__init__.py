"""Explicit schedule instants and attributed self-reports, without dose inference."""
from dataclasses import dataclass
from datetime import datetime

from ..analytics.statistics import documentation
from ..care_plan import stamp
from ..run_store import digest


@dataclass(frozen=True)
class Occurrence:
    key: str
    due: datetime
    medication: int
    status: str


class Intake:
    def __init__(self, plans):
        self.plans = plans
        with plans.store.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS intake_log(
                seq INTEGER PRIMARY KEY, occurrence TEXT, state TEXT, actor TEXT,
                recorded INTEGER)""")

    def occurrences(self, version):
        now = self.plans.clock()
        with self.plans.store.transaction() as db:
            plan = self.plans.read(version)
            active = self.plans.active()
            if not db.execute("SELECT 1 FROM plan_log WHERE version=? AND state='ACTIVE'",
                              (version,)).fetchone():
                return ()
            result = []
            for index, med in enumerate(plan.medications):
                for due in med.times:
                    key = digest(f"{version}/{index}/{stamp(due)}")
                    row = db.execute("""SELECT state FROM intake_log WHERE occurrence=?
                                      AND recorded<=? ORDER BY seq DESC""",(key,stamp(now))).fetchone()
                    at_due = self.plans.state(version,due,now)
                    if row:
                        state = row[0]
                    elif due<=now and at_due=="ACTIVE":
                        state = "UNCONFIRMED"
                    elif at_due=="SUPERSEDED":
                        state = "SUPERSEDED"
                    elif active==plan and at_due=="ACTIVE":
                        state = "SCHEDULED"
                    elif self.plans.state(version,now,now)=="SUPERSEDED":
                        state = "SUPERSEDED"
                    else:
                        state = "CANCELLED"
                    result.append(Occurrence(key,due,index,state))
            return tuple(result)

    def report(self, version, key, state):
        actor = self.plans.vault.require("approve").actor
        if state not in {"REPORTED_TAKEN","REPORTED_SKIPPED","REPORTED_DELAYED"}:
            raise ValueError("unknown report")
        with self.plans.store.transaction() as db:
            item = next((x for x in self.occurrences(version) if x.key==key),None)
            if not item or item.status not in {"UNCONFIRMED","REPORTED_DELAYED"}:
                raise ValueError("unavailable occurrence")
            if item.status!=state:
                db.execute("INSERT INTO intake_log VALUES(NULL,?,?,?,?)",
                           (key,state,actor,stamp(self.plans.clock())))

    def counts(self, version):
        return documentation(x.status for x in self.occurrences(version)
                             if x.status.startswith("REPORTED_") or x.status=="UNCONFIRMED")
