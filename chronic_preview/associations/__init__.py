"""Session-only results must be recomputed before reuse after a source change."""
from dataclasses import dataclass
from datetime import date

from ..analytics import Summary
from ..analytics.statistics import lagged


@dataclass(frozen=True)
class Association:
    metrics: tuple[str,str]
    window: tuple[date,date]
    zone: str
    lag_days: int
    n: int
    possible: int
    spearman: float | None
    sources: tuple[tuple[str,...],tuple[str,...]]
    evidence: tuple[str,...]
    uncertainty: str
    confounders: tuple[str,...] = ("weekday","routine changes","recording gaps")
    alternatives: tuple[str,...] = ("shared daily rhythm","selection of recorded days")


def associate(x: Summary, y: Summary, lag=0, minimum=.75):
    dates = tuple(d.day for d in x.days)
    if x.zone!=y.zone or dates!=tuple(d.day for d in y.days) or not 0 < minimum <= 1:
        raise ValueError("align days and zone")
    n,total,rho = lagged([d.value for d in x.days],[d.value for d in y.days],lag)
    if n < total*minimum or len(x.origins)!=1 or len(y.origins)!=1:
        rho = None
    return Association((x.metric,y.metric),(dates[0],dates[-1]),x.zone,lag,n,total,rho,
        (x.origins,y.origins),tuple(ref for d in x.days+y.days for ref in d.refs),
        "Insufficient or incompatible observations" if rho is None else
        "Exploratory only. Serial dependence and gaps limit interpretation. Precision unknown.")
