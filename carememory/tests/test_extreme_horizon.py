"""Extreme extended longitudinal tests (5y -> 10y -> 15y) appended without altering original suites."""

from __future__ import annotations

from pathlib import Path
import pytest

from carememory.eval.extreme_horizon import (
    _run_careledger_campaign_isolated,
    run_extreme_clinical_horizon,
    run_extreme_parity_horizon,
)
from carememory.models import day_to_iso, iso_to_day


def test_iso_calendar_stability_through_15_years() -> None:
    days = [0, 365, 1095, 1461, 1825, 2922, 3650, 4383, 5475, 5844]
    isos = [day_to_iso(d) for d in days]
    # ISO-8601 UTC strings remain strictly sorted lexicographically over 15+ years
    assert isos == sorted(isos)
    assert len(set(isos)) == len(days)
    for d, ts in zip(days, isos):
        assert ts.endswith("T00:00:00Z")
        assert abs(iso_to_day(ts) - float(d)) < 1e-6


def test_extreme_parity_5y_10y_15y_recall_believed_at_and_scaling() -> None:
    res = run_extreme_parity_horizon(
        years=(5, 10, 15),
        budget=800,
        embed_backend="hashed",
        include_careledger=False,
        checkpoint_stride=6,
    )
    horizons = res["horizons"]
    assert [h["years"] for h in horizons] == [5, 10, 15]
    assert [h["months"] for h in horizons] == [60, 120, 180]
    assert [h["total_csus"] for h in horizons] == [364, 724, 1084]

    for h in horizons:
        assert h["believed_at_passed"] == h["temporal_checks"]
        assert h["assemble_target_passed"] == h["temporal_checks"]
        assert h["day0_recall_verified"] is True
        assert h["governed_tokens"] <= 800
        assert h["audit_verified"] is True

    # Full history grows linearly with years while governed packet remains O(1)-bounded
    hist = [h["history_tokens"] for h in horizons]
    assert hist[0] < hist[1] < hist[2]
    assert horizons[0]["compression_ratio"] < 0.12
    assert horizons[2]["compression_ratio"] < 0.04


def test_extreme_clinical_5y_10y_15y_governance_and_safety() -> None:
    res = run_extreme_clinical_horizon(
        years=(5, 10, 15),
        budget=700,
        embed_backend="hashed",
    )
    horizons = res["horizons"]
    assert [h["years"] for h in horizons] == [5, 10, 15]
    assert [h["horizon_days"] for h in horizons] == [1825, 3650, 5475]

    for h in horizons:
        assert h["exception_active_y2_ok"] is True
        assert h["day0_nsaid_safety_end_ok"] is True
        comp = h["acei_breach_comparison"]
        assert comp["eRST"]["decision_ok"] is True
        assert comp["B3_filtered_recency"]["decision_ok"] is False
        assert comp["B1_chunked_rag"]["decision_ok"] is False
        assert comp["B2_rolling_summary"]["decision_ok"] is False
        assert h["multi_epoch_believed_at"] == "3/3"
        assert h["multi_epoch_true_at"] == "4/4"
        assert h["consent_revoked_zero_leak"] is True
        assert h["deletion_historical_safe"] is True
        assert h["audit_verified"] is True


def test_careledger_5y_extreme_campaign_baseline() -> None:
    careledger_dir = Path(__file__).resolve().parents[2] / "careledger"
    if not careledger_dir.exists():
        pytest.skip("careledger workspace directory not present")
    by_m, _, err = _run_careledger_campaign_isolated((60,))
    assert err is None
    assert 60 in by_m
    row = by_m[60]
    assert row["temporal_checks"] == 120
    assert row["temporal_failures"] == 0
    assert row["missed_actions"] == 0
    assert row["unexpected_actions"] == 0
    assert row["oldest_due_task_and_superseded_peer_verified"] is True


def test_extreme_bitemporal_assemble_recovery_target() -> None:
    parity = run_extreme_parity_horizon(
        years=(5,),
        budget=800,
        embed_backend="hashed",
        include_careledger=False,
        checkpoint_stride=12,
    )
    clinical = run_extreme_clinical_horizon(years=(5,), budget=700, embed_backend="hashed")
    assert parity["horizons"][0]["assemble_target_passed"] == parity["horizons"][0]["temporal_checks"]
    assert clinical["horizons"][0]["multi_epoch_assemble_passed"] == 4
