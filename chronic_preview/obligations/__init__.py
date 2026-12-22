"""Replayable task transitions. Appointment outcome has its own event."""
from ..care_plan import stamp
from ..run_store import digest


def tasks(plan):
    if plan is None:
        return {}
    return {digest(f"{plan.version}/task/{i}"):t for i,t in enumerate(plan.obligations)}


NEXT = {
    None: {"CREATED"},
    "CREATED": {"SCHEDULED"},
    "SCHEDULED": {"CANCELLED","SUPERSEDED","REVIEW_REQUIRED","UNCONFIRMED","COMPLETED","ATTENDED"},
    "UNCONFIRMED": {"CANCELLED","SUPERSEDED","REVIEW_REQUIRED","COMPLETED","ATTENDED"},
    "REVIEW_REQUIRED": {"CANCELLED","SUPERSEDED"},
    "ATTENDED": {"OUTCOME_DOCUMENTED"},
}
PENDING = {"SCHEDULED","UNCONFIRMED","REVIEW_REQUIRED"}


class Obligations:
    def __init__(self, plans):
        self.plans = plans
        self.store = plans.store
        with self.store.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS task_log(
                seq INTEGER PRIMARY KEY, task TEXT, version TEXT, kind TEXT, due INTEGER,
                state TEXT, actor TEXT, effective INTEGER, recorded INTEGER)""")

    def replay(self, valid, known):
        self.plans.vault.require("read")
        with self.store.transaction() as db:
            result = {}
            for r in db.execute("""SELECT * FROM task_log WHERE effective<=? AND recorded<=?
                                    ORDER BY seq""",(stamp(valid),stamp(known))):
                prior = result.get(r["task"])
                if r["state"] not in NEXT.get(prior["state"] if prior else None,set()):
                    raise ValueError("inconsistent history")
                result[r["task"]] = dict(r)
            return result

    def _add(self, db, row, state, actor, valid, now):
        if state not in NEXT.get(row.get("state"),set()):
            raise ValueError("invalid task transition")
        if stamp(valid)>stamp(now) or stamp(valid)<row.get("effective",0):
            raise ValueError("invalid event time")
        db.execute("INSERT INTO task_log VALUES(NULL,?,?,?,?,?,?,?,?)",
                   (row["task"],row["version"],row["kind"],row["due"],state,
                    actor,stamp(valid),stamp(now)))
        row.update(state=state,effective=stamp(valid))

    def live(self, plan, now):
        return {k:t for k,t in tasks(plan).items()
                if self.plans.state(plan.version,t.due,now)=="ACTIVE"}

    def reconcile(self):
        now = self.plans.clock()
        with self.store.transaction() as db:
            if db.execute("SELECT 1 FROM task_log WHERE recorded>?",(stamp(now),)).fetchone():
                raise ValueError("clock rollback")
            plan = self.plans.active()
            live = self.live(plan,now)
            rows = self.replay(now,now)
            for key,t in live.items():
                if key not in rows:
                    row = rows[key] = dict(task=key,version=plan.version,kind=t.kind,due=stamp(t.due))
                    for state in ("CREATED","SCHEDULED"):
                        self._add(db,row,state,"scheduler",now,now)
            for key,row in rows.items():
                if row["state"] not in PENDING:
                    continue
                if key not in live:
                    status = self.plans.state(row["version"],now,now)
                    if plan and row["version"]==plan.version:
                        status = "SUPERSEDED"
                    target = {"SUPERSEDED":"SUPERSEDED","EXPIRED":"CANCELLED",
                              "WITHDRAWN":"CANCELLED"}.get(status,"REVIEW_REQUIRED")
                    if target!=row["state"]:
                        self._add(db,row,target,"scheduler",now,now)
                elif row["state"]=="SCHEDULED" and row["due"]<stamp(now):
                    self._add(db,row,"UNCONFIRMED","scheduler",now,now)
            return self.replay(now,now)

    def record(self, key, state, *, effective=None):
        actor = self.plans.vault.require("approve").actor
        now = self.plans.clock()
        with self.store.transaction() as db:
            row = self.reconcile()[key]
            allowed = {"CANCELLED","REVIEW_REQUIRED"}
            allowed.update({"ATTENDED","OUTCOME_DOCUMENTED"} if row["kind"]=="appointment"
                           else {"COMPLETED"})
            if state not in allowed or key not in tasks(self.plans.active()):
                raise ValueError("invalid check-in")
            self._add(db,row,state,actor,effective or now,now)
