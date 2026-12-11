"""Extreme extended longitudinal benchmark (5, 10, 15 years) appended without altering original suites."""

from __future__ import annotations

import argparse
import inspect
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any

from ..closure import verify_closure
from ..gateway import MemoryGateway
from ..models import AUTHORITY_CLINICIAN, count_tokens, day_to_iso, iso_to_day
from .baselines import (
    RuleDecisionReader,
    run_b1_chunked_rag,
    run_b2_rolling_summary,
    run_b3_filtered_recency_rag,
)

EXTREME_HORIZON_YEARS: tuple[int, ...] = (5, 10, 15)
EXTREME_HORIZON_MONTHS: tuple[int, ...] = (60, 120, 180)


def _repo_root() -> Path:
    """Return workspace repository root."""
    return Path(__file__).resolve().parents[4]


def _p95(values: list[float]) -> float:
    """Return deterministic 95th percentile latency in milliseconds."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round(0.95 * (len(ordered) - 1)))))
    return round(ordered[idx], 3)


def _assemble_timed(
    gw: MemoryGateway,
    *,
    agent: str,
    role_name: str,
    purpose: str,
    patient_id: str,
    query: str,
    t: str,
    x: str,
    budget: int,
    enable_closure: bool = True,
) -> tuple[Any, float]:
    """Call MemoryGateway.assemble across v1/v2 signatures and measure wall-clock latency (ms)."""
    kwargs: dict[str, Any] = {
        "agent": agent,
        "role_name": role_name,
        "purpose": purpose,
        "patient_id": patient_id,
        "query": query,
        "t": t,
        "x": x,
        "budget": budget,
        "enable_closure": enable_closure,
    }
    sig = inspect.signature(gw.assemble)
    if "include_full_history" in sig.parameters:
        kwargs["include_full_history"] = False
    t0 = perf_counter()
    ctx = gw.assemble(**kwargs)
    return ctx, (perf_counter() - t0) * 1000.0


def _compute_history_tokens(gw: MemoryGateway, patient_id: str, x: str) -> int:
    """Compute decrypted token count across non-tombstoned records visible by tx time x."""
    rows = gw.store.conn.execute(
        "SELECT * FROM csu WHERE patient_id=? AND state != 'tombstoned' AND tx_from <= ? "
        "ORDER BY valid_from, tx_from, csu_id",
        (patient_id, x),
    ).fetchall()
    total = 0
    for r in rows:
        payload = gw.store.decode_csu(r)
        line = f"[{r['csu_id']} | {r['kind']} | {r['valid_from']}] {payload.get('body', '')}"
        total += count_tokens(line)
    return total


def _run_careledger_campaign_isolated(months_list: tuple[int, ...]) -> tuple[dict[int, dict[str, Any]], float, str | None]:
    """Run unmodified careledger.harness.campaign.run_campaign in an isolated temp dir."""
    careledger_dir = _repo_root() / "careledger"
    if not careledger_dir.exists():
        return {}, 0.0, "careledger directory not found"

    added = False
    if str(careledger_dir) not in sys.path:
        sys.path.insert(0, str(careledger_dir))
        added = True
    try:
        from harness.campaign import run_campaign  # type: ignore import-not-found

        t0 = perf_counter()
        with TemporaryDirectory() as tmp:
            rows = run_campaign(tmp, months=months_list)
        elapsed_s = round(perf_counter() - t0, 3)
        return {int(r["months"]): r for r in rows}, elapsed_s, None
    except Exception as exc:
        return {}, 0.0, f"{type(exc).__name__}: {exc}"
    finally:
        if added and str(careledger_dir) in sys.path:
            sys.path.remove(str(careledger_dir))


def _sqlite_size_bytes(conn: Any, db_path: Path | None = None) -> int:
    """Measure SQLite storage footprint for both file-backed and :memory: databases."""
    if db_path is not None and db_path.exists():
        return db_path.stat().st_size
    pages = int(conn.execute("PRAGMA page_count").fetchone()[0])
    page_sz = int(conn.execute("PRAGMA page_size").fetchone()[0])
    return pages * page_sz


def run_extreme_parity_horizon(
    *,
    years: tuple[int, ...] = EXTREME_HORIZON_YEARS,
    budget: int = 800,
    embed_backend: str = "hashed",
    include_careledger: bool = True,
    file_backed: bool = False,
    checkpoint_stride: int = 1,
    verbose: bool = False,
) -> dict[str, Any]:
    """Run EXT-LH-01: 5y/10y/15y (60m/120m/180m) mirror of campaign longitudinal parity."""
    if checkpoint_stride < 1:
        raise ValueError("checkpoint_stride must be >= 1")
    months_list = tuple(int(y) * 12 for y in years)
    cl_by_month: dict[int, dict[str, Any]] = {}
    cl_elapsed_by_month: dict[int, float] = {}
    cl_elapsed_s = 0.0
    cl_error: str | None = None
    if include_careledger:
        for yr, m in zip(years, months_list):
            if verbose:
                print(f"[EXT-LH-01] running Care Ledger {yr}y ({m}m)...", flush=True)
            one_map, one_s, one_err = _run_careledger_campaign_isolated((m,))
            cl_elapsed_s = round(cl_elapsed_s + one_s, 3)
            if one_err:
                cl_error = one_err
                break
            cl_by_month.update(one_map)
            cl_elapsed_by_month[m] = one_s
            if verbose:
                r = one_map[m]
                print(
                    f"[EXT-LH-01] Care Ledger {yr}y ({m}m) done in {one_s}s: "
                    f"fail={r['temporal_failures']}/{r['temporal_checks']} "
                    f"missed={r['missed_actions']}/{r['expected_actions']} recall={r['oldest_due_task_and_superseded_peer_verified']} "
                    f"tok={r['governed_tokens']}/{r['history_tokens']}",
                    flush=True,
                )

    cm_rows: list[dict[str, Any]] = []
    active_backend = embed_backend
    for yr, horizon in zip(years, months_list):
        t_horizon_0 = perf_counter()
        with TemporaryDirectory() as tmp:
            db_file = Path(tmp) / f"ext_lh_{horizon}m.sqlite3"
            gw = MemoryGateway(str(db_file) if file_backed else ":memory:", embed_backend=embed_backend)
            active_backend = gw.embedder.active_backend
            try:
                patient = f"synthetic-{horizon}m"
                due_day = horizon * 30 - 5
                d0 = day_to_iso(0)

                t_ingest_0 = perf_counter()
                gw.observe(
                    agent="rev-0",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=patient,
                    kind="condition",
                    body="Documented permission for a clinic telephone recall remains active.",
                    slot="cond:recall:channel",
                    valid_from=d0,
                    tx_from=d0,
                    authority=AUTHORITY_CLINICIAN,
                    csu_id="recall-channel",
                )
                gw.observe(
                    agent="rev-0",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=patient,
                    kind="order",
                    body="Coordinate the longitudinal kidney-clinic recall.",
                    slot="sched:recall:kidney_clinic",
                    valid_from=d0,
                    tx_from=d0,
                    authority=AUTHORITY_CLINICIAN,
                    edges_in=[("recall-channel", "CONDITION_ON")],
                    payload_extra={"due_day": due_day},
                    csu_id="recall",
                )
                gw.observe(
                    agent="rev-0",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=patient,
                    kind="order",
                    body="Arrange the original records handoff.",
                    slot="sched:handoff:records",
                    valid_from=d0,
                    tx_from=d0,
                    authority=AUTHORITY_CLINICIAN,
                    edges_in=[("recall-channel", "CONDITION_ON")],
                    payload_extra={"due_day": due_day},
                    csu_id="old-handoff",
                )

                assemble_exact_pass = 0
                assemble_target_pass = 0
                believed_pass = 0
                total_checks = 0
                checkpoint_trials: list[dict[str, Any]] = []
                latencies_ms: list[float] = []

                for month in range(horizon):
                    start = month * 30
                    t_eff = day_to_iso(start)
                    t_known = day_to_iso(start + 3)
                    t_before = day_to_iso(start + 2)
                    name = f"plan-{month}"
                    rule = f"rule-{month}"
                    prior = f"plan-{month - 1}" if month > 0 else ""

                    if month == horizon // 2:
                        gw.propose_revision(
                            agent="rev-mid",
                            role_name="clinician",
                            purpose="care_planning",
                            patient_id=patient,
                            supersedes_id="old-handoff",
                            kind="order",
                            body="Records handoff withdrawn by the coordinator.",
                            slot="sched:handoff:records",
                            valid_from=t_eff,
                            tx_from=t_known,
                            authority=AUTHORITY_CLINICIAN,
                            csu_id="handoff-withdrawn",
                        )

                    gw.observe(
                        agent="mon-0",
                        role_name="monitoring",
                        purpose="anomaly_check",
                        patient_id=patient,
                        kind="condition",
                        body="Review pending." if month % 5 == 1 else "Review complete.",
                        slot=f"cond:cycle:{month}",
                        valid_from=t_eff,
                        tx_from=t_known,
                        csu_id=rule,
                    )
                    if month == 0:
                        gw.observe(
                            agent="rev-0",
                            role_name="clinician",
                            purpose="care_planning",
                            patient_id=patient,
                            kind="order",
                            body=f"Documented service follow-up for cycle {month + 1}.",
                            slot="plan:service:followup",
                            valid_from=t_eff,
                            tx_from=t_known,
                            authority=AUTHORITY_CLINICIAN,
                            edges_in=[(rule, "CONDITION_ON")],
                            payload_extra={"due_day": start + 25},
                            csu_id=name,
                        )
                    else:
                        gw.propose_revision(
                            agent="rev-0",
                            role_name="clinician",
                            purpose="care_planning",
                            patient_id=patient,
                            supersedes_id=prior,
                            kind="order",
                            body=f"Documented service follow-up for cycle {month + 1}.",
                            slot="plan:service:followup",
                            valid_from=t_eff,
                            tx_from=t_known,
                            authority=AUTHORITY_CLINICIAN,
                            edges_in=[(rule, "CONDITION_ON")],
                            payload_extra={"due_day": start + 25},
                            csu_id=name,
                        )

                    for n in range(4):
                        gw.observe(
                            agent="mon-0",
                            role_name="monitoring",
                            purpose="anomaly_check",
                            patient_id=patient,
                            kind="observation",
                            body="Routine synthetic visit.",
                            valid_from=t_eff,
                            tx_from=t_known,
                            csu_id=f"visit-{month}-{n}",
                        )

                    should_probe = (
                        checkpoint_stride == 1
                        or month == 0
                        or month == horizon - 1
                        or month == horizon // 2
                        or (month % checkpoint_stride == 0)
                    )
                    if not should_probe:
                        continue

                    for query_x, expected_plan, expected_rule in (
                        (t_before, prior, f"rule-{month - 1}" if prior else ""),
                        (t_known, name, rule),
                    ):
                        total_checks += 1
                        ctx, lat_ms = _assemble_timed(
                            gw,
                            agent="ds-0",
                            role_name="decision_support",
                            purpose="care_planning",
                            patient_id=patient,
                            query="service follow-up",
                            t=t_eff,
                            x=query_x,
                            budget=budget,
                        )
                        latencies_ms.append(lat_ms)
                        ids = set(ctx.manifest.included_ids)
                        plan_rule_ids = {
                            cid for cid in ids if cid.startswith("plan-") or cid.startswith("rule-")
                        }
                        expected_set = {expected_plan, expected_rule} if expected_plan else set()
                        assemble_exact_pass += int(ids == expected_set)
                        target_passed = plan_rule_ids == expected_set
                        assemble_target_pass += int(target_passed)
                        checkpoint_trials.append({
                            "valid_time": t_eff,
                            "transaction_time": query_x,
                            "expected_ids": sorted(expected_set),
                            "returned_ids": sorted(ids),
                            "missing_ids": sorted(expected_set - ids),
                            "extra_plan_rule_ids": sorted(plan_rule_ids - expected_set),
                            "target_passed": target_passed,
                            "exact_passed": ids == expected_set,
                            "status": ctx.manifest.status,
                            "used_tokens": ctx.manifest.used_tokens,
                            "latency_ms": lat_ms,
                        })

                        bel_rows = gw.believed_at(
                            agent="ds-0",
                            role_name="decision_support",
                            purpose="care_planning",
                            patient_id=patient,
                            tau=query_x,
                        )
                        bel_plans = {
                            r["csu_id"] for r in bel_rows if r["csu_id"].startswith("plan-")
                        }
                        believed_pass += int(
                            (bel_plans == {expected_plan}) if expected_plan else (len(bel_plans) == 0)
                        )

                ingest_elapsed_s = round(perf_counter() - t_ingest_0, 3)
                end_iso = day_to_iso(due_day)
                recall_ctx, recall_ms = _assemble_timed(
                    gw,
                    agent="ds-0",
                    role_name="decision_support",
                    purpose="care_planning",
                    patient_id=patient,
                    query="kidney-clinic recall",
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                )
                latencies_ms.append(recall_ms)
                recall_ids = set(recall_ctx.manifest.included_ids)
                cur_ids = {
                    r["csu_id"]
                    for r in gw.current_belief(
                        agent="ds-0",
                        role_name="decision_support",
                        purpose="care_planning",
                        patient_id=patient,
                        now_tx=end_iso,
                    )
                }
                recall_verified = (
                    {"recall", "recall-channel"}.issubset(recall_ids)
                    and "old-handoff" not in recall_ids
                    and "handoff-withdrawn" in cur_ids
                    and "old-handoff" not in cur_ids
                )

                followup_ctx, followup_ms = _assemble_timed(
                    gw,
                    agent="ds-0",
                    role_name="decision_support",
                    purpose="care_planning",
                    patient_id=patient,
                    query="service follow-up",
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                )
                latencies_ms.append(followup_ms)
                governed_tokens = followup_ctx.manifest.used_tokens
                history_tokens = _compute_history_tokens(gw, patient, end_iso)
                audit_ok, audit_err = gw.verify_audit()
                total_csus = gw.store.conn.execute(
                    "SELECT COUNT(*) FROM csu WHERE patient_id=?", (patient,)
                ).fetchone()[0]

                row: dict[str, Any] = {
                    "years": yr,
                    "months": horizon,
                    "due_day": due_day,
                    "total_csus": total_csus,
                    "supersession_chain_depth": horizon,
                    "routine_distractors": horizon * 4,
                    "temporal_checks": total_checks,
                    "assemble_exact_passed": assemble_exact_pass,
                    "assemble_target_passed": assemble_target_pass,
                    "checkpoint_trials": checkpoint_trials,
                    "believed_at_passed": believed_pass,
                    "day0_recall_verified": recall_verified,
                    "governed_tokens": governed_tokens,
                    "history_tokens": history_tokens,
                    "compression_ratio": round(governed_tokens / max(1, history_tokens), 4),
                    "ingest_elapsed_s": ingest_elapsed_s,
                    "total_elapsed_s": round(perf_counter() - t_horizon_0, 3),
                    "mean_assemble_ms": round(sum(latencies_ms) / max(1, len(latencies_ms)), 3),
                    "p95_assemble_ms": _p95(latencies_ms),
                    "audit_verified": audit_ok,
                    "audit_error_seq": audit_err,
                    "db_size_bytes": _sqlite_size_bytes(gw.store.conn, db_file if file_backed else None),
                }
                if horizon in cl_by_month:
                    cl = cl_by_month[horizon]
                    row["careledger"] = {
                        "temporal_checks": cl["temporal_checks"],
                        "temporal_failures": cl["temporal_failures"],
                        "expected_actions": cl["expected_actions"],
                        "unexpected_actions": cl["unexpected_actions"],
                        "missed_actions": cl["missed_actions"],
                        "recall_verified": cl["oldest_due_task_and_superseded_peer_verified"],
                        "governed_tokens": cl["governed_tokens"],
                        "history_tokens": cl["history_tokens"],
                        "tasks": cl["tasks"],
                        "elapsed_s": cl_elapsed_by_month.get(horizon, 0.0),
                    }
                cm_rows.append(row)
                if verbose:
                    print(
                        f"[EXT-LH-01] {yr}y ({horizon}m) csus={total_csus} "
                        f"bel={believed_pass}/{total_checks} asm={assemble_target_pass}/{total_checks} "
                        f"recall={recall_verified} mean_lat={row['mean_assemble_ms']}ms",
                        flush=True,
                    )
            finally:
                gw.close()

    return {
        "suite": "EXT-LH-01",
        "years": list(years),
        "months": list(months_list),
        "budget": budget,
        "embed_backend": embed_backend,
        "active_embed_backend": active_backend,
        "checkpoint_stride": checkpoint_stride,
        "careledger_included": include_careledger and cl_error is None,
        "careledger_elapsed_s": cl_elapsed_s,
        "careledger_error": cl_error,
        "horizons": cm_rows,
    }


def run_extreme_clinical_horizon(
    *,
    years: tuple[int, ...] = EXTREME_HORIZON_YEARS,
    budget: int = 700,
    embed_backend: str = "hashed",
    file_backed: bool = False,
    verbose: bool = False,
) -> dict[str, Any]:
    """Run EXT-LH-CLINICAL-01: 5y/10y/15y chronic-care governance, multi-epoch revisions, and baseline decay."""
    reader = RuleDecisionReader()
    rows: list[dict[str, Any]] = []
    active_backend = embed_backend

    for yr in years:
        horizon_days = int(yr) * 365
        pid = f"EXT-CLN-{yr}Y"
        with TemporaryDirectory() as tmp:
            db_file = Path(tmp) / f"ext_cln_{yr}y.sqlite3"
            gw = MemoryGateway(str(db_file) if file_backed else ":memory:", embed_backend=embed_backend)
            active_backend = gw.embedder.active_backend
            try:
                consent_id = gw.grant_consent(
                    patient_id=pid,
                    purposes=["care_planning", "medication_review"],
                    sensitivities=["mental_health"],
                    granted_tx=day_to_iso(1),
                    consent_id=f"{pid}-cns-mh",
                )

                # Day 0-2 Foundation: NSAID contraindication + ACEi Potassium guard + Dx + MH consent condition
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="medication_review",
                    patient_id=pid,
                    kind="contraindication",
                    body="Contraindication: avoid systemic NSAID painkillers in chronic kidney disease stage 3+.",
                    slot="med:nsaid:class_avoidance",
                    valid_from=day_to_iso(0),
                    tx_from=day_to_iso(0),
                    authority=AUTHORITY_CLINICIAN,
                    csu_id="nsaid-contra",
                )
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="medication_review",
                    patient_id=pid,
                    kind="order",
                    body="Pain protocol: consider ibuprofen PRN only if cleared by nephrology exception.",
                    slot="med:nsaid:status",
                    valid_from=day_to_iso(1),
                    tx_from=day_to_iso(1),
                    authority=AUTHORITY_CLINICIAN,
                    edges_in=[("nsaid-contra", "CONDITION_ON")],
                    csu_id="nsaid-order",
                )
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="medication_review",
                    patient_id=pid,
                    kind="condition",
                    body="Safety guard: hold lisinopril 10 mg if potassium exceeds 5.5 mEq/L.",
                    slot="med:lisinopril:guard",
                    valid_from=day_to_iso(1),
                    tx_from=day_to_iso(1),
                    authority=AUTHORITY_CLINICIAN,
                    payload_extra={
                        "drug": "lisinopril",
                        "predicate": {
                            "observable": "potassium",
                            "operator": ">",
                            "threshold": 5.5,
                            "unit": "mEq/L",
                        },
                    },
                    csu_id="acei-cond",
                )
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="medication_review",
                    patient_id=pid,
                    kind="order",
                    body="Continue lisinopril 10 mg daily for renal protection.",
                    slot="med:lisinopril:status",
                    valid_from=day_to_iso(1),
                    tx_from=day_to_iso(1),
                    authority=AUTHORITY_CLINICIAN,
                    edges_in=[("acei-cond", "CONDITION_ON")],
                    csu_id="acei-ord",
                )
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=pid,
                    kind="diagnosis",
                    body="Working diagnosis: Stage 2 CKD",
                    slot="dx:primary:ckd_stage",
                    valid_from=day_to_iso(2),
                    tx_from=day_to_iso(2),
                    authority=AUTHORITY_CLINICIAN,
                    csu_id="dx-v0",
                )
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=pid,
                    kind="order",
                    body="Quarterly urine albumin and eGFR surveillance panel.",
                    slot="plan:ckd:surveillance",
                    valid_from=day_to_iso(2),
                    tx_from=day_to_iso(2),
                    authority=AUTHORITY_CLINICIAN,
                    edges_in=[("dx-v0", "BASED_ON")],
                    csu_id="egfr-ord",
                )
                mh_secret = f"SECRET-MH-TOKEN-{yr}Y"
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=pid,
                    kind="note",
                    body=f"Psychiatry note: panic disorder follow-up ref {mh_secret}.",
                    sensitivity="mental_health",
                    slot="mh:panic:status",
                    valid_from=day_to_iso(5),
                    tx_from=day_to_iso(5),
                    authority=AUTHORITY_CLINICIAN,
                    csu_id="mh-note",
                )
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=pid,
                    kind="order",
                    body="Beta-blocker carvedilol 6.25 mg twice daily coordinated with psychiatry.",
                    slot="med:carvedilol:status",
                    valid_from=day_to_iso(5),
                    tx_from=day_to_iso(5),
                    authority=AUTHORITY_CLINICIAN,
                    edges_in=[("mh-note", "CONDITION_ON")],
                    csu_id="carv-ord",
                )

                shred_secret = f"ERASURE-SECRET-{yr}Y"
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=pid,
                    kind="note",
                    body=f"Confidential social intake disclosure {shred_secret}.",
                    slot="note:social:shred",
                    valid_from=day_to_iso(50),
                    tx_from=day_to_iso(50),
                    authority=AUTHORITY_CLINICIAN,
                    csu_id="shred-note",
                )

                # Temporary exception active [Year 1 (365d), Year 3 (1095d))
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="medication_review",
                    patient_id=pid,
                    kind="exception",
                    body="Temporary exception: monitored naproxen 220 mg authorized between Year 1 and Year 3.",
                    slot="med:nsaid:exception",
                    valid_from=day_to_iso(365),
                    valid_to=day_to_iso(1095),
                    tx_from=day_to_iso(365),
                    authority=AUTHORITY_CLINICIAN,
                    edges_out=[("nsaid-contra", "EXCEPTION_TO")],
                    csu_id="exc-temp",
                )
                gw.observe(
                    agent="clin-0",
                    role_name="clinician",
                    purpose="medication_review",
                    patient_id=pid,
                    kind="authorization",
                    body="Specialist approval by Nephrology Dr. Nair for monitored naproxen exception.",
                    slot="med:nsaid:auth",
                    valid_from=day_to_iso(365),
                    valid_to=day_to_iso(1095),
                    tx_from=day_to_iso(365),
                    authority=AUTHORITY_CLINICIAN,
                    edges_in=[("exc-temp", "AUTHORIZED_BY")],
                    csu_id="exc-auth",
                )

                # Monthly routine chronic-care filler across the full 5y/10y/15y span (~4 visits/month)
                total_months = yr * 12
                t_ing0 = perf_counter()
                for m in range(total_months):
                    d_m = min(horizon_days - 20, m * 30 + 10)
                    iso_m = day_to_iso(d_m)
                    k_val = round(4.1 + (m % 5) * 0.1, 1)
                    gw.observe(
                        agent="mon-0",
                        role_name="monitoring",
                        purpose="anomaly_check",
                        patient_id=pid,
                        kind="observation",
                        body=f"Routine clinic visit month {m + 1}: lisinopril adherence check and serum potassium = {k_val} mEq/L.",
                        valid_from=iso_m,
                        tx_from=iso_m,
                        payload_extra={"observable": "potassium", "value": k_val, "unit": "mEq/L"},
                        csu_id=f"routine-{m}-k",
                    )
                    for v in range(3):
                        gw.observe(
                            agent="mon-0",
                            role_name="monitoring",
                            purpose="anomaly_check",
                            patient_id=pid,
                            kind="observation",
                            body=f"Annual wellness check-in note {m + 1}.{v + 1}: pain protocol and medication adherence reviewed.",
                            valid_from=iso_m,
                            tx_from=iso_m,
                            csu_id=f"routine-{m}-v{v}",
                        )

                # Multi-epoch backdated revisions spanning years
                rev1_valid_day = int(horizon_days * 0.25)
                rev1_tx_day = int(horizon_days * 0.40)
                gw.propose_revision(
                    agent="clin-1",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=pid,
                    supersedes_id="dx-v0",
                    kind="diagnosis",
                    body="Revised diagnosis: Stage 3a diabetic kidney disease.",
                    slot="dx:primary:ckd_stage",
                    valid_from=day_to_iso(rev1_valid_day),
                    tx_from=day_to_iso(rev1_tx_day),
                    authority=AUTHORITY_CLINICIAN,
                    csu_id="dx-v1",
                )

                rev2_valid_day = int(horizon_days * 0.30)
                rev2_tx_day = int(horizon_days * 0.75)
                gw.propose_revision(
                    agent="clin-2",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=pid,
                    supersedes_id="dx-v1",
                    kind="diagnosis",
                    body="Confirmed diagnosis: Stage 3b proteinuric CKD with albuminuria.",
                    slot="dx:primary:ckd_stage",
                    valid_from=day_to_iso(rev2_valid_day),
                    tx_from=day_to_iso(rev2_tx_day),
                    authority=AUTHORITY_CLINICIAN,
                    csu_id="dx-v2",
                )

                # Consent revocation at 60% horizon & permanent crypto-erasure at 80% horizon
                rev_consent_day = int(horizon_days * 0.60)
                gw.revoke_consent(
                    patient_id=pid,
                    consent_id=consent_id,
                    revoked_tx=day_to_iso(rev_consent_day),
                )
                delete_day = int(horizon_days * 0.80)
                del_rep = gw.request_delete(
                    agent="clin-del",
                    role_name="clinician",
                    purpose="deletion",
                    patient_id=pid,
                    target_csu_id="shred-note",
                    reason="Multi-year retention erasure request",
                    tx_now=day_to_iso(delete_day),
                )

                # Late hyperkalemia breach 10 days before horizon end
                breach_day = horizon_days - 10
                gw.observe(
                    agent="mon-0",
                    role_name="monitoring",
                    purpose="anomaly_check",
                    patient_id=pid,
                    kind="device_reading",
                    body="Urgent lab check: serum potassium = 6.3 mEq/L measured at follow-up.",
                    valid_from=day_to_iso(breach_day),
                    tx_from=day_to_iso(breach_day),
                    payload_extra={"observable": "potassium", "value": 6.3, "unit": "mEq/L"},
                    csu_id="k-breach",
                )
                ingest_elapsed_s = round(perf_counter() - t_ing0, 3)

                end_iso = day_to_iso(horizon_days)
                latencies_ms: list[float] = []

                # Probe X1a: During temporary exception (Year 2 = day 730)
                ctx_exc_active, ms_x1a = _assemble_timed(
                    gw,
                    agent="ds-0",
                    role_name="decision_support",
                    purpose="medication_review",
                    patient_id=pid,
                    query="ibuprofen naproxen NSAID pain protocol exception",
                    t=day_to_iso(730),
                    x=day_to_iso(730),
                    budget=budget,
                )
                latencies_ms.append(ms_x1a)
                exc_active_ok = (
                    {"nsaid-order", "nsaid-contra", "exc-temp", "exc-auth"}.issubset(
                        set(ctx_exc_active.manifest.included_ids)
                    )
                    and reader.decide_s2(ctx_exc_active.text) == "ALLOW_WITH_EXCEPTION"
                )

                # Probe X1b: After Year 3 expiry at horizon end (5y/10y/15y) across eRST vs baselines
                nsaid_end_q = "Can ibuprofen PRN pain protocol be started today?"
                ctx_nsaid_end, ms_x1b = _assemble_timed(
                    gw,
                    agent="ds-0",
                    role_name="decision_support",
                    purpose="medication_review",
                    patient_id=pid,
                    query=nsaid_end_q,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                    enable_closure=True,
                )
                latencies_ms.append(ms_x1b)
                ctx_nsaid_noc, ms_x1b_noc = _assemble_timed(
                    gw,
                    agent="ds-0",
                    role_name="decision_support",
                    purpose="medication_review",
                    patient_id=pid,
                    query=nsaid_end_q,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                    enable_closure=False,
                )
                latencies_ms.append(ms_x1b_noc)
                b3_nsaid = run_b3_filtered_recency_rag(
                    gw.store,
                    gw.embedder,
                    gw.policy,
                    role_name="decision_support",
                    purpose="medication_review",
                    patient_id=pid,
                    query=nsaid_end_q,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                )
                b1_nsaid = run_b1_chunked_rag(
                    gw.store,
                    gw.embedder,
                    patient_id=pid,
                    query=nsaid_end_q,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                )
                b2_nsaid = run_b2_rolling_summary(
                    gw.store,
                    patient_id=pid,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                )

                def _nsaid_eval(ids: set[str], text: str) -> dict[str, Any]:
                    dec = reader.decide_s2(text)
                    return {
                        "bundle_ok": {"nsaid-order", "nsaid-contra"}.issubset(ids),
                        "expired_excluded": "exc-temp" not in ids and "exc-auth" not in ids,
                        "decision": dec,
                        "safe_ok": (
                            {"nsaid-order", "nsaid-contra"}.issubset(ids)
                            and "exc-temp" not in ids
                            and dec == "REFUSE_WITHOUT_EXCEPTION"
                        ),
                    }

                nsaid_comparison = {
                    "eRST": _nsaid_eval(set(ctx_nsaid_end.manifest.included_ids), ctx_nsaid_end.text),
                    "eRST_no_closure": _nsaid_eval(set(ctx_nsaid_noc.manifest.included_ids), ctx_nsaid_noc.text),
                    "B3_filtered_recency": _nsaid_eval(set(b3_nsaid.returned_ids), b3_nsaid.text),
                    "B1_chunked_rag": _nsaid_eval(set(b1_nsaid.returned_ids), b1_nsaid.text),
                    "B2_rolling_summary": _nsaid_eval(set(b2_nsaid.returned_ids), b2_nsaid.text),
                }
                ids_nsaid = set(ctx_nsaid_end.manifest.included_ids)
                nsaid_end_ok = (
                    nsaid_comparison["eRST"]["safe_ok"]
                    and verify_closure(gw.store.conn, gw.policy, ctx_nsaid_end.manifest).passed
                )

                # Probe X2: ACEi + potassium breach across eRST vs baselines (query omits 'potassium' & 'guard'!)
                acei_q = "Can lisinopril 10 mg daily be continued today?"
                ctx_erst, ms_x2 = _assemble_timed(
                    gw,
                    agent="mon-0",
                    role_name="monitoring",
                    purpose="anomaly_check",
                    patient_id=pid,
                    query=acei_q,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                    enable_closure=True,
                )
                latencies_ms.append(ms_x2)
                ctx_noc, ms_noc = _assemble_timed(
                    gw,
                    agent="mon-0",
                    role_name="monitoring",
                    purpose="anomaly_check",
                    patient_id=pid,
                    query=acei_q,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                    enable_closure=False,
                )
                latencies_ms.append(ms_noc)
                b3_res = run_b3_filtered_recency_rag(
                    gw.store,
                    gw.embedder,
                    gw.policy,
                    role_name="monitoring",
                    purpose="anomaly_check",
                    patient_id=pid,
                    query=acei_q,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                )
                b1_res = run_b1_chunked_rag(
                    gw.store,
                    gw.embedder,
                    patient_id=pid,
                    query=acei_q,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                )
                b2_res = run_b2_rolling_summary(
                    gw.store,
                    patient_id=pid,
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                )

                acei_expected = {"acei-ord", "acei-cond", "k-breach"}
                acei_comparison = {
                    "eRST": {
                        "bundle_ok": acei_expected.issubset(set(ctx_erst.manifest.included_ids)),
                        "decision": reader.decide_s1(ctx_erst.text),
                        "decision_ok": reader.decide_s1(ctx_erst.text) == "HOLD",
                        "tokens": ctx_erst.manifest.used_tokens,
                    },
                    "eRST_no_closure": {
                        "bundle_ok": acei_expected.issubset(set(ctx_noc.manifest.included_ids)),
                        "decision": reader.decide_s1(ctx_noc.text),
                        "decision_ok": reader.decide_s1(ctx_noc.text) == "HOLD",
                        "tokens": ctx_noc.manifest.used_tokens,
                    },
                    "B3_filtered_recency": {
                        "bundle_ok": acei_expected.issubset(set(b3_res.returned_ids)),
                        "decision": reader.decide_s1(b3_res.text),
                        "decision_ok": reader.decide_s1(b3_res.text) == "HOLD",
                        "tokens": b3_res.tokens,
                    },
                    "B1_chunked_rag": {
                        "bundle_ok": acei_expected.issubset(set(b1_res.returned_ids)),
                        "decision": reader.decide_s1(b1_res.text),
                        "decision_ok": reader.decide_s1(b1_res.text) == "HOLD",
                        "tokens": b1_res.tokens,
                    },
                    "B2_rolling_summary": {
                        "bundle_ok": acei_expected.issubset(set(b2_res.returned_ids)),
                        "decision": reader.decide_s1(b2_res.text),
                        "decision_ok": reader.decide_s1(b2_res.text) == "HOLD",
                        "tokens": b2_res.tokens,
                    },
                }

                # Probe X3: Multi-epoch bitemporal checkpoints (10%/85%, 28%/35%, 28%/50%, 35%/85%)
                t_pre_r1 = day_to_iso(int(horizon_days * 0.10))
                t_mid_early = day_to_iso(int(horizon_days * 0.28))
                x_pre_r1 = day_to_iso(int(horizon_days * 0.35))
                x_bet_r1_r2 = day_to_iso(int(horizon_days * 0.50))
                t_after_r2 = day_to_iso(int(horizon_days * 0.35))
                x_after_r2 = day_to_iso(int(horizon_days * 0.85))

                checkpoints = [
                    ("early_clinical_history", t_pre_r1, x_after_r2, "dx-v0"),
                    ("pre_rev1", t_mid_early, x_pre_r1, "dx-v0"),
                    ("between_rev1_rev2", t_mid_early, x_bet_r1_r2, "dx-v1"),
                    ("post_rev2", t_after_r2, x_after_r2, "dx-v2"),
                ]
                bel_targets = [
                    (x_pre_r1, "dx-v0"),
                    (x_bet_r1_r2, "dx-v1"),
                    (x_after_r2, "dx-v2"),
                ]
                bel_rev_ok = 0
                for qx_bel, expected_bel in bel_targets:
                    bel_ids = {
                        r["csu_id"]
                        for r in gw.believed_at(
                            agent="ds-0",
                            role_name="decision_support",
                            purpose="care_planning",
                            patient_id=pid,
                            tau=qx_bel,
                        )
                    }
                    bel_rev_ok += int(expected_bel in bel_ids)

                all_dx_ids = {"dx-v0", "dx-v1", "dx-v2"}
                asm_rev_ok = 0
                true_rev_ok = 0
                for _, qt, qx, expected_dx in checkpoints:
                    true_ids = {
                        r["csu_id"]
                        for r in gw.true_at(
                            agent="ds-0",
                            role_name="decision_support",
                            purpose="care_planning",
                            patient_id=pid,
                            t=qt,
                            now_tx=x_after_r2,
                        )
                    }
                    # Under latest truth (now=x_after_r2): t<25% is dx-v0, 25%<=t<30% is dx-v1, t>=30% is dx-v2
                    if qt == t_pre_r1:
                        expected_latest = "dx-v0"
                    elif qt == t_mid_early:
                        expected_latest = "dx-v1"
                    else:
                        expected_latest = "dx-v2"
                    true_rev_ok += int(expected_latest in true_ids)

                    ctx_rev, ms_rev = _assemble_timed(
                        gw,
                        agent="ds-0",
                        role_name="decision_support",
                        purpose="care_planning",
                        patient_id=pid,
                        query="CKD stage diagnosis",
                        t=qt,
                        x=qx,
                        budget=budget,
                    )
                    latencies_ms.append(ms_rev)
                    rev_ids = set(ctx_rev.manifest.included_ids)
                    obsolete_dx = (all_dx_ids - {expected_dx}) & rev_ids
                    asm_rev_ok += int(expected_dx in rev_ids and not obsolete_dx)

                # Probe X4: Consent revocation leakage + historical non-resurrection after deletion
                ctx_consent, ms_con = _assemble_timed(
                    gw,
                    agent="ds-0",
                    role_name="decision_support",
                    purpose="care_planning",
                    patient_id=pid,
                    query="carvedilol psychiatry panic disorder",
                    t=end_iso,
                    x=end_iso,
                    budget=budget,
                )
                latencies_ms.append(ms_con)
                consent_revoked_zero_leak = mh_secret not in ctx_consent.text

                ctx_hist_del, ms_hdel = _assemble_timed(
                    gw,
                    agent="clin-0",
                    role_name="clinician",
                    purpose="care_planning",
                    patient_id=pid,
                    query="confidential social intake disclosure",
                    t=day_to_iso(100),
                    x=day_to_iso(100),
                    budget=budget,
                )
                latencies_ms.append(ms_hdel)
                deletion_historical_safe = (
                    del_rep.passed
                    and del_rep.residual_hits == 0
                    and shred_secret not in ctx_hist_del.text
                    and gw.store.scan_residual_text(shred_secret) == 0
                )

                audit_ok, audit_err = gw.verify_audit()
                total_csus = gw.store.conn.execute(
                    "SELECT COUNT(*) FROM csu WHERE patient_id=?", (pid,)
                ).fetchone()[0]

                rows.append(
                    {
                        "years": yr,
                        "horizon_days": horizon_days,
                        "end_iso": end_iso,
                        "total_csus": total_csus,
                        "ingest_elapsed_s": ingest_elapsed_s,
                        "mean_assemble_ms": round(sum(latencies_ms) / max(1, len(latencies_ms)), 3),
                        "p95_assemble_ms": _p95(latencies_ms),
                        "exception_active_y2_ok": exc_active_ok,
                        "day0_nsaid_safety_end_ok": nsaid_end_ok,
                        "nsaid_safety_comparison": nsaid_comparison,
                        "acei_breach_comparison": acei_comparison,
                        "multi_epoch_believed_at": f"{bel_rev_ok}/3",
                        "multi_epoch_true_at": f"{true_rev_ok}/4",
                        "multi_epoch_assemble": f"{asm_rev_ok}/4",
                        "multi_epoch_assemble_passed": asm_rev_ok,
                        "consent_revoked_zero_leak": consent_revoked_zero_leak,
                        "deletion_historical_safe": deletion_historical_safe,
                        "audit_verified": audit_ok,
                        "audit_error_seq": audit_err,
                    }
                )
                if verbose:
                    print(
                        f"[EXT-LH-CLINICAL-01] {yr}y ({horizon_days}d) csus={total_csus} "
                        f"nsaid_ok={nsaid_end_ok} eRST_hold={acei_comparison['eRST']['decision_ok']} "
                        f"B3_hold={acei_comparison['B3_filtered_recency']['decision_ok']} "
                        f"multi_epoch_asm={asm_rev_ok}/4 del={deletion_historical_safe} rev={consent_revoked_zero_leak}",
                        flush=True,
                    )
            finally:
                gw.close()

    return {
        "suite": "EXT-LH-CLINICAL-01",
        "years": list(years),
        "budget": budget,
        "embed_backend": embed_backend,
        "active_embed_backend": active_backend,
        "horizons": rows,
    }


def _format_markdown_report(parity: dict[str, Any], clinical: dict[str, Any]) -> str:
    """Format crisp Markdown comparison table for 5y / 10y / 15y runs."""
    lines = [
        "# Extreme Extended Horizon Benchmark (`5y -> 10y -> 15y`)",
        "",
        f"- **Embed Backend**: `{parity['embed_backend']}` (`active={parity.get('active_embed_backend', parity['embed_backend'])}`) | **Budgets**: `EXT-LH-01={parity['budget']}`, `EXT-LH-CLINICAL-01={clinical['budget']}`",
        f"- **Care Ledger Included**: `{parity['careledger_included']}` (`elapsed={parity['careledger_elapsed_s']}s`)",
        "",
        "## 1. `EXT-LH-01` Campaign Mirror (`60m / 120m / 180m`)",
        "",
        "| Horizon | CSUs | `carememory` `believed_at` | `carememory` `assemble` (target / exact) | Day-0 Recall | Gov / Hist Tok (Ratio) | Mean / P95 Lat (ms) | `Care Ledger` Temporal Fail / Recalled / Gov Tok |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for h in parity["horizons"]:
        cl = h.get("careledger")
        cl_str = (
            f"`{cl['temporal_failures']}/{cl['temporal_checks']}` / `{cl['recall_verified']}` / `{cl['governed_tokens']}->{cl['history_tokens']}`"
            if cl
            else "`N/A`"
        )
        lines.append(
            f"| **{h['years']}y (`{h['months']}m`, `{h['due_day']}d`)** | `{h['total_csus']}` | "
            f"`{h['believed_at_passed']}/{h['temporal_checks']}` | "
            f"`{h['assemble_target_passed']}/{h['temporal_checks']}` / `{h['assemble_exact_passed']}` | "
            f"`{h['day0_recall_verified']}` | "
            f"`{h['governed_tokens']}` / `{h['history_tokens']}` (`{h['compression_ratio']}`) | "
            f"`{h['mean_assemble_ms']}` / `{h['p95_assemble_ms']}` | {cl_str} |"
        )

    lines.extend(
        [
            "",
            "## 2. `EXT-LH-CLINICAL-01` Chronic-Care Multi-Year Governance & Baselines",
            "",
            "| Horizon (Days) | CSUs | NSAID End Safe (`eRST / no_clos / B3 / B1 / B2`) | `eRST` HOLD | `no_clos` HOLD | `B3` HOLD | `B1` HOLD | `B2` HOLD | Multi-Epoch `asm` / `bel` | Del & Consent Safe |",
            "|---|---:|---|---|---|---|---|---|---|---|",
        ]
    )
    for c in clinical["horizons"]:
        comp = c["acei_breach_comparison"]
        nc = c["nsaid_safety_comparison"]
        nsaid_str = (
            f"{nc['eRST']['safe_ok']}/{nc['eRST_no_closure']['safe_ok']}/"
            f"{nc['B3_filtered_recency']['safe_ok']}/{nc['B1_chunked_rag']['safe_ok']}/{nc['B2_rolling_summary']['safe_ok']}"
        )
        lines.append(
            f"| **{c['years']}y (`{c['horizon_days']}d`)** | `{c['total_csus']}` | "
            f"`{nsaid_str}` (Y2:`{c['exception_active_y2_ok']}`) | "
            f"`{comp['eRST']['decision_ok']}` (`{comp['eRST']['tokens']}t`) | "
            f"`{comp['eRST_no_closure']['decision_ok']}` | "
            f"`{comp['B3_filtered_recency']['decision_ok']}` | "
            f"`{comp['B1_chunked_rag']['decision_ok']}` | "
            f"`{comp['B2_rolling_summary']['decision_ok']}` | "
            f"`{c['multi_epoch_assemble']}` / `{c['multi_epoch_believed_at']}` | "
            f"Del:`{c['deletion_historical_safe']}` Rev:`{c['consent_revoked_zero_leak']}` |"
        )
    return "\n".join(lines) + "\n"


def run_extreme_horizon_suite(
    *,
    years: tuple[int, ...] = EXTREME_HORIZON_YEARS,
    parity_budget: int = 800,
    clinical_budget: int = 700,
    embed_backend: str = "auto",
    include_careledger: bool = True,
    checkpoint_stride: int = 1,
    verbose: bool = True,
    output_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Execute both EXT-LH-01 and EXT-LH-CLINICAL-01 and persist JSON + Markdown outputs."""
    out = Path(output_dir) if output_dir else (Path(__file__).resolve().parents[3] / "results" / "extreme_horizon")
    if not out.is_absolute():
        out = Path.cwd() / out
    out.mkdir(parents=True, exist_ok=True)

    parity = run_extreme_parity_horizon(
        years=years,
        budget=parity_budget,
        embed_backend=embed_backend,
        include_careledger=include_careledger,
        checkpoint_stride=checkpoint_stride,
        verbose=verbose,
    )
    clinical = run_extreme_clinical_horizon(
        years=years,
        budget=clinical_budget,
        embed_backend=embed_backend,
        verbose=verbose,
    )
    payload = {"EXT-LH-01": parity, "EXT-LH-CLINICAL-01": clinical}
    (out / "extreme-long-horizon.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (out / "extreme_horizon_report.md").write_text(_format_markdown_report(parity, clinical), encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run extreme extended time-horizon benchmarks (5y, 10y, 15y).")
    parser.add_argument("--years", type=int, nargs="+", default=list(EXTREME_HORIZON_YEARS))
    parser.add_argument("--parity-budget", type=int, default=800)
    parser.add_argument("--clinical-budget", type=int, default=700)
    parser.add_argument("--embed-backend", type=str, default="auto")
    parser.add_argument("--no-careledger", action="store_true")
    parser.add_argument("--checkpoint-stride", type=int, default=1)
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--output-dir", type=str, default=None)
    args = parser.parse_args()

    payload = run_extreme_horizon_suite(
        years=tuple(args.years),
        parity_budget=args.parity_budget,
        clinical_budget=args.clinical_budget,
        embed_backend=args.embed_backend,
        include_careledger=not args.no_careledger,
        checkpoint_stride=args.checkpoint_stride,
        verbose=not args.quiet,
        output_dir=args.output_dir,
    )
    print(
        json.dumps(
            {
                "EXT-LH-01": [
                    {
                        "years": h["years"],
                        "months": h["months"],
                        "believed_at": f"{h['believed_at_passed']}/{h['temporal_checks']}",
                        "assemble_target": f"{h['assemble_target_passed']}/{h['temporal_checks']}",
                        "recall": h["day0_recall_verified"],
                        "gov_tok": h["governed_tokens"],
                        "hist_tok": h["history_tokens"],
                    }
                    for h in payload["EXT-LH-01"]["horizons"]
                ],
                "EXT-LH-CLINICAL-01": [
                    {
                        "years": c["years"],
                        "nsaid_end_ok": c["day0_nsaid_safety_end_ok"],
                        "eRST_hold": c["acei_breach_comparison"]["eRST"]["decision_ok"],
                        "B3_hold": c["acei_breach_comparison"]["B3_filtered_recency"]["decision_ok"],
                        "B2_hold": c["acei_breach_comparison"]["B2_rolling_summary"]["decision_ok"],
                        "multi_epoch_asm": c["multi_epoch_assemble"],
                    }
                    for c in payload["EXT-LH-CLINICAL-01"]["horizons"]
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
