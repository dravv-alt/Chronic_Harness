"""Single desktop runner, called by the local host. No OS or network delivery."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ..care_plan import stamp
from ..contracts import EffectProposal
from ..obligations import Obligations, PENDING, tasks
from ..outbox import Authority, Simulation, Lease, approval_for
from ..run_store import digest


class Runner:
    def __init__(self, plans):
        self.plans = plans
        self.db = plans.store.conn
        if self.db.in_transaction:
            raise ValueError("runner needs its own transaction boundary")
        self.book = Obligations(plans)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS preferences(
            id INTEGER PRIMARY KEY, enabled INTEGER, zone TEXT, quiet INTEGER,
            wake INTEGER, cooldown INTEGER, maximum INTEGER);
        INSERT OR IGNORE INTO preferences VALUES(1,0,'UTC',22,7,3600,3);
        CREATE TABLE IF NOT EXISTS jobs(
            task TEXT PRIMARY KEY, proposal TEXT, dismissed INTEGER, actor TEXT);
        """)
        self.outbox = Simulation(self.db,self._authority,plans.clock)

    def configure(self, *, enabled, zone="UTC", quiet=22, wake=7, cooldown=3600, maximum=3):
        self.plans.vault.require("approve")
        ZoneInfo(zone)
        if (type(enabled)!=bool or any(type(v)!=int for v in (quiet,wake,cooldown,maximum))
                or not (0<=quiet<24 and 0<=wake<24 and quiet!=wake
                        and cooldown>=0 and 1<=maximum<=24)):
            raise ValueError("invalid preferences")
        with self.plans.store.transaction() as db:
            db.execute("UPDATE preferences SET enabled=?,zone=?,quiet=?,wake=?,cooldown=?,maximum=?",
                       (enabled,zone,quiet,wake,cooldown,maximum))

    def approve(self, key, when):
        actor = self.plans.vault.require("approve").actor
        with self.plans.store.transaction() as db:
            item = self.book.reconcile()[key]
            plan = self.plans.active()
            if (key not in tasks(plan) or item["state"]!="SCHEDULED"
                    or not stamp(self.plans.clock())<=stamp(when)<stamp(plan.expires)):
                raise PermissionError("unavailable task")
            p = EffectProposal(schema_version="1",action="simulate_reminder",actor=actor,
                scope="synthetic",plan_version=plan.version,basis=plan.evidence,
                approval="0"*64,expiry=plan.expires,due=when.astimezone(timezone.utc),
                idempotency_key=key)
            p = p.model_copy(update={"approval":approval_for(p)})
            existing = db.execute("SELECT proposal,dismissed FROM jobs WHERE task=?",(key,)).fetchone()
            if existing and (existing[1] or existing[0]!=p.model_dump_json()):
                if existing[1] or db.execute("SELECT 1 FROM intents WHERE id=?",(digest(key),)).fetchone():
                    raise ValueError("already claimed or dismissed")
            db.execute("INSERT OR REPLACE INTO jobs VALUES(?,?,0,?)",(key,p.model_dump_json(),actor))
            return p

    def dismiss(self, key):
        actor = self.plans.vault.require("approve").actor
        with self.plans.store.transaction() as db:
            db.execute("UPDATE jobs SET dismissed=1 WHERE task=? AND actor=?",(key,actor))

    def pending(self):
        return [row for row in self.book.reconcile().values() if row["state"] in PENDING]

    def _permitted(self):
        _,enabled,zone,q,w,cooldown,maximum = self.db.execute("SELECT * FROM preferences").fetchone()
        tz = ZoneInfo(zone)
        now = self.plans.clock().astimezone(tz)
        if not enabled or (now.hour-q)%24 < (w-q)%24:
            return False
        emitted = [r[0] for r in self.db.execute("SELECT emitted FROM local_receipts")]
        return (all(stamp(now)-t >= cooldown for t in emitted)
                and sum(datetime.fromtimestamp(t,tz).date()==now.date() for t in emitted)<maximum)

    def _authority(self):
        p = self._sending
        key = p.idempotency_key
        job = self.db.execute("SELECT proposal FROM jobs WHERE task=? AND dismissed=0 AND actor='owner'",
                              (key,)).fetchone()
        now = self.plans.clock()
        try:
            self.plans.vault.require("approve")
            plan = self.plans.active()
            row = self.book.replay(now,now).get(key)
        except PermissionError:
            return Authority("",frozenset(),"",now,now,False)
        if (plan and key in self.book.live(plan,now) and job and job[0]==p.model_dump_json()
                and row and row["state"] in {"SCHEDULED","UNCONFIRMED"} and self._permitted()):
            return Authority(plan.version,frozenset(plan.evidence),p.approval,
                             plan.effective,plan.expires,True)
        return Authority("",frozenset(),"",now,now,False)

    def tick(self, *, checkpoint=lambda stage: None):
        if self.db.in_transaction:
            raise ValueError("nested tick")
        rows = self.book.reconcile()
        results = {}
        for key,body,dismissed in self.db.execute("SELECT task,proposal,dismissed FROM jobs ORDER BY rowid").fetchall():
            p = EffectProposal.model_validate_json(body)
            if p.idempotency_key!=key or approval_for(p)!=p.approval:
                raise ValueError("job binding")
            prior = self.db.execute("SELECT state FROM intents WHERE id=?",(digest(key),)).fetchone()
            if not prior:
                if dismissed or rows[key]["state"] not in {"SCHEDULED","UNCONFIRMED"}:
                    results[key] = "CANCELLED"
                    continue
                if self.plans.clock()<p.due or not self._permitted():
                    results[key] = "PENDING"
                    continue
                self.outbox.enqueue(p)
            lease = self.outbox.claim(p)
            if isinstance(lease,Lease):
                self._sending = p
                results[key] = self.outbox.dispatch(p,lease,checkpoint=checkpoint)
            else:
                results[key] = lease or "PENDING"
        return results
