"""Fixed authored data only. No approvals for user-supplied records."""
from contextlib import closing
from datetime import datetime, timedelta

from ..care_plan import CarePlan, Plans, Schedule, Task
from ..contracts import DEMO, Session
from ..ingestion import Row, prepare, commit_review
from ..medication import Intake
from ..vault import Vault
from ..workers.monitoring import monitor
from . import Runner


def simulate():
    with closing(DEMO.gateway()) as gw:
        owner = Session("owner","patient",frozenset({"read","approve","propose"}))
        reviewer = Session("fixture_prescriber","clinician",frozenset({"correct"}))
        v = Vault(gw,lambda:owner)
        day = timedelta(days=1)
        start = datetime.fromisoformat("2025-01-01T08:00:00Z")
        now = start+29*day
        for i in range(29):
            t = start+i*day
            row = Row(schema_version="1",record=f"walking{i}",revision=1,metric="steps",
                start=t,end=t+timedelta(hours=1),recorded=t+timedelta(hours=2),
                value=str(1000+i*10),unit="1")
            candidate = prepare(row,row.model_dump_json().encode(),"manual","fixture")
            commit_review(v,candidate,candidate.review_id)
        _,series,history,_ = monitor(v,"steps",start.date(),now.date())
        plans = Plans(v,lambda:reviewer,lambda:now)
        task = Task(schema_version="1",kind="goal_review",due=now+day)
        med = Schedule(schema_version="1",source_name="Fiction A",strength="1",units="unit",
                       times=(now,),prn=False)
        plan = CarePlan(schema_version="1",effective=now,expires=now+7*day,
            evidence=series.days[-1].refs,goals=("Review the activity log",),instructions=(),
            restrictions=(),monitoring=("steps",),obligations=(task,),medications=(med,),
            review_conditions=("manual review",))
        plans.propose(plan)
        for state in ("REVIEWED","ACTIVE"):
            plans.transition(plan.version,state,confirmed=plan.version)
        runner = Runner(plans)
        runner.configure(enabled=True)
        key = runner.pending()[0]["task"]
        runner.approve(key,now)
        status = runner.tick()[key]
        runner.tick()
        return dict(mode="SYNTHETIC ONLY. No notification sent.",coverage=series.coverage,
            baseline_median=history.center,documentation=Intake(plans).counts(plan.version),
            pending=[r["kind"] for r in runner.pending()],effect=status,
            receipts=runner.db.execute("SELECT count(*) FROM local_receipts").fetchone()[0])
