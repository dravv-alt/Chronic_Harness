"""Synthetic foreground batches. The host selects the source and grants."""
from datetime import datetime, timezone
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from ..device_sync import LocalChannel
from ..ingestion import Row, prepare
from ..reconciliation import Sync
from ..run_store import digest

METRICS = frozenset({"steps","pulse","sleep","nutrition","weight"})


class Sample(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    platform: Literal["android","ios"]
    origin: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,200}$")
    id: str = Field(min_length=1, max_length=200)
    metric: Literal["steps","pulse","sleep","nutrition","weight"]
    start: str
    end: str | None
    recorded: str
    value: str
    unit: str


def canonical_time(text):
    dt = datetime.fromisoformat(text)
    if dt.utcoffset() is None or dt > datetime.now(timezone.utc):
        raise ValueError("invalid device clock")
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


class Connection:
    def __init__(self, vault, platform, origin, grants):
        if platform not in ("android", "ios") or not set(grants) <= METRICS:
            raise ValueError("unsupported source")
        self.sync = Sync(vault)
        self.platform, self.origin = platform, origin
        self.key = digest(platform+"/"+origin)
        self.channel = LocalChannel(self.key)
        self.grants = frozenset(grants)

    def require(self, permission):
        self.sync.vault.require(permission)
        if not self.channel.key or not self.grants:
            raise PermissionError("source unavailable")

    def review(self, packet, sequence):
        self.require("propose")
        raw = self.channel.open(packet, sequence)
        samples = TypeAdapter(list[Sample]).validate_json(raw)
        if not 1 <= len(samples) <= 500:
            raise ValueError("unknown availability or oversized batch")
        result = []
        seen = set()
        for sample in samples:
            if ((sample.platform,sample.origin) != (self.platform,self.origin)
                    or sample.metric not in self.grants):
                raise PermissionError("unapproved source")
            source = digest(sample.metric+"/"+sample.id)
            if source in seen:
                raise ValueError("repeated record")
            seen.add(source)
            fields = dict(schema_version="1",record=source,revision=1,metric=sample.metric,
                start=canonical_time(sample.start),end=canonical_time(sample.end) if sample.end else None,
                recorded=canonical_time(sample.recorded),value=sample.value,unit=sample.unit)
            row = Row.model_validate_json(json.dumps(fields))
            result.append(prepare(row, sample.model_dump_json().encode(), self.key,
                                  self.platform+" "+self.origin, device=True))
        return tuple(result)

    def apply(self, packet, sequence, approvals):
        self.require("approve")
        items = self.review(packet, sequence)
        return self.sync.apply(self.key, sequence, items, approvals)

    def measurements(self):
        self.require("read")
        rows = self.sync.vault.measurements(device_access=self.allowed)
        self.require("read")
        return tuple(e for e in rows if self.allowed(e))

    def allowed(self, event):
        return (bool(self.channel.key) and event.source.origin == self.key
                and event.assertion == "device" and event.event_type in self.grants)

    def status(self):
        self.sync.vault.require("read")
        cursor = self.sync.cursor(self.key)
        active = bool(self.channel.key and self.grants)
        rows = self.measurements() if active else ()
        return dict(mode="SYNTHETIC", platform=self.platform, origin=self.origin,
                    permissions=sorted(self.grants) if active else [],
                    coverage=sorted({e.event_type for e in rows}),
                    unavailable=sorted(METRICS - {e.event_type for e in rows}),
                    last_sync=cursor[2] if cursor and active else None,
                    state="RESTRICTED" if not active else "IMPORTED" if rows else "UNKNOWN",
                    background=False, live=False)
