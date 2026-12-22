"""Compare the last day to preceding days, excluding the observation itself."""
from dataclasses import dataclass
from statistics import median

from ..analytics import Summary
from ..analytics.statistics import traces


@dataclass(frozen=True)
class Baseline:
    status: str
    coverage: tuple[int,int]
    center: float | None = None
    mad: float | None = None
    deviation: float | None = None
    running: tuple = ()


def baseline(series: Summary, window=28, minimum=.75, disruptions=()):
    if not 3 <= window <= 366 or not 0 < minimum <= 1:
        raise ValueError("invalid history policy")
    days = series.days[-window-1:]
    values = [d.value for d in days[:-1] if d.value is not None]
    coverage = len(values), window
    if any(d.day in disruptions for d in days):
        return Baseline("DISRUPTED",coverage)
    if len(series.origins)>1:
        return Baseline("SOURCE_CHANGE",coverage)
    if len(days)<=window or len(values)<window*minimum or days[-1].value is None:
        return Baseline("INSUFFICIENT",coverage)
    center = median(values)
    mad = median(abs(v-center) for v in values)
    z = (days[-1].value-center)/(1.4826*mad+1e-9) if mad else None
    return Baseline("DESCRIPTIVE" if mad else "ZERO_MAD",coverage,center,mad,z,
                    tuple(traces([d.value for d in days],center)))
