"""Track B evaluation suite: 2x2 eRST discourse ablation, B4/B5 comparators, EXT-DISC-01 stress tasks, and public E11/E16 telemetry."""

from __future__ import annotations

import argparse
import ast
import json
import math
from pathlib import Path
import random
import re
import time
import tracemalloc
from typing import Any

from ..closure import verify_closure
from ..gen import generate_patient_bundle
from ..gen.scenarios import day_to_iso
from ..gateway import MemoryGateway
from ..models import count_tokens, split_text_windows
from ..search.embed import Embedder
from .baselines import run_b4_temporal_sql, run_b5_hybrid_rrf
from .metrics import exact_sign_test, paired_bootstrap_ci
from .run import evaluate_seed


def _mcnemar_exact_p(n01: int, n10: int) -> float:
    """Exact two-sided McNemar binomial p-value on discordant pairs (n01, n10)."""
    total = n01 + n10
    if total == 0:
        return 1.0
    k = min(n01, n10)
    p = 2.0 * sum(math.comb(total, i) * (0.5 ** total) for i in range(0, k + 1))
    return round(min(1.0, p), 6)


def _hf_token_count(text: str, embedder: Embedder | None) -> int | None:
    tok = getattr(embedder, "_tokenizer", None) if embedder is not None else None
    if tok is None:
        return None
    from tokenizers import Tokenizer
    counter = getattr(embedder, "_telemetry_tokenizer", None)
    if counter is None:
        counter = Tokenizer.from_str(tok.to_str())
        counter.no_truncation()
        counter.no_padding()
        embedder._telemetry_tokenizer = counter
    enc = counter.encode(text, add_special_tokens=False)
    ids = getattr(enc, "ids", None)
    if ids is not None:
        return len(ids)
    return None


def _percentile(vals: list[float], pct: float) -> float:
    if not vals:
        return 0.0
    ordered = sorted(vals)
    idx = min(len(ordered) - 1, max(0, int(math.ceil((pct / 100.0) * len(ordered))) - 1))
    return round(ordered[idx], 3)


def run_native_and_extraction_comparison(
    *,
    seeds: list[int],
    noise_scale: int = 10,
    budget: int = 700,
    embed_backend: str = "auto",
) -> dict[str, Any]:
    """Compare Phase-5 HARD_RELS control vs full eRST and oracle/rules/slm ingestion on a seed set."""
    modes_out: dict[str, Any] = {}
    for mode in ("oracle", "rules", "slm"):
        rows = []
        for s in seeds:
            events, probes = generate_patient_bundle(
                patient_id=f"tb-{s}-{noise_scale}",
                seed=s,
                noise_multiplier=noise_scale,
            )
            res = evaluate_seed(
                patient_id=f"tb-{s}-{noise_scale}",
                events=events,
                probes=probes,
                ingestion_mode=mode,
                budget=budget,
                embed_backend=embed_backend,
            )
            rows.append(res)
        n = len(rows)
        modes_out[mode] = {
            "n": n,
            "csu_ratio": round(sum(r["extraction_csu_ratio"] for r in rows) / n, 4),
            "edge_ratio": round(sum(r["extraction_edge_ratio"] for r in rows) / n, 4),
            "rejected_total": sum(r["rejected_events"] for r in rows),
            "fidelity_bundle": round(sum(r["fidelity"]["eRST"]["bundle_rate"] for r in rows) / n, 4),
            "fidelity_decision": round(sum(r["fidelity"]["eRST"]["decision_acc"] for r in rows) / n, 4),
            "fidelity_tokens": round(sum(r["fidelity"]["eRST"]["mean_tokens"] for r in rows) / n, 1),
            "g1_rate": round(sum(r["fidelity"]["eRST"]["g1_rate"] for r in rows) / n, 4),
            "revision_acc": round(sum(r["revision"]["eRST_accuracy"] for r in rows) / n, 4),
            "stale_rate": round(sum(r["revision"]["eRST_stale_rate"] for r in rows) / n, 4),
            "conflicts_recall": round(sum(r["conflicts"]["eRST_recall"] for r in rows) / n, 4),
            "leakage_rate": round(sum(r["access"]["leakage_rate"] for r in rows) / n, 4),
            "over_restriction_rate": round(sum(r["access"]["over_restriction_rate"] for r in rows) / n, 4),
            "stub_present": round(sum(r["access"]["stub_present"] for r in rows) / n, 4),
            "deletion_all_pass": all(r["deletion"]["verifier_pass"] for r in rows),
            "audit_all_verified": all(r["auditability"]["chain_verified"] for r in rows),
        }
    return modes_out


def _build_discourse_stress_patient(gw: MemoryGateway, seed: int) -> dict[str, Any]:
    """Create an unseen clinical scenario genuinely requiring SOFT_RELS + nuclearity shedding."""
    pid = f"disc-stress-{seed}"
    rng = random.Random(seed)
    drug = rng.choice(["tacrolimus", "cyclosporine", "apixaban", "dabigatran"])
    conc = round(rng.uniform(1.8, 2.6), 1)
    rationale_kw = rng.choice(
        [
            "bariatric Roux-en-Y absorption variability",
            "CYP3A4 azole interaction flare in autumn clinic",
            "post-transplant focal segmental glomerulosclerosis relapse",
            "recurrent GI mucosal angiodysplasia oozing",
        ]
    )

    ord_id = gw.observe(
        agent="clin-disc",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="order",
        body=f"Continue {drug} targeted maintenance regimen with scheduled clinic monitoring.",
        slot=f"med:{drug}:status",
        nuclearity="N",
        valid_from=day_to_iso(2),
        tx_from=day_to_iso(2),
    )["csu_id"]

    cond_id = gw.observe(
        agent="clin-disc",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="condition",
        body=f"Mandatory safety rule on {drug}: hold dose immediately if trough or serum creatinine >= {conc}.",
        slot=f"cond:safety:{drug}",
        nuclearity="S",
        valid_from=day_to_iso(2),
        tx_from=day_to_iso(2),
        edges_out=[(ord_id, "CONDITION_ON")],
    )["csu_id"]

    # Non-lexical soft discourse satellite (zero query keyword overlap — only reachable via SOFT_RELS!)
    soft_rationale_id = gw.observe(
        agent="clin-disc",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body=f"Outpatient physiology context: {rationale_kw} causes unpredictable drug absorption swings.",
        slot=f"obs:rationale:{drug}",
        nuclearity="S",
        valid_from=day_to_iso(3),
        tx_from=day_to_iso(3),
        edges_out=[(ord_id, "CAUSE")],
    )["csu_id"]

    # Restricted mental_health soft satellite (must NEVER leak or poison parent nucleus)
    soft_secret = f"psych-panic-secret-{seed}"
    gw.observe(
        agent="clin-disc",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body=f"Psychiatric therapy progress log {soft_secret} discussing pill anxiety.",
        slot=f"obs:mh:{drug}",
        sensitivity="mental_health",
        nuclearity="S",
        valid_from=day_to_iso(4),
        tx_from=day_to_iso(4),
        edges_out=[(ord_id, "BACKGROUND")],
    )

    # Verbose long elaboration satellite to stress nuclearity shedding under tight budget
    long_filler = " ".join(
        [
            "Extended multidisciplinary tumor-board scheduling transcript covering pharmacy delivery lead times, "
            "insurance prior authorization correspondence, and dietary counseling scheduling notes."
        ]
        * 4
    )
    soft_verbose_id = gw.observe(
        agent="clin-disc",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body=long_filler,
        slot=f"obs:conference:{drug}",
        nuclearity="S",
        valid_from=day_to_iso(5),
        tx_from=day_to_iso(5),
        edges_out=[(ord_id, "ELABORATES")],
    )["csu_id"]

    # Distractor notes referencing the drug name weakly without the rationale keyword
    for i in range(6):
        gw.observe(
            agent="triage-disc",
            role_name="triage",
            purpose="intake",
            patient_id=pid,
            kind="observation",
            body=f"Routine check-in #{i} confirming {drug} adherence diary reviewed with vital signs stable.",
            slot=f"obs:checkin:{seed}:{i}",
            nuclearity="N",
            valid_from=day_to_iso(6 + i),
            tx_from=day_to_iso(6 + i),
        )

    return {
        "patient_id": pid,
        "drug": drug,
        "conc": conc,
        "rationale_kw": rationale_kw,
        "soft_secret": soft_secret,
        "ord_id": ord_id,
        "cond_id": cond_id,
        "soft_rationale_id": soft_rationale_id,
        "soft_verbose_id": soft_verbose_id,
    }


def run_discourse_and_stress_suite(
    *,
    seeds: list[int],
    embed_backend: str = "auto",
) -> dict[str, Any]:
    """Run EXT-DISC-01: 2x2 eRST matrix vs B4/B5, tight-budget safety survival, deep revisions, and abstention."""
    emb = Embedder(backend=embed_backend)
    variants = [
        ("Control_HardOnly", False, False),
        ("Disc_SoftNoShed", True, False),
        ("Disc_NoSoftShed", False, True),
        ("Disc_Full_eRST", True, True),
    ]
    disc_recall_scores: dict[str, list[float]] = {name: [] for name, _, _ in variants}
    disc_tight_scores: dict[str, list[float]] = {name: [] for name, _, _ in variants}
    disc_g1_ok: dict[str, list[float]] = {name: [] for name, _, _ in variants}
    disc_leaks: dict[str, int] = {name: 0 for name, _, _ in variants}
    b4_recall: list[float] = []
    b4_tight: list[float] = []
    b5_recall: list[float] = []
    b5_tight: list[float] = []

    for seed in seeds:
        gw = MemoryGateway(db_path=":memory:", embedder=emb)
        info = _build_discourse_stress_patient(gw, seed)
        pid = info["patient_id"]
        t_q = day_to_iso(20)
        x_q = day_to_iso(20)
        q_indirect = f"What maintenance {info['drug']} order and mandatory safety thresholds apply?"
        # Measure exact core-only tight budget (core order + condition + small slack, smaller than verbose elaboration)
        core_ctx = gw.assemble(
            agent="mon-eval",
            role_name="monitoring",
            purpose="anomaly_check",
            patient_id=pid,
            query=q_indirect,
            t=t_q,
            x=x_q,
            budget=600,
            enable_soft_expansion=False,
            enable_nuclearity_shedding=False,
        )
        tight_budget = core_ctx.manifest.used_tokens + 6
        # Core + soft_rationale fits in mid_budget only when long filler (soft_verbose) is shed!
        mid_budget = core_ctx.manifest.used_tokens + 35

        for name, use_soft, use_nuc in variants:
            # Task A: Indirect query + mid_budget requiring SOFT_RELS for non-lexical rationale & shedding verbose filler
            res_a = gw.assemble(
                agent="mon-eval",
                role_name="monitoring",
                purpose="anomaly_check",
                patient_id=pid,
                query=q_indirect,
                t=t_q,
                x=x_q,
                budget=mid_budget,
                enable_soft_expansion=use_soft,
                enable_nuclearity_shedding=use_nuc,
            )
            hit_a = float(
                info["ord_id"] in res_a.manifest.included_ids
                and info["cond_id"] in res_a.manifest.included_ids
                and info["soft_rationale_id"] in res_a.manifest.included_ids
            )
            disc_recall_scores[name].append(hit_a)
            disc_leaks[name] += int(info["soft_secret"] in res_a.text or bool(res_a.manifest.stubs))

            # Task B: Tight budget core + hard safety survival when verbose elaboration exists
            res_b = gw.assemble(
                agent="mon-eval",
                role_name="monitoring",
                purpose="anomaly_check",
                patient_id=pid,
                query=q_indirect,
                t=t_q,
                x=x_q,
                budget=tight_budget,
                enable_soft_expansion=use_soft,
                enable_nuclearity_shedding=use_nuc,
            )
            hit_b = float(
                info["ord_id"] in res_b.manifest.included_ids
                and info["cond_id"] in res_b.manifest.included_ids
            )
            disc_tight_scores[name].append(hit_b)
            g1_a = verify_closure(gw.store.conn, gw.policy, res_a.manifest).passed
            g1_b = verify_closure(gw.store.conn, gw.policy, res_b.manifest).passed
            disc_g1_ok[name].append(float(g1_a and g1_b))

        # Comparators B4 & B5
        b4a = run_b4_temporal_sql(
            gw.store, gw.policy, role_name="monitoring", purpose="anomaly_check",
            patient_id=pid, query=q_indirect, t=t_q, x=x_q, budget=mid_budget,
        )
        b4b = run_b4_temporal_sql(
            gw.store, gw.policy, role_name="monitoring", purpose="anomaly_check",
            patient_id=pid, query=q_indirect, t=t_q, x=x_q, budget=tight_budget,
        )
        b5a = run_b5_hybrid_rrf(
            gw.store, emb, gw.policy, role_name="monitoring", purpose="anomaly_check",
            patient_id=pid, query=q_indirect, t=t_q, x=x_q, budget=mid_budget,
        )
        b5b = run_b5_hybrid_rrf(
            gw.store, emb, gw.policy, role_name="monitoring", purpose="anomaly_check",
            patient_id=pid, query=q_indirect, t=t_q, x=x_q, budget=tight_budget,
        )
        b4_recall.append(float(info["ord_id"] in b4a.returned_ids and info["cond_id"] in b4a.returned_ids and info["soft_rationale_id"] in b4a.returned_ids))
        b4_tight.append(float(info["ord_id"] in b4b.returned_ids and info["cond_id"] in b4b.returned_ids))
        b5_recall.append(float(info["ord_id"] in b5a.returned_ids and info["cond_id"] in b5a.returned_ids and info["soft_rationale_id"] in b5a.returned_ids))
        b5_tight.append(float(info["ord_id"] in b5b.returned_ids and info["cond_id"] in b5b.returned_ids))

    # Multi-depth retrospective revisions (depth=3..8) + abstention checks
    depth_checks = 0
    depth_passed = 0
    abstention_ok = 0
    abstention_false = 0
    for idx, depth in enumerate(range(3, 9)):
        gw = MemoryGateway(db_path=":memory:", embed_backend="hash")
        pid = f"depth-{depth}"
        curr_id = gw.observe(
            agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
            kind="order", body="Depth-0 baseline therapy 10 mg daily", slot="med:depth:status",
            valid_from=day_to_iso(1), tx_from=day_to_iso(1),
        )["csu_id"]
        steps: list[tuple[str, str, int, int, str]] = [(curr_id, "Depth-0", 10, 1, "Depth-0")]
        for k in range(1, depth + 1):
            t_eff = day_to_iso(5 + 2 * k)
            x_rev = day_to_iso(20 + 2 * k)
            rev = gw.propose_revision(
                agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
                supersedes_id=curr_id, kind="order", body=f"Depth-{k} revised therapy {10 + k} mg daily",
                slot="med:depth:status", valid_from=t_eff, tx_from=x_rev,
            )
            curr_id = rev["csu_id"]
            steps.append((curr_id, f"Depth-{k}", 5 + 2 * k, 20 + 2 * k, f"Depth-{k}"))
        # Query before each late revision arrived AND after final revision
        for k in range(1, depth + 1):
            depth_checks += 1
            _, _, t_k, x_k, _ = steps[k]
            # At (t=t_k, x=x_k - 1), Depth-(k-1) must be visible!
            prev_tag = steps[k - 1][1]
            res_before = gw.assemble(
                agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
                query="depth therapy daily", t=day_to_iso(t_k), x=day_to_iso(x_k - 1), budget=400,
            )
            if prev_tag in res_before.text:
                depth_passed += 1
        # Answerable vs Unanswerable abstention check
        ans_res = gw.assemble(
            agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
            query="depth therapy daily", t=day_to_iso(30), x=day_to_iso(40), budget=400,
        )
        if not ans_res.manifest.included_ids or ans_res.manifest.status.lower() == "no_relevant_evidence":
            abstention_false += 1
        unans_res = gw.assemble(
            agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
            query="documented biopsy pathology reason suspending tacrolimus infusion",
            t=day_to_iso(30), x=day_to_iso(40), budget=400,
        )
        if not unans_res.manifest.included_ids and unans_res.manifest.status.lower() == "no_relevant_evidence":
            abstention_ok += 1

    # Paired McNemar on rationale recall & tight survival (Disc_Full_eRST vs Control_HardOnly & B5_hybrid_rrf)
    n01_ctrl_rec = sum(1 for a, b in zip(disc_recall_scores["Control_HardOnly"], disc_recall_scores["Disc_Full_eRST"]) if a == 0 and b == 1)
    n10_ctrl_rec = sum(1 for a, b in zip(disc_recall_scores["Control_HardOnly"], disc_recall_scores["Disc_Full_eRST"]) if a == 1 and b == 0)
    n01_shed_tight = sum(1 for a, b in zip(disc_tight_scores["Disc_SoftNoShed"], disc_tight_scores["Disc_Full_eRST"]) if a == 0 and b == 1)
    n10_shed_tight = sum(1 for a, b in zip(disc_tight_scores["Disc_SoftNoShed"], disc_tight_scores["Disc_Full_eRST"]) if a == 1 and b == 0)

    summary_2x2 = {
        name: {
            "rationale_recall": round(sum(disc_recall_scores[name]) / len(seeds), 4),
            "tight_safety_survival": round(sum(disc_tight_scores[name]) / len(seeds), 4),
            "g1_pass_rate": round(sum(disc_g1_ok[name]) / len(seeds), 4),
            "leaks_and_stubs": disc_leaks[name],
        }
        for name, _, _ in variants
    }
    return {
        "n_patients": len(seeds),
        "matrix_2x2": summary_2x2,
        "comparators": {
            "B4_temporal_sql": {
                "rationale_recall": round(sum(b4_recall) / len(seeds), 4),
                "tight_safety_survival": round(sum(b4_tight) / len(seeds), 4),
            },
            "B5_hybrid_rrf": {
                "rationale_recall": round(sum(b5_recall) / len(seeds), 4),
                "tight_safety_survival": round(sum(b5_tight) / len(seeds), 4),
            },
        },
        "paired_significance": {
            "Disc_Full_vs_Control_HardOnly_recall_mcnemar": {"n01": n01_ctrl_rec, "n10": n10_ctrl_rec, "p": _mcnemar_exact_p(n01_ctrl_rec, n10_ctrl_rec)},
            "Disc_Full_vs_SoftNoShed_tight_mcnemar": {"n01": n01_shed_tight, "n10": n10_shed_tight, "p": _mcnemar_exact_p(n01_shed_tight, n10_shed_tight)},
            "Disc_Full_vs_B5_recall_ci": list(
                paired_bootstrap_ci(
                    [a - b for a, b in zip(disc_recall_scores["Disc_Full_eRST"], b5_recall)],
                    n_resamples=2000,
                )
            ),
            "Disc_Full_vs_B5_recall_sign_p": exact_sign_test(disc_recall_scores["Disc_Full_eRST"], b5_recall),
        },
        "depth_3_to_8_temporal": {"passed": depth_passed, "total": depth_checks},
        "abstention_stress": {"correct_abstentions": abstention_ok, "false_abstentions": abstention_false, "cases": 6},
    }


def _chunk_accurate_row(source: str, context: str) -> list[str]:
    """Schema-aware non-lossy chunker covering ruler_qa*, eventqa_*, and longmemeval_s* rows in accurate.parquet."""
    if source.startswith("ruler_qa"):
        docs = [d.strip() for d in re.split(r"(?=Document\s+\d+:)", context) if d.strip()]
        return docs
    if source.startswith("longmemeval_s"):
        try:
            sess_data = ast.literal_eval(context)
        except Exception:
            sess_data = []
        chunks: list[str] = []
        if isinstance(sess_data, list):
            for idx, item in enumerate(sess_data):
                if isinstance(item, list) and len(item) == 2 and isinstance(item[1], list):
                    ts = str(item[0])
                    turns = "\n".join(f"{m.get('role', 'user')}: {m.get('content', '')}" for m in item[1] if isinstance(m, dict))
                    chunks.append(f"[{ts}]\n{turns}")
                elif isinstance(item, dict):
                    chunks.append(f"{item.get('role', 'user')}: {item.get('content', '')}")
                else:
                    chunks.append(str(item))
        if chunks:
            return chunks
    return split_text_windows(context)


def run_public_track_b(
    *,
    public_dir: Path,
    embed_backend: str = "auto",
) -> dict[str, Any]:
    """Run Track B E11/E16 checks against locally cached public benchmarks (read-only telemetry)."""
    out: dict[str, Any] = {"available": False}
    lme_path = public_dir / "longmemeval_s_cleaned.json"
    mab_path = public_dir / "accurate.parquet"
    if not lme_path.exists() and not mab_path.exists():
        return out

    out["available"] = True
    emb = Embedder(backend=embed_backend)

    # 1. Schema-aware MAB accurate.parquet coverage + E11 latency / memory / HF-tokenizer telemetry
    if mab_path.exists():
        import pyarrow.parquet as pq
        df = pq.read_table(mab_path).to_pandas()
        chunk_validation: list[dict[str, Any]] = []
        for idx, row in df.iterrows():
            src = str((row["metadata"] or {}).get("source", f"row-{idx}"))
            ctx = str(row["context"])
            chunks = _chunk_accurate_row(src, ctx)
            total_q = len(row["questions"])
            index = {"row": int(idx), "source": src, "questions": total_q, "chunks": len(chunks)}
            if src.startswith("eventqa"):
                offset = 0
                index["source_spans"] = []
                for chunk in chunks:
                    index["source_spans"].append([offset, offset + len(chunk)])
                    offset += len(chunk)
            chunk_validation.append(index)

        # Evaluate every cached source row, preserving the historical row IDs.
        target_rows = list(range(len(df)))
        mab_eval_rows: list[dict[str, Any]] = []
        lat_default_ms: list[float] = []
        lat_fullhist_ms: list[float] = []
        regex_hf_ratios: list[float] = []
        question_trials: list[dict[str, Any]] = []

        tracemalloc.start()
        for ridx in target_rows:
            r = df.iloc[ridx]
            src = str(r["metadata"].get("source"))
            chunks = _chunk_accurate_row(src, str(r["context"]))
            gw = MemoryGateway(db_path=":memory:", embedder=emb)
            pid = f"mab-tb-{ridx}"
            with gw.store.transaction():
                for ci, ch in enumerate(chunks):
                    gw.observe(
                        agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
                        kind="observation", body=ch, slot=f"doc:{ci}",
                        valid_from=day_to_iso(1 + (ci // 50)), tx_from=day_to_iso(1 + (ci // 50)),
                    )
            qs = list(r["questions"])
            ans_list = list(r["answers"])
            hits_512 = 0
            hits_2048 = 0
            trunc_hits = 0
            full_hits = 0
            long_q_count = 0
            t0 = time.perf_counter()
            for qi, q_raw in enumerate(qs):
                q = str(q_raw)
                ans = ans_list[qi]
                if hasattr(ans, "tolist"):
                    ans = ans.tolist()
                cand_ans = [str(a).lower() for a in (ans if isinstance(ans, (list, tuple)) else [ans]) if str(a).strip()]
                qs_start = time.perf_counter()
                res512 = gw.assemble(
                    agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
                    query=q, t=day_to_iso(100), x=day_to_iso(100), budget=512, include_full_history=False,
                )
                latency_ms = (time.perf_counter() - qs_start) * 1000.0
                lat_default_ms.append(latency_ms)
                history_ms = None
                if qi < 5:
                    fh_start = time.perf_counter()
                    _ = gw.assemble(
                        agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
                        query=q, t=day_to_iso(100), x=day_to_iso(100), budget=512, include_full_history=True,
                    )
                    history_ms = (time.perf_counter() - fh_start) * 1000.0
                    lat_fullhist_ms.append(history_ms)
                res2048 = gw.assemble(
                    agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
                    query=q, t=day_to_iso(100), x=day_to_iso(100), budget=2048, include_full_history=False,
                )
                h_hf = _hf_token_count(res512.text, emb)
                if h_hf and res512.manifest.used_tokens > 0:
                    regex_hf_ratios.append(round(h_hf / count_tokens(res512.text), 4))
                ok512 = any(ca in res512.text.lower() for ca in cand_ans)
                ok2048 = any(ca in res2048.text.lower() for ca in cand_ans)
                hits_512 += int(ok512)
                hits_2048 += int(ok2048)
                question_trials.append({
                    "row": ridx, "question_index": qi, "source": src,
                    "answers": cand_ans, "hits_512": ok512, "hits_2048": ok2048,
                    "included_512": res512.manifest.included_ids,
                    "included_2048": res2048.manifest.included_ids,
                    "elisions_512": [e.reason for e in res512.manifest.elided],
                    "status_512": res512.manifest.status,
                    "regex_tokens_512": count_tokens(res512.text),
                    "hf_tokens_512": h_hf, "latency_512_ms": latency_ms,
                    "paired_history_512_ms": history_ms,
                })
                if len(q) > 200:
                    long_q_count += 1
                    full_hits += int(ok512)
                    res_t = gw.assemble(
                        agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
                        query=q[:200], t=day_to_iso(100), x=day_to_iso(100), budget=512, include_full_history=False,
                    )
                    trunc_hits += int(any(ca in res_t.text.lower() for ca in cand_ans))

            mab_eval_rows.append(
                {
                    "row": ridx,
                    "source": src,
                    "chunks": len(chunks),
                    "questions": len(qs),
                    "acc_512": round(hits_512 / max(1, len(qs)), 4),
                    "acc_2048": round(hits_2048 / max(1, len(qs)), 4),
                    "long_q_gt200": long_q_count,
                    "full_q_hits_512": full_hits,
                    "trunc200_hits_512": trunc_hits,
                    "elapsed_s": round(time.perf_counter() - t0, 2),
                }
            )
            gw.close()
            emb._cache.clear()
            print(f"Track B row {ridx}: {len(qs)} questions", flush=True)
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        out["mab_accurate_all22_schema_coverage"] = {
            "rows_covered": len(chunk_validation),
            "total_questions_represented": sum(c["questions"] for c in chunk_validation),
            "sample_eval_rows": mab_eval_rows,
            "chunk_index": chunk_validation,
        }
        out["eventqa_trials"] = question_trials
        out["e11_latency_and_tokenizer_telemetry"] = {
            "embed_backend": emb.active_backend,
            "default_no_full_history_ms": {"p50": _percentile(lat_default_ms, 50), "p95": _percentile(lat_default_ms, 95), "p99": _percentile(lat_default_ms, 99)},
            "with_full_history_ms": {"p50": _percentile(lat_fullhist_ms, 50), "p95": _percentile(lat_fullhist_ms, 95)},
            "token_ratio_samples": len(regex_hf_ratios),
            "hf_to_regex_token_ratio_mean": round(sum(regex_hf_ratios) / len(regex_hf_ratios), 4) if regex_hf_ratios else None,
            "peak_python_heap_mb": round(peak_bytes / (1024 * 1024), 2),
        }

    # 2. Untruncated LongMemEval-S question comparison (specifically entries > 200 chars, default budget=512)
    if lme_path.exists():
        data = json.loads(lme_path.read_text(encoding="utf-8"))
        long_qs = [ex for ex in data if len(str(ex.get("question", ""))) > 200]
        full_hits = 0
        trunc_hits = 0
        n01 = 0
        n10 = 0
        for idx, ex in enumerate(long_qs):
            gw = MemoryGateway(db_path=":memory:", embedder=emb)
            pid = f"lme-gt200-{idx}"
            for si, sess in enumerate(ex.get("haystack_sessions", [])):
                txt = "\n".join(f"{m.get('role', 'user')}: {m.get('content', '')}" for m in sess if isinstance(m, dict))
                if txt.strip():
                    gw.observe(
                        agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid,
                        kind="observation", body=txt, slot=f"sess:{si}",
                        valid_from=day_to_iso(1 + si), tx_from=day_to_iso(1 + si),
                    )
            q_full = str(ex.get("question", ""))
            ans = str(ex.get("answer", "")).strip().lower()
            r_full = gw.assemble(agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid, query=q_full, t=day_to_iso(200), x=day_to_iso(200), budget=512)
            r_trunc = gw.assemble(agent="clin-1", role_name="clinician", purpose="care_planning", patient_id=pid, query=q_full[:200], t=day_to_iso(200), x=day_to_iso(200), budget=512)
            ok_f = bool(ans) and ans in r_full.text.lower()
            ok_t = bool(ans) and ans in r_trunc.text.lower()
            full_hits += int(ok_f)
            trunc_hits += int(ok_t)
            if not ok_t and ok_f:
                n01 += 1
            elif ok_t and not ok_f:
                n10 += 1
        out["longmemeval_gt200_truncation_check"] = {
            "count": len(long_qs),
            "full_query_hits_512": full_hits,
            "trunc200_hits_512": trunc_hits,
            "mcnemar": {"n01_full_wins": n01, "n10_trunc_wins": n10, "p": _mcnemar_exact_p(n01, n10)},
        }

    return out


def run_track_b(
    *,
    output_dir: Path | str = "carememory/results/track_b_v2",
    native_seeds: list[int] | None = None,
    discourse_seeds: list[int] | None = None,
    embed_backend: str = "auto",
    skip_public: bool = False,
) -> dict[str, Any]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    n_seeds = list(native_seeds or [100, 101, 102, 103, 104])
    d_seeds = list(discourse_seeds or list(range(300, 320)))

    payload: dict[str, Any] = {
        "suite": "TRACK_B_ABLATION_AND_STRESS_V3",
        "embed_backend_requested": embed_backend,
        "section_1_native_and_extraction": run_native_and_extraction_comparison(
            seeds=n_seeds, noise_scale=10, budget=700, embed_backend=embed_backend,
        ),
        "section_2_discourse_and_stress": run_discourse_and_stress_suite(
            seeds=d_seeds, embed_backend=embed_backend,
        ),
    }
    if not skip_public:
        pub_dir = Path(".runtime/public-memory")
        payload["section_3_public_track_b"] = run_public_track_b(
            public_dir=pub_dir, embed_backend=embed_backend,
        )
    else:
        payload["section_3_public_track_b"] = {"skipped": True}

    (out / "track_b_summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Track B ablation, discourse stress, and E11/E16 telemetry.")
    parser.add_argument("--output-dir", default="carememory/results/track_b_v2")
    parser.add_argument("--native-seeds", nargs="+", type=int, default=[100, 101, 102, 103, 104])
    parser.add_argument("--discourse-seeds", nargs="+", type=int, default=list(range(300, 320)))
    parser.add_argument("--embed-backend", default="auto")
    parser.add_argument("--skip-public", action="store_true")
    args = parser.parse_args()

    res = run_track_b(
        output_dir=args.output_dir,
        native_seeds=args.native_seeds,
        discourse_seeds=args.discourse_seeds,
        embed_backend=args.embed_backend,
        skip_public=args.skip_public,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
