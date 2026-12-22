from ...analytics import summarize
from ...associations import associate
from ...baselines import baseline
from ...care_packs import general


def monitor(source, metric, start, stop, *, zone="UTC", pack="general",
            pair=None, lag=0, disruptions=(), window=28, minimum=.75):
    policy = general(pack,metric)
    snapshot = source.measurements()
    series = summarize(snapshot,metric,start,stop,zone)
    result = baseline(series,window,minimum,disruptions)
    association = None
    if pair and result.status != "DISRUPTED":
        general(pack,pair)
        other = summarize(snapshot,pair,start,stop,zone)
        association = associate(series,other,lag,minimum)
    if snapshot != source.measurements():
        raise PermissionError("evidence changed")
    return policy,series,result,association
