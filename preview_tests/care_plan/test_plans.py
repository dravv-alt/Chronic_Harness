from contextlib import closing
from datetime import datetime,timedelta
import pytest

from chronic_preview.care_plan import CarePlan, Schedule, Task, Plans
from chronic_preview.medication import Intake
from chronic_preview.workers.care_plan import agenda
from ..vault.test_vault import DEMO, Vault, Session, owner, sample, write

T = datetime.fromisoformat("2025-02-01T00:00:00Z")
DAY = timedelta(days=1)


def clinician():
    return Session("fixture_prescriber","clinician",frozenset({"correct"}))


def plan(previous=None, start=T):
    drug = Schedule(schema_version="1",source_name="Fiction A",strength="01.0",units="units",
                    prn=False,times=tuple(start+i*DAY for i in range(30)))
    return CarePlan(schema_version="1",effective=start,expires=start+40*DAY,
            goals=("fictional goal",),instructions=(),restrictions=(),monitoring=(),
            obligations=(Task(schema_version="1",kind="appointment",due=start+DAY),),
            review_conditions=("check in",),evidence=("e1",),previous=previous,
            medications=(drug,Schedule(schema_version="1",source_name="Fiction B",
                         strength="2",units="units",prn=True)))


def setup(gw, clock):
    v = Vault(gw,owner)
    write(v,sample())
    return Plans(v,clinician,lambda:clock[0])


def activate(p, a):
    p.propose(a)
    for state in ("REVIEWED","ACTIVE"):
        p.transition(a.version,state,confirmed=a.version)


@pytest.fixture
def context():
    with closing(DEMO.gateway()) as gw:
        clock = [T]
        yield setup(gw,clock),clock


def test_authority(context):
    p,c = context
    a = plan()
    p.propose(a)
    assert not agenda(p)[0]
    p.reviewer = owner
    with pytest.raises(PermissionError):
        p.transition(a.version,"REVIEWED",confirmed=a.version)
    p.reviewer = clinician
    with pytest.raises(PermissionError):
        p.transition(a.version,"REVIEWED",confirmed="other")
    p.transition(a.version,"REVIEWED",confirmed=a.version)
    p.transition(a.version,"ACTIVE",confirmed=a.version)
    with pytest.raises(ValueError):
        activate(p,plan(start=T+DAY))
    assert p.active()==a
    c[0] -= DAY
    assert p.active() is None
    c[0] = T+40*DAY
    assert not p.active() and p.state(a.version,c[0],c[0])=="EXPIRED"


def test_correction(context):
    p,c = context
    a = plan()
    activate(p,a)
    i = Intake(p)
    first = agenda(p)[2][0]
    i.report(a.version,first.key,"REPORTED_DELAYED")
    i.report(a.version,first.key,"REPORTED_TAKEN")
    c[0] += 3*DAY
    b = plan(a.version,T+DAY)
    activate(p,b)
    assert p.state(a.version,T+DAY,T+DAY)=="ACTIVE"
    assert p.state(a.version,T+DAY,c[0])=="SUPERSEDED"
    assert i.occurrences(a.version)[0].status=="REPORTED_TAKEN"
    assert i.occurrences(a.version)[-1].status=="SUPERSEDED"
    assert agenda(p)[2][0].key!=first.key
    p.transition(b.version,"ENTERED_IN_ERROR")
    assert not p.active()
    p.erase(b.version)
    with pytest.raises(PermissionError):
        p.read(b.version)


def test_counts(context):
    p,c = context
    a = plan()
    activate(p,a)
    assert p.read(a.version).medications[0].strength=="01.0"
    i = Intake(p)
    items = i.occurrences(a.version)
    assert len(items)==30 and items[1].status=="SCHEDULED"
    with pytest.raises(ValueError):
        i.report(a.version,items[1].key,"REPORTED_TAKEN")
    c[0] += 29*DAY
    for n,x in enumerate(items[:27]):
        i.report(a.version,x.key,"REPORTED_TAKEN" if n<24 else "REPORTED_SKIPPED")
    assert i.counts(a.version)=={"REPORTED_TAKEN":(24,80),"REPORTED_SKIPPED":(3,10),
        "UNCONFIRMED":(3,10),"REPORTED_DELAYED":(0,0)}


def test_revoked_and_offline(context):
    p,c = context
    a = plan()
    activate(p,a)
    p.vault.gateway.request_delete(agent="fixture",role_name="clinician",purpose="deletion",
        patient_id=DEMO.subject,target_csu_id="e1",reason="fixture",tx_now="2025-02-01T00:00:00Z")
    assert agenda(p)==(None,{},())
    with pytest.raises(ValueError):
        Schedule(schema_version="1",source_name="A",strength="1",units="u",prn=True,times=(T,))


def test_future_offset_and_withdrawal(context):
    p,c = context
    a = plan()
    activate(p,a)
    b = plan(a.version,datetime.fromisoformat("2025-02-02T05:30:00+05:30"))
    activate(p,b)
    assert p.active()==a
    assert agenda(p)[2][1].status=="SUPERSEDED"
    c[0] += DAY
    assert p.active()==b and agenda(p)[2][0].status=="UNCONFIRMED"
    p.transition(b.version,"WITHDRAWN")
    assert p.active() is None
    assert Intake(p).occurrences(b.version)[1].status=="CANCELLED"
    with pytest.raises(ValueError):
        Schedule(schema_version="1",source_name="X",strength="1",units="u",prn=False,
                 times=(T,T.astimezone(b.effective.tzinfo)))
    with pytest.raises(ValueError):
        Schedule(schema_version="1",source_name="X",strength="1",units="u",prn=False,
                 times=(T.replace(tzinfo=None),))
