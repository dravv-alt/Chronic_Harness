from contextlib import closing
from datetime import timedelta
import pytest
from carememory.gateway import MemoryGateway
from chronic_preview.care_plan import Task, Plans
from chronic_preview.scheduler import Runner
from ..care_plan.test_plans import T, DAY, plan, activate, setup, clinician
from ..vault.test_vault import DEMO, Vault, owner, Session


def ready(gw, clock):
    p = setup(gw,clock)
    a = plan()
    tasks = tuple(Task(schema_version="1",kind=k,due=T+DAY) for k in
                  ("appointment","refill","test","follow_up","goal_review"))
    a = a.model_copy(update={"obligations":tasks})
    activate(p,a)
    r = Runner(p)
    r.configure(enabled=True)
    keys = [row["task"] for row in r.pending()]
    return r,a,keys


@pytest.fixture
def runner():
    with closing(DEMO.gateway()) as gw:
        clock = [T]
        yield (*ready(gw,clock),clock)


def receipts(r):
    return r.db.execute("SELECT count(*) FROM local_receipts").fetchone()[0]


def test_tasks(runner):
    r,a,keys,c = runner
    assert r.tick()=={} and len(keys)==5
    book = r.book
    with pytest.raises(ValueError):
        book.record(keys[0],"OUTCOME_DOCUMENTED")
    with pytest.raises(ValueError):
        book.record(keys[0],"COMPLETED")
    c[0]+=2*DAY
    assert all(x["state"]=="UNCONFIRMED" for x in r.pending())
    book.record(keys[0],"ATTENDED")
    assert book.replay(c[0],c[0])[keys[0]]["state"]=="ATTENDED"
    book.record(keys[0],"OUTCOME_DOCUMENTED")
    book.record(keys[1],"COMPLETED")
    book.record(keys[2],"CANCELLED")
    book.record(keys[3],"REVIEW_REQUIRED")
    assert len(r.pending())==2
    assert book.replay(c[0],T)[keys[0]]["state"]=="SCHEDULED"
    assert book.replay(T,c[0])[keys[0]]["state"]=="SCHEDULED"
    assert book.replay(c[0],c[0])[keys[0]]["actor"]=="owner"
    with pytest.raises(ValueError):
        book.record(keys[1],"COMPLETED")


def test_limits(runner):
    r,a,keys,c = runner
    for k in keys:
        r.approve(k,T)
    r.approve(keys[0],T+timedelta(hours=1))
    assert r.plans.active()==a and all(x["due"]==(T+DAY).timestamp() for x in r.pending())
    r.dismiss(keys[1])
    assert r.tick()[keys[1]]=="CANCELLED" and receipts(r)==0
    c[0]+=timedelta(hours=8)
    r.configure(enabled=False)
    r.tick()
    assert receipts(r)==0
    r.configure(enabled=True,maximum=2)
    r.tick()
    r.tick()
    assert receipts(r)==1
    c[0]+=timedelta(hours=1)
    r.tick()
    c[0]+=timedelta(hours=1)
    r.tick()
    assert receipts(r)==2
    with pytest.raises(ValueError):
        r.approve(keys[1],c[0])


@pytest.mark.parametrize("change",["revision","evidence","dismiss","preferences","cancel","access"])
def test_dispatch_fence(runner,change):
    r,a,keys,c = runner
    key = keys[0]
    r.approve(key,T)
    c[0]+=timedelta(hours=8)
    def intervene(stage):
        assert stage=="before_effect"
        if change=="revision":
            activate(r.plans,plan(a.version,c[0]))
        elif change=="evidence":
            r.plans.vault.gateway.request_delete(agent="fixture",role_name="clinician",
                purpose="deletion",patient_id=DEMO.subject,target_csu_id="e1",
                reason="test",tx_now="2025-02-01T08:00:00Z")
        elif change=="dismiss":
            r.dismiss(key)
        elif change=="access":
            r.plans.vault.current = lambda: Session("owner","patient",frozenset({"read"}))
        elif change=="cancel":
            r.book.record(key,"CANCELLED")
        else:
            r.configure(enabled=False)
    assert r.tick(checkpoint=intervene)[key]=="CANCELLED"
    assert receipts(r)==0
    if change=="revision":
        assert r.book.reconcile()[key]["state"]=="SUPERSEDED"


@pytest.mark.parametrize("stage",["before_effect","after_effect","pending","revised"])
def test_restart(tmp_path,stage):
    path = tmp_path/"restart.sqlite"
    def connect():
        return MemoryGateway(path,single_patient_id=DEMO.subject,embed_backend="hashed")
    def stop(point):
        if point==stage:
            raise RuntimeError("crash")
    c = [T]
    with closing(connect()) as gw:
        r,a,keys = ready(gw,c)
        k = keys[0]
        r.approve(k,T)
        c[0]+=timedelta(hours=9)
        if stage=="revised":
            activate(r.plans,plan(a.version,c[0]))
        elif stage!="pending":
            with pytest.raises(RuntimeError,match="crash"):
                r.tick(checkpoint=stop)
    with closing(connect()) as gw:
        r = Runner(Plans(Vault(gw,owner),clinician,lambda:c[0]))
        expected = {"revised":"CANCELLED","before_effect":"UNKNOWN_EFFECT"}.get(stage,"SIMULATED")
        assert r.tick()[k]==r.tick()[k]==expected
        assert receipts(r)==int(expected=="SIMULATED")


def test_future_supersession(runner):
    r,a,keys,c = runner
    r.approve(keys[0],T)
    c[0]+=timedelta(hours=8)
    activate(r.plans,plan(a.version,T+DAY))
    assert r.plans.active()==a and not r.pending()
    assert r.tick()[keys[0]]=="CANCELLED" and receipts(r)==0


def test_demo():
    from chronic_preview.scheduler.demo import simulate
    result = simulate()
    assert result["receipts"]==1 and result["coverage"]==(29,29)
    assert result["pending"]==["goal_review"]
    assert result["documentation"]["UNCONFIRMED"]==(1,100)
