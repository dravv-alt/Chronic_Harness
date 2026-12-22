"""Process-local, read-only registry for a host-selected visit."""
from dataclasses import dataclass
from datetime import date
from zoneinfo import ZoneInfoNotFoundError
from ..workers.analytics import compare_periods
from threading import Lock
from typing import Literal

from ..contracts import Contract, FieldName, Id, Status, ToolRequest, WorkflowRequest
from ..gateway import VisitReader, utc
from ..verification import verified
from ..run_store import digest
from ..workflow import render
from ..workers.runtime import Team


class Args(Contract):
    idempotency_key: Id


class FieldArgs(Args):
    field: FieldName


class PeriodArgs(Args):
    metric: Literal["steps","weight","pulse","sleep","nutrition"]
    start: str
    middle: str
    stop: str
    zone: str = "UTC"


class Comparison(Contract):
    metric: str
    unit: str
    zone: str
    daily_method: str
    bounds: tuple[str,str,str]
    means: tuple[float | None,float | None]
    coverage: tuple[tuple[int,int],tuple[int,int]]
    delta: float | None
    warning: str | None
    refs: tuple[Id,...]


class DeviceRecord(Contract):
    metric: Literal["steps","pulse","weight","nutrition","sleep"]
    value: str
    unit: str
    source: Id
    origin: str
    start: str
    end: str | None
    recorded: str
    interpretation: str


class Record(Contract):
    field: FieldName
    status: Status
    value: str | None
    unit: str | None
    source: Id | None
    date: str | None
    quote: str | None


class Result(Contract):
    status: Status
    method: Literal["verified_visit","synthetic_device"] = "verified_visit"
    window: tuple[str, str] | None = None
    freshness: str | None = None
    coverage: tuple[int, int] | None = None
    records: tuple[Record, ...] = ()
    questions: tuple[str, ...] = ()
    measurements: tuple[DeviceRecord, ...] = ()
    warnings: tuple[str, ...] = ()
    error: Id | None = None
    comparison: Comparison | None = None
    continuation: None = None


@dataclass(frozen=True)
class Tool:
    description: str
    args: type[Args] = Args
    version: str = "1"
    mode: str = "read"
    role: str = "patient"
    purpose: str = "care_planning"
    budget: int = 1024
    result: type[Result] = Result
    replay: str = "reauthorize_and_refresh"


TOOLS = {
    "memory_get_visit_field": Tool("Read one verified field for the selected visit.", FieldArgs),
    "memory_get_evidence": Tool("Resolve a field to its verified source clause.", FieldArgs),
    "health_get_observations": Tool("List verified numeric visit readings and units."),
    "health_get_coverage": Tool("Count verified fields and report unavailable fields."),
    "consultation_get_questions": Tool("List unresolved visit questions."),
    "consultation_prepare_report": Tool("Prepare a documented visit summary and gaps."),
}


DEVICE_TOOLS = {
    "analytics_compare_periods": Tool("Compare observed daily means in adjacent calendar windows.", PeriodArgs),
    "device_read_measurements": Tool("Read reviewed synthetic adapter samples only."),
    "device_get_sync_status": Tool("Inspect synthetic coverage and last local receipt."),
}


def failure(status, reason):
    return Result(schema_version="1", status=status, error=reason)


class Dispatcher:
    """One owner and request per local launch. Never cache record contents."""
    def __init__(self, reader: VisitReader, request: WorkflowRequest, max_bytes=8192, *, connection=None):
        self.connection = connection
        self.tools = TOOLS | (DEVICE_TOOLS if connection else {})
        self.reader, self.request = reader, request
        self.max_bytes = max_bytes
        self.keys = {}
        self.lock = Lock()

    def discover(self):
        try:
            actor = self.reader.authorize_at_delivery(self.request)
        except PermissionError:
            return {}
        return {name: tool for name, tool in self.tools.items()
                if (name not in DEVICE_TOOLS or (self.connection.channel.key and self.connection.grants))
                and tool.purpose == actor["purpose"] and tool.role == self.request.audience}

    def call(self, name, arguments):
        if not isinstance(name, str) or name not in self.tools:
            return failure("INVALID", "UNKNOWN_TOOL")
        with self.lock:
            try:
                tool = self.discover().get(name)
                if not tool:
                    return failure("RESTRICTED", "DENIED")
                args = tool.args.model_validate(arguments)
                data = args.model_dump(exclude={"schema_version", "idempotency_key"})
                request = ToolRequest(schema_version="1", version=tool.version, name=name,
                                      idempotency_key=args.idempotency_key, args=data)
                key = digest(request.idempotency_key)
                fingerprint = digest(request.model_dump_json())
                if key not in self.keys and len(self.keys) >= 256:
                    return failure("BUDGET_LIMITED", "SESSION_LIMIT")
                if self.keys.setdefault(key, fingerprint) != fingerprint:
                    return failure("INVALID", "CHANGED_PAYLOAD")
                if name in DEVICE_TOOLS:
                    result = self._compare(args) if name=="analytics_compare_periods" else self._device(name)
                    self.connection.require("read")
                else:
                    result = self._read(name, data.get("field"), tool.budget)
                self.reader.authorize_at_delivery(self.request)
                encoded = result.model_dump_json()
                if len(encoded.encode()) > self.max_bytes:
                    return failure("BUDGET_LIMITED", "OVERSIZE")
                return tool.result.model_validate_json(encoded)
            except PermissionError:
                return failure("RESTRICTED", "DENIED")
            except (ValueError, TypeError, ZoneInfoNotFoundError):
                return failure("INVALID", "INVALID_INPUT")
            except TimeoutError:
                return failure("EXECUTION_FAILURE", "TIMEOUT")
            except Exception:
                return failure("EXECUTION_FAILURE", "UNAVAILABLE")

    def _compare(self, args):
        if args.metric not in self.connection.grants:
            raise PermissionError()
        bounds = (args.start,args.middle,args.stop)
        start, mid, stop = map(date.fromisoformat, bounds)
        a,b,values = compare_periods(self.connection,args.metric,(start,mid),(mid,stop),args.zone)
        result = Comparison(schema_version="1",metric=args.metric,unit=a.unit,zone=a.zone,
            daily_method=a.method,bounds=bounds,**values,
            refs=tuple(ref for d in a.days+b.days for ref in d.refs))
        return Result(schema_version="1",method="synthetic_device",comparison=result,
            status="UNKNOWN" if result.warning else "SUPPORTED",
            freshness=self.connection.status()["last_sync"],warnings=("SYNTHETIC_ONLY","NO_LIVE_SYNC"))

    def _device(self, name):
        status = self.connection.status()
        rows = self.connection.measurements()
        samples = ()
        if name == "device_read_measurements":
            samples = tuple(DeviceRecord(schema_version="1", metric=e.event_type,
                value=e.original, unit=e.unit, source=e.event_id, origin=status["origin"],
                start=e.effective.isoformat(), end=e.end.isoformat() if e.end else None,
                recorded=e.recorded_at.isoformat(),
                interpretation=("session duration, not time asleep" if e.event_type == "sleep"
                                else "synthetic estimate")) for e in rows)
        return Result(schema_version="1", method="synthetic_device",
            status="SUPPORTED" if rows else "UNKNOWN", measurements=samples,
            coverage=(len(status["coverage"]),len(status["permissions"])),
            freshness=status["last_sync"],
            warnings=("SYNTHETIC_ONLY","NO_LIVE_SYNC",*status["unavailable"]))

    def _read(self, name, field, budget):
        req = self.request
        if field:
            if field not in req.sections:
                raise PermissionError()
            req = req.model_copy(update={"sections": (field,)})
        team = Team(self.reader, req.model_copy(update={'report': None}), budget)
        req = team.intake()
        first = team.prepare()
        current = team.verify()
        brief = render(req, first, current)
        records = []
        for f, item in current.items():
            if item == first[f] and verified(f, item, req):
                records.append(Record(schema_version="1", field=f, status=item.status,
                    value=item.value, unit=item.unit, date=item.date, source=item.source,
                    quote=item.quote if name == "memory_get_evidence" else None))
        count = len(records)
        status = "SUPPORTED" if count else "UNKNOWN"
        if field:
            if records:
                status = records[0].status
            else:
                status = current[field].status if not current[field].source else "UNVERIFIED"
        if name == "health_get_observations":
            records = [r for r in records if r.unit]
            if not records:
                status = "UNKNOWN"
        if name in {"health_get_coverage", "consultation_get_questions"}:
            records = []
        questions = tuple(brief["questions"]) if name.startswith("consultation_") else ()
        return Result(schema_version="1", status=status, records=tuple(records),
                      questions=questions, coverage=(count, len(req.sections)),
                      window=(utc(req.effective), utc(req.recorded)), freshness=utc(req.recorded),
                      warnings=("PARTIAL",) if count < len(req.sections) else ())
