from dataclasses import replace
from datetime import timedelta
import pytest
from chronic_preview.baselines import baseline
from chronic_preview.associations import associate
from chronic_preview.workers.monitoring import monitor
from ..analytics.test_summary import START, event, series


def test_reference_history():
    x = series(list(range(28))+[27])
    a = baseline(x)
    assert a.center==13.5 and a.mad==7
    assert a.deviation==pytest.approx(13.5/10.3782)
    assert a.running[-1][1]==13.5
    assert baseline(x,disruptions={START}).status=="DISRUPTED"
    assert baseline(replace(x,origins=("old","new"))).status=="SOURCE_CHANGE"
    assert baseline(series([1]*28+[5])).deviation is None
    assert baseline(series([1]*28+[None])).status=="INSUFFICIENT"
    assert baseline(series([1]*10)).status=="INSUFFICIENT"
    assert baseline(series([None]*8+[3]*21)).center is None
    assert baseline(series([None]*7+[3]*22)).center==3


def test_pairing():
    x = series(range(12))
    y = series([None,1,0]+list(range(2,11)))
    a = associate(x,y,1)
    # Adjacent swap, sum of squared rank differences = 2
    assert (a.n,a.possible)==(11,11)
    assert a.spearman==pytest.approx(1-12/(11*120))
    assert a.evidence and a.confounders and a.alternatives
    assert associate(series([None]*5+list(range(10))),series(range(15))).spearman is None
    with pytest.raises(ValueError):
        associate(x,replace(y,zone="Asia/Kolkata"))


def test_worker():
    class Source:
        def measurements(self):
            return tuple(event(i,i) for i in range(12))+tuple(
                event(i+20,60+i,"sleep","min",start=event(i,i).effective,minutes=60+i)
                for i in range(12))
    args = Source(),"steps",START,START+timedelta(days=12)
    policy,_,history,pair = monitor(*args,pair="sleep",window=11)
    assert policy["unit"]=="1" and history.center==5 and pair.spearman==pytest.approx(1)
    with pytest.raises(PermissionError):
        monitor(*args,pack="diabetes")
