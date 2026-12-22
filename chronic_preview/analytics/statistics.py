"""Descriptive calculations only. Missing observations break the running series."""
from collections import Counter
from math import isfinite
from statistics import correlation


def traces(values, center, alpha=0.25):
    if not 0 < alpha <= 1 or not isfinite(center):
        raise ValueError("invalid parameters")
    ewma, cumulative = center, 0
    for value in values:
        if value is None:
            ewma, cumulative = center, 0
            yield None
        elif not isfinite(value):
            raise ValueError("invalid value")
        else:
            ewma += alpha * (value - ewma)
            cumulative += value - center
            yield ewma, cumulative


def ranks(values):
    counts = Counter(values)
    start = 1
    rank = {}
    for value, n in sorted(counts.items()):
        rank[value] = start + (n - 1) / 2
        start += n
    return [rank[x] for x in values]


def lagged(x, y, lag=0, minimum=10):
    """Positive lag pairs x[i] with later y[i+lag] on aligned calendar grids."""
    if len(x) != len(y) or not 0 <= lag < len(x) or minimum < 10:
        raise ValueError("invalid pairing")
    pairs = [(a,b) for a,b in zip(x,y[lag:]) if a is not None and b is not None]
    if not all(isfinite(v) for pair in pairs for v in pair):
        raise ValueError("invalid value")
    rho = None
    if len(pairs) >= minimum:
        a,b = zip(*pairs)
        if len(set(a)) > 1 and len(set(b)) > 1:
            rho = correlation(ranks(a), ranks(b))
    return len(pairs), len(x)-lag, rho


def documentation(states):
    counts = Counter(states)
    allowed = {"REPORTED_TAKEN", "REPORTED_SKIPPED", "REPORTED_DELAYED", "UNCONFIRMED"}
    if counts.keys() - allowed:
        raise ValueError("expected due occurrences only")
    total = sum(counts.values())
    return {s:(counts[s], 100*counts[s]/total if total else None) for s in sorted(allowed)}
