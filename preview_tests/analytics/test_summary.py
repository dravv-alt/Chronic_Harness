from datetime import date, datetime, timedelta, timezone
from dataclasses import replace
from statistics import mean
from time import perf_counter
import pytest
from chronic_preview.analytics import summarize, compare, describe, period, goal_completion
from chronic_preview.ingestion import Row, prepare

START = date(2025,1,1)


def event(i, value, metric="steps", unit="1", origin="manual", start=None, minutes=60):
    t = start or datetime(2025,1,1,10,tzinfo=timezone.utc)+timedelta(days=i)
    row = Row(schema_version="1", record=f"r{i}",revision=1,metric=metric,unit=unit,
              start=t,end=t+timedelta(minutes=minutes),recorded=t+timedelta(days=1),value=str(value))
    item = prepare(row,row.model_dump_json().encode(),origin,"test")
    return item.approved(item.review_id)


def series(numbers):
    return summarize([event(i,x) for i,x in enumerate(numbers) if x is not None],
                     "steps",START,START+timedelta(days=len(numbers)))


def test_oracles():
    a = series([0,2,None,6,8])
    assert a.coverage == (4,5) and a.mean_daily == 4 and a.days[2].status=="UNKNOWN"
    assert list(a.rolling(2)) == [(1,1),None,None,(7,7)]
    assert describe(a) == dict(median=4,mad=3,quartiles=[1.5,4,6.5],slope_per_day=2)
    assert describe(series([3,3,3]))["slope_per_day"] == 0
    assert describe(series([1,2,3,4,999]))["slope_per_day"] == 1
    assert goal_completion(3000,4000)==.75 and goal_completion(0,None) is None
    assert not series([None]).observed
    assert period(date(2024,2,9),"month")== (date(2024,2,1),date(2024,3,1))
    assert period(START,"week")[0] == date(2024,12,30)


def test_comparison():
    rows=[event(i, n) for i,n in enumerate([0,4,3,6,9])]
    mid=START+timedelta(days=2)
    a=summarize(rows,"steps",START,mid)
    b=summarize(rows,"steps",mid,START+timedelta(days=5))
    assert compare(a,b)==dict(means=(2,6),coverage=((2,2),(3,3)),delta=4,warning=None)
    assert compare(a,replace(b,origins=("new",)))["delta"] is None
    with pytest.raises(ValueError):
        compare(a,replace(b,unit="kg"))
    assert summarize([rows[0],event(6,1,start=rows[0].effective)],"steps",START,mid).days[0].value is None


def test_dst_nutrition_and_sleep():
    t=datetime.fromisoformat("2025-03-09T06:30:00Z")
    bounds=period(t.date(),"day")
    assert summarize([event(0,100,start=t)],"steps",*bounds,"America/New_York").mean_daily==100
    assert summarize([event(0,4,start=t)],"steps",*bounds,"America/Los_Angeles").mean_daily is None
    rows=[event(i,v,"nutrition","kcal",start=t+timedelta(hours=i)) for i,v in enumerate([125,75])]
    assert summarize(rows,"nutrition",*bounds).mean_daily==200
    sleep=[event(i,60,"sleep","min",start=datetime.fromisoformat(s)) for i,s in
           enumerate(["2025-01-01T23:50:00Z","2025-01-03T00:10:00Z"])]
    assert summarize(sleep,"sleep",START,START+timedelta(days=3)).sleep_start_sd_minutes==10


def test_latency():
    rows=[event(i,i*i) for i in range(30)]
    times=[]
    for _ in range(30):
        t=perf_counter()
        summary=summarize(rows,"steps",START,START+timedelta(days=30))
        times.append(perf_counter()-t)
        assert summary.mean_daily==mean(range_value**2 for range_value in range(30))
    print("30-day SQL summary, 30 calls, P95 seconds",sorted(times)[28])
    assert sorted(times)[28]<1
