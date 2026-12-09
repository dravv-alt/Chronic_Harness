"""Statistical evaluation helpers: paired bootstrap confidence intervals and exact binomial sign tests."""

from __future__ import annotations

import math
import random
from typing import Sequence


def paired_bootstrap_ci(
    values: Sequence[float],
    *,
    n_resamples: int = 2000,
    seed: int = 1234,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Return (mean, ci_low, ci_high) via seed-reproducible cluster/unit bootstrap."""
    n = len(values)
    if n == 0:
        return 0.0, 0.0, 0.0
    mean_v = sum(values) / n
    if n == 1:
        return mean_v, mean_v, mean_v
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_resamples):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo_idx = max(0, int(math.floor((alpha / 2.0) * n_resamples)))
    hi_idx = min(n_resamples - 1, int(math.ceil((1.0 - alpha / 2.0) * n_resamples)) - 1)
    return round(mean_v, 4), round(means[lo_idx], 4), round(means[hi_idx], 4)


def exact_sign_test(
    a_scores: Sequence[float],
    b_scores: Sequence[float],
) -> dict[str, float | int]:
    """Two-sided exact binomial sign test over paired outcomes (ties excluded)."""
    if len(a_scores) != len(b_scores):
        raise ValueError("Paired score sequences must have equal length")
    wins_a = 0
    wins_b = 0
    ties = 0
    for a, b in zip(a_scores, b_scores):
        if a > b:
            wins_a += 1
        elif b > a:
            wins_b += 1
        else:
            ties += 1
    n = wins_a + wins_b
    if n == 0:
        return {"wins_a": 0, "wins_b": 0, "ties": ties, "n_discordant": 0, "p_value": 1.0}
    k = min(wins_a, wins_b)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) * (0.5**n)
    p_val = min(1.0, 2.0 * tail)
    return {
        "wins_a": wins_a,
        "wins_b": wins_b,
        "ties": ties,
        "n_discordant": n,
        "p_value": round(p_val, 6),
    }
