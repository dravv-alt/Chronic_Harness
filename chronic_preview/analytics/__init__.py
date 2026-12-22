"""Deterministic summaries over the caller's authorized measurement snapshot."""
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta, timezone
from itertools import combinations
from math import isfinite
import sqlite3
from statistics import fmean, median, pstdev, quantiles
from zoneinfo import ZoneInfo

from ..contracts import CanonicalEvent
from ..reconciliation import steps

UNITS = {"steps":"1", "nutrition":"kcal", "sleep":"min", "pulse":"/min",
         "weight":"kg", "systolic":"mm[Hg]", "diastolic":"mm[Hg]"}


@dataclass(frozen=True)
class Day:
    day: date
    value: float | None
    samples: int
    status: str
    refs: tuple[str, ...]


@dataclass(frozen=True)
class Summary:
    metric: str
    unit: str
    zone: str
    method: str
    days: tuple[Day, ...]
    origins: tuple[str, ...]
    latest: str | None
    sleep_start_sd_minutes: float | None

    @property
    def observed(self):
        return [d.value for d in self.days if d.value is not None]

    @property
    def coverage(self):
        return len(self.observed), len(self.days)

    @property
    def mean_daily(self):
        return fmean(self.observed) if self.observed else None

    def rolling(self, width):
        if not 1 <= width <= len(self.days):
            raise ValueError("invalid window")
        for i in range(width, len(self.days)+1):
            values = [d.value for d in self.days[i-width:i]]
            yield (None if None in values else (fmean(values), median(values)))


def period(start, kind):
    if kind == "month":
        first = start.replace(day=1)
        return first, (first+timedelta(days=32)).replace(day=1)
    if kind == "week":
        first = start-timedelta(days=start.weekday())
        return first, first+timedelta(days=7)
    if kind == "day":
        return start, start+timedelta(days=1)
    raise ValueError("unknown period")


def summarize(events, metric, start, stop, zone="UTC", *, confirmed_groups=None):
    """Half-open calendar days. Sleep goes to wake day. Never prorate steps."""
    length = (stop-start).days
    if not 1 <= length <= 366 or metric not in UNITS:
        raise ValueError("invalid metric/window")
    tz = ZoneInfo(zone)
    grouped = {start+timedelta(days=i): [] for i in range(length)}
    blocked = set()
    sources, seen = set(), {}
    latest = None
    for raw in events:
        e = CanonicalEvent.model_validate_json(raw.model_dump_json())
        if e.verification != "reviewed" or e.event_type != (
                "blood_pressure" if metric in ("systolic","diastolic") else metric):
            continue
        if e.event_id in seen:
            if seen[e.event_id] != e:
                raise ValueError("conflicting event ID")
            continue
        seen[e.event_id] = e
        local = e.effective.astimezone(tz).date()
        day = e.end.astimezone(tz).date() if metric == "sleep" and e.end else local
        if metric in ("steps","sleep") and not e.end:
            blocked.add(day)
        if metric in ("steps","nutrition") and e.end:
            last = (e.end.astimezone(timezone.utc)-timedelta(microseconds=1)).astimezone(tz).date()
            if last != local:
                for d in grouped:
                    if local <= d <= last:
                        blocked.add(d)
                        grouped[d].append(e)
                continue
        if day in grouped:
            grouped[day].append(e)

    method = "SUM" if metric in ("steps","sleep","nutrition") else "AVG"
    output, starts = [], []
    with closing(sqlite3.connect(":memory:")) as sql:
        sql.execute("CREATE TABLE samples(value REAL)")
        for day, rows in grouped.items():
            refs = tuple(sorted(e.event_id for e in rows))
            origins = {e.source.origin for e in rows}
            sources.update(origins)
            for e in rows:
                latest = max(latest or e.recorded_at, e.recorded_at)
            status = "DOCUMENTED" if rows else "UNKNOWN"
            if day in blocked:
                status = "INTERVAL_REVIEW"
            elif rows and metric == "steps":
                _, status = steps(rows, confirmed_groups=confirmed_groups)
                if status == "DOCUMENTED":
                    rows = list({(confirmed_groups or {}).get(e.event_id,e.event_id):e for e in rows}.values())
            elif len(origins) > 1:
                status = "SOURCE_CHANGE"
            elif metric in ("sleep","nutrition"):
                ordered = sorted(rows, key=lambda e:e.effective)
                if any(a.end and a.end > b.effective for a,b in zip(ordered, ordered[1:])):
                    status = "AMBIGUOUS_OVERLAP"
            value = None
            if status == "DOCUMENTED":
                sql.execute("DELETE FROM samples")
                sql.executemany("INSERT INTO samples VALUES(?)",
                    [(e.components[int(metric=="diastolic")],) for e in rows])
                value = sql.execute(f"SELECT {method}(value) FROM samples").fetchone()[0]
                if not isfinite(value):
                    raise ValueError("nonfinite aggregate")
                if metric == "sleep":
                    t = min(e.effective for e in rows).astimezone(tz)
                    starts.append((60*t.hour+t.minute-720)%1440)
            output.append(Day(day,value,len(rows) if value is not None else 0,status,refs))
    return Summary(metric,UNITS[metric],zone,method,tuple(output),tuple(sorted(sources)),
                   latest.isoformat() if latest else None, pstdev(starts) if len(starts)>1 else None)


def compare(a, b):
    if (a.metric,a.unit,a.zone,a.method) != (b.metric,b.unit,b.zone,b.method):
        raise ValueError("incompatible summaries")
    means = a.mean_daily, b.mean_daily
    warning = None
    if None in means:
        warning = "INSUFFICIENT"
    elif a.origins != b.origins or len(a.origins)!=1:
        warning = "SOURCE_CHANGE"
    elif a.days[-1].day >= b.days[0].day:
        warning = "OVERLAPPING_WINDOWS"
    elif any(s.coverage[0]!=s.coverage[1] for s in (a,b)):
        warning = "INCOMPLETE"
    return dict(means=means,coverage=(a.coverage,b.coverage),warning=warning,
                delta=None if warning else means[1]-means[0])


def describe(series):
    pairs = [(i,d.value) for i,d in enumerate(series.days) if d.value is not None]
    if not pairs or len(series.origins)!=1:
        return None
    values = series.observed
    center = median(values)
    slope = median((b-a)/(j-i) for (i,a),(j,b) in combinations(pairs,2)) if len(pairs)>1 else None
    return dict(median=center, mad=median(abs(x-center) for x in values),
                quartiles=quantiles(values,n=4,method="inclusive") if len(values)>1 else None,
                slope_per_day=slope)


def goal_completion(value, agreed_goal):
    if agreed_goal is None or value is None:
        return None
    if not isfinite(agreed_goal) or agreed_goal <= 0:
        raise ValueError("invalid goal")
    return value/agreed_goal
