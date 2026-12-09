"""Evaluation baselines (B1-B3), ablations, probes, statistics, and freeze runner."""

from .baselines import (
    BaselineResult,
    RuleDecisionReader,
    run_b1_chunked_rag,
    run_b2_rolling_summary,
    run_b3_filtered_recency_rag,
)
from .metrics import exact_sign_test, paired_bootstrap_ci
from .run import run_evaluation_suite

__all__ = [
    "BaselineResult",
    "RuleDecisionReader",
    "exact_sign_test",
    "paired_bootstrap_ci",
    "run_b1_chunked_rag",
    "run_b2_rolling_summary",
    "run_b3_filtered_recency_rag",
    "run_evaluation_suite",
]
