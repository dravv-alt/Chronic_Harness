import csv
import json
from ..ingestion import Row, prepare

HEADER = "record,revision,metric,start,end,recorded,value,unit"


def parse(line):
    fields = next(csv.reader([line], strict=True))
    data = dict(zip(HEADER.split(","), fields, strict=True))
    data["revision"] = int(data["revision"])
    data["end"] = data["end"] or None
    return Row.model_validate_json(json.dumps(dict(data, schema_version="1")))


def candidates(raw, *, consent=False):
    if consent is not True:
        raise PermissionError("capture refused")
    if len(raw) > 262144:
        raise ValueError("file limit")
    lines = raw.splitlines(keepends=True)
    if not 2 <= len(lines) <= 501 or lines[0].decode().rstrip("\r\n") != HEADER:
        raise ValueError("invalid header or size")
    return tuple(prepare(parse(line.decode()), line, "csv", f"row {i}")
                 for i,line in enumerate(lines[1:], 2))
