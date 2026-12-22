"""Reads are scoped by the caller's vault or device connection."""
from ...analytics import summarize, compare


def compare_periods(source, metric, first, second, zone="UTC"):
    snapshot = source.measurements()
    a, b = (summarize(snapshot,metric,*bounds,zone) for bounds in (first,second))
    result = compare(a,b)
    if source.measurements() != snapshot:
        raise PermissionError("evidence changed")
    return a,b,result
