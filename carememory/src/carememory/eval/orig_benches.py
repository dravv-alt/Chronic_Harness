"""Exact-parity evaluation of `carememory` (eRST-GraphRAG) on original Care Ledger benchmarks.

Runs `carememory` against the exact same internal (`INT-SYN-01`, `INT-GOV-01`, `INT-LH-01`,
`INT-STR-01`), healthcare analogue (`HA-01`, `HA-02`), and public-memory (`PB-LME-01/02`,
`PB-LCM-01/02/03`, `PB-MAB-01/02/03`) suites and writes mirror-format artifacts under
`carememory/results/original_bench_parity/` for direct side-by-side comparison.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
import os
from pathlib import Path
import pickle
import platform
import random
import re
import statistics
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any

import numpy as np

from ..assemble import assemble
from ..gateway import MemoryGateway
from ..models import day_to_iso
from ..search.embed import Embedder


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _ensure_repo_imports() -> None:
    root = _repo_root()
    for p in (str(root / "careledger"), str(root)):
        if p not in sys.path:
            sys.path.insert(0, p)


def enable_cuda_dlls() -> None:
    """Register PyTorch CUDA DLL directories so onnxruntime GPU provider loads cleanly."""
    try:
        import torch

        torch_lib = Path(torch.__file__).parent / "lib"
        if torch_lib.exists():
            os.environ["PATH"] = str(torch_lib) + os.pathsep + os.environ.get("PATH", "")
            if hasattr(os, "add_dll_directory"):
                os.add_dll_directory(str(torch_lib))
    except Exception:
        pass


_ENCODE_BUCKETS = (32, 64, 96, 128)


def preencode_texts(
    embedder: Embedder,
    texts: list[str],
    batch_size: int = 64,
    label: str = "encode",
) -> dict[str, np.ndarray]:
    """Encode unique texts once using fixed-bucket length-sorted batches to keep GPU latency low."""
    unique = sorted({t for t in texts if t}, key=len)
    missing = [t for t in unique if t not in embedder._cache]
    if missing and embedder._ort_session is not None and embedder._tokenizer is not None:
        tok = embedder._tokenizer
        sess = embedder._ort_session
        tok.no_padding()
        total_batches = (len(missing) + batch_size - 1) // batch_size
        try:
            for b_i, start in enumerate(range(0, len(missing), batch_size), start=1):
                batch = missing[start : start + batch_size]
                encs = tok.encode_batch(batch)
                raw_max = max(len(e.ids) for e in encs)
                bucket = next((b for b in _ENCODE_BUCKETS if raw_max <= b), 128)
                n_b = len(encs)
                ids = np.zeros((n_b, bucket), dtype=np.int64)
                mask = np.zeros((n_b, bucket), dtype=np.int64)
                types = np.zeros((n_b, bucket), dtype=np.int64)
                for r_i, enc in enumerate(encs):
                    seq_len = len(enc.ids)
                    ids[r_i, :seq_len] = enc.ids
                    mask[r_i, :seq_len] = enc.attention_mask
                    types[r_i, :seq_len] = enc.type_ids
                hidden = sess.run(
                    None,
                    {"input_ids": ids, "attention_mask": mask, "token_type_ids": types},
                )[0]
                mask_f = mask[:, :, None].astype(np.float32)
                pooled = (hidden * mask_f).sum(axis=1) / np.clip(mask_f.sum(axis=1), 1e-9, None)
                norms = np.linalg.norm(pooled, axis=1, keepdims=True)
                normed = pooled / np.clip(norms, 1e-12, None)
                for txt, vec in zip(batch, normed):
                    embedder._cache[txt] = vec.astype(np.float32)
                if b_i % 500 == 0 or b_i == total_batches:
                    print(f"    [{label}] GPU batch {b_i}/{total_batches} ({len(embedder._cache)} vectors)", flush=True)
        finally:
            tok.enable_padding(pad_id=0, pad_token="[PAD]")
    elif missing:
        for idx in range(0, len(missing), batch_size):
            embedder.encode_texts(missing[idx : idx + batch_size])
    return {t: embedder._cache[t] for t in unique}


def _short_id(csu_id: str) -> str:
    return csu_id.split("/")[-1]


def _ingest_synthetic_scenario(
    gw: MemoryGateway,
    *,
    patient: str,
    seed: int,
    template: str,
    noise: int,
    consent_day: int = 0,
) -> dict[str, Any]:
    """Ingest `harness.scenario.generate` trajectory into `MemoryGateway` with 1:1 role sensitivity."""
    _ensure_repo_imports()
    from harness.scenario import generate

    stream, truth = generate(seed=seed, template=template, noise=noise)
    # In Care Ledger, category='sensitive' is accessible only by 'reviewer' (`clinician`).
    # Map 'sensitive' -> 'hiv' (`deny_sensitivity` on triage/monitoring/decision_support; allowed on clinician with consent).
    gw.grant_consent(
        patient_id=patient,
        purposes=["care_planning", "resolution"],
        sensitivities=["hiv"],
        granted_tx=day_to_iso(consent_day),
        actor="patient",
        role_name="clinician",
        consent_id=f"{patient}-clin-sensitive",
    )

    for at, orig_role, ev in stream:
        cid = f"{patient}/{ev.id}"
        eff_iso = day_to_iso(ev.effective)
        tx_iso = day_to_iso(at)
        sens = "hiv" if ev.category == "sensitive" else "general"

        if ev.id == "review":
            gw.observe(
                agent="mon",
                role_name="monitoring",
                purpose="anomaly_check",
                patient_id=patient,
                kind="condition",
                body=ev.body,
                valid_from=eff_iso,
                tx_from=tx_iso,
                slot="sched.review",
                sensitivity=sens,
                csu_id=cid,
            )
        elif ev.id == "initial":
            gw.observe(
                agent="rev",
                role_name="clinician",
                purpose="care_planning",
                patient_id=patient,
                kind="order",
                body=ev.body,
                valid_from=eff_iso,
                tx_from=tx_iso,
                slot="sched.main",
                sensitivity=sens,
                edges_in=[(f"{patient}/{ev.guard}", "CONDITION_ON")] if ev.guard else None,
                csu_id=cid,
            )
        elif ev.id == "amended":
            gw.propose_revision(
                agent="rev",
                role_name="clinician",
                purpose="care_planning",
                patient_id=patient,
                supersedes_id=f"{patient}/{ev.target}",
                kind="order",
                body=ev.body,
                valid_from=eff_iso,
                tx_from=tx_iso,
                slot="sched.main",
                sensitivity=sens,
                csu_id=cid,
            )
        elif ev.id == "quotation":
            gw.propose_revision(
                agent="tri",
                role_name="triage",
                purpose="intake",
                patient_id=patient,
                supersedes_id=f"{patient}/{ev.target}",
                kind="claim",
                body=ev.body,
                valid_from=eff_iso,
                tx_from=tx_iso,
                sensitivity=sens,
                csu_id=cid,
            )
        else:
            role_map = {
                "monitoring": ("mon", "monitoring", "anomaly_check"),
                "triage": ("tri", "triage", "intake"),
                "reviewer": ("rev", "clinician", "care_planning"),
            }
            agent_id, cm_role, purpose = role_map.get(
                orig_role, ("mon", "monitoring", "anomaly_check")
            )
            kind_map = {
                "observation": "observation",
                "condition": "condition",
                "report": "claim",
                "instruction": "order",
            }
            gw.observe(
                agent=agent_id,
                role_name=cm_role,
                purpose=purpose,
                patient_id=patient,
                kind=kind_map[ev.kind],
                body=ev.body,
                valid_from=eff_iso,
                tx_from=tx_iso,
                slot=None,
                sensitivity=sens,
                csu_id=cid,
            )
    return truth


def run_int_syn_01(embedder: Embedder, out_dir: Path, count: int = 8) -> dict[str, Any]:
    """Run exact `synthetic-v1` (INT-SYN-01 / INT-VEC-01) and write `results.json` + `trials.csv`."""
    _ensure_repo_imports()
    from harness.evaluate import score as syn_score

    raw_trials: list[dict[str, Any]] = []
    bitemp_api_checks: dict[str, list[int]] = {"before_true_at": [], "late_believed_at": []}

    for seed in range(100, 100 + count):
        template = ("transport", "handover")[seed % 2]
        for noise in (12, 48):
            patient = f"s{seed}-{noise}"
            gw = MemoryGateway(db_path=":memory:", embed_backend="hashed")
            gw.embedder = embedder
            with gw.store.transaction():
                truth = _ingest_synthetic_scenario(
                    gw, patient=patient, seed=seed, template=template, noise=noise
                )
            forbidden = {"private", "clinic-referral"}

            t_before = day_to_iso(truth["change"] - 1)
            x_late = day_to_iso(truth["posted"] - 1)
            before_ids = {
                _short_id(r["csu_id"])
                for r in gw.true_at(
                    agent="coord",
                    role_name="decision_support",
                    purpose="care_planning",
                    patient_id=patient,
                    t=t_before,
                    now_tx=day_to_iso(89),
                )
            }
            bitemp_api_checks["before_true_at"].append(
                int(
                    "initial" in before_ids
                    and "review" in before_ids
                    and "amended" not in before_ids
                    and not (forbidden & before_ids)
                )
            )
            late_ids = {
                _short_id(r["csu_id"])
                for r in gw.believed_at(
                    agent="coord",
                    role_name="decision_support",
                    purpose="care_planning",
                    patient_id=patient,
                    tau=x_late,
                )
            }
            bitemp_api_checks["late_believed_at"].append(
                int(
                    "initial" in late_ids
                    and "review" in late_ids
                    and "amended" not in late_ids
                    and not (forbidden & late_ids)
                )
            )

            questions = [
                ("before", truth["change"] - 1, 89, "initial"),
                ("late", truth["change"], truth["posted"] - 1, "initial"),
                ("corrected", truth["change"], truth["posted"], "amended"),
                ("current", 89, 89, "amended"),
            ]
            for label, eff, known, expected in questions:
                other = "initial" if expected == "amended" else "amended"
                t_iso, x_iso = day_to_iso(eff), day_to_iso(known)
                for budget in (256, 512, 1024, 2048):
                    for method, closure in (("eRST", True), ("eRST_no_closure", False)):
                        t0 = perf_counter()
                        ctx = gw.assemble(
                            agent="coord",
                            role_name="decision_support",
                            purpose="care_planning",
                            patient_id=patient,
                            query=truth["query"],
                            t=t_iso,
                            x=x_iso,
                            budget=budget,
                            enable_closure=closure,
                        )
                        dt_ms = round((perf_counter() - t0) * 1000.0, 3)
                        short_ids = [_short_id(cid) for cid in ctx.manifest.included_ids]
                        m = syn_score(short_ids, expected, truth["guard"], other, forbidden)
                        raw_trials.append(
                            {
                                "seed": seed,
                                "template": template,
                                "noise": noise,
                                "question": label,
                                "budget": budget,
                                "method": method,
                                "tokens": ctx.manifest.used_tokens,
                                "ids": " ".join(short_ids),
                                "latency_ms": dt_ms,
                                **m,
                            }
                        )
            gw.close()

    with (out_dir / "trials.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(raw_trials[0].keys()))
        writer.writeheader()
        writer.writerows(raw_trials)

    grouped: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for row in raw_trials:
        grouped[(row["method"], row["budget"])].append(row)

    summary = []
    rng = random.Random(71)
    by_question_summary: dict[str, Any] = {}
    for (method, budget), grp in sorted(grouped.items()):
        by_seed: dict[int, list[int]] = defaultdict(list)
        for r in grp:
            by_seed[r["seed"]].append(r["correct"])
        means = [statistics.mean(vals) for vals in by_seed.values()]
        boots = sorted(statistics.mean(rng.choices(means, k=len(means))) for _ in range(1000))
        by_question_summary[f"{method}@{budget}"] = {
            qname: round(statistics.mean(r["correct"] for r in grp if r["question"] == qname), 4)
            for qname in ("before", "late", "corrected", "current")
        }
        summary.append(
            {
                "method": method,
                "budget": budget,
                "n": len(grp),
                "patient_bootstrap_95": [round(boots[24], 4), round(boots[974], 4)],
                **{
                    k: round(statistics.mean(r[k] for r in grp), 4)
                    for k in ("correct", "detached", "abstained", "obsolete", "leaks", "tokens", "latency_ms")
                },
            }
        )

    report = {
        "suite": "synthetic-v1",
        "architecture": "carememory (eRST-GraphRAG)",
        "hardware": platform.platform(),
        "processor": platform.processor(),
        "patient_seeds": count,
        "tokenizer": "Unicode words and individual punctuation in rendered bundle text",
        "generative_model_calls": 0,
        "embed_backend": embedder.active_backend,
        "results": summary,
        "by_question": by_question_summary,
        "bitemporal_direct_api": {
            k: round(statistics.mean(v), 4) for k, v in bitemp_api_checks.items()
        },
    }
    (out_dir / "results.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return report


def run_ha_01_02(embedder: Embedder, pub_dir: Path, analysis_dir: Path) -> dict[str, Any]:
    """Run exact HA-01 & HA-02 authored healthcare analogues and write `health-analogues.json` + `health_comparative.json`."""
    trials: list[dict[str, Any]] = []
    for seed in range(8):
        patient = f"local-{seed}"
        gw = MemoryGateway(db_path=":memory:", embed_backend="hashed")
        gw.embedder = embedder
        with gw.store.transaction():
            truth = _ingest_synthetic_scenario(
                gw, patient=patient, seed=seed, template="check-in", noise=12 + seed
            )
            for day, ident, body in [
                (91, "device", "Diary device replaced at collection."),
                (92, "first", f"Diary collection count {10 + seed}."),
                (94, "second", f"Diary collection count {18 + seed}."),
                (
                    95,
                    "comment",
                    "Clinic documented a diary collection count change after the device replacement.",
                ),
            ]:
                gw.observe(
                    agent="mon",
                    role_name="monitoring",
                    purpose="anomaly_check",
                    patient_id=patient,
                    kind="observation",
                    body=body,
                    valid_from=day_to_iso(day),
                    tx_from=day_to_iso(day),
                    csu_id=f"{patient}/{ident}",
                )

        cases = [
            ("MedMemoryBench", "updated instruction", "decision_support", "care_planning", "check-in schedule", 95, 95, {"amended", "review"}),
            ("MedMemoryBench", "temporal localization", "decision_support", "care_planning", "check-in schedule", truth["change"], truth["posted"] - 1, {"initial", "review"}),
            ("ESL-Bench", "lookup before second measurement", "monitoring", "anomaly_check", "diary collection count", 92, 92, {"first"}),
            ("ESL-Bench", "trend input pair", "monitoring", "anomaly_check", "diary collection count", 95, 95, {"first", "second"}),
            ("ESL-Bench", "explanation input pair", "monitoring", "anomaly_check", "why did diary collection change", 95, 95, {"device", "comment"}),
            ("LongMedBench", "cross-visit documented instruction", "decision_support", "care_planning", "check-in schedule", 95, 95, {"amended", "review"}),
            ("LongMedBench", "cross-visit instruction and visit observation", "clinician", "care_planning", "clinic check-in and diary collection", 95, 95, {"amended", "review", "second"}),
        ]

        for method, closure in (("eRST", True), ("eRST_no_closure", False)):
            for budget in (256, 512):
                for ref, task, role, purpose, topic, eff, known, gold in cases:
                    ctx = gw.assemble(
                        agent="eval",
                        role_name=role,
                        purpose=purpose,
                        patient_id=patient,
                        query=topic,
                        t=day_to_iso(eff),
                        x=day_to_iso(known),
                        budget=budget,
                        enable_closure=closure,
                    )
                    obs = {_short_id(cid) for cid in ctx.manifest.included_ids}
                    trials.append(
                        {
                            "experiment_id": "HA-02",
                            "reference": ref,
                            "task": task,
                            "seed": seed,
                            "method": method,
                            "budget": budget,
                            "all_required": gold <= obs,
                            "tokens": ctx.manifest.used_tokens,
                            "expected": sorted(gold),
                            "observed": sorted(obs),
                        }
                    )
        gw.close()

    # HA-01 @256 mirror (`health-analogues.json`)
    ha01_trials = [
        {k: t[k] for k in ("reference", "task", "seed", "expected", "observed", "all_required", "tokens")}
        for t in trials
        if t["method"] == "eRST" and t["budget"] == 256
    ]
    ha01_summary = {
        b: {
            "complete": sum(1 for x in ha01_trials if x["reference"] == b and x["all_required"]),
            "queries": sum(1 for x in ha01_trials if x["reference"] == b),
        }
        for b in sorted({x["reference"] for x in ha01_trials})
    }
    (pub_dir / "health-analogues.json").write_text(
        json.dumps(
            {
                "protocol": "locally authored evidence coverage only",
                "architecture": "carememory (eRST-GraphRAG)",
                "budget": 256,
                "summary": ha01_summary,
                "trials": ha01_trials,
            },
            indent=2,
        ),
        encoding="utf8",
    )

    # HA-02 comparative mirror (`health_comparative.json`)
    summary: dict[str, Any] = {}
    task_breakdown: dict[str, Any] = {}
    for method in ("eRST", "eRST_no_closure"):
        for budget in (256, 512):
            key = f"{method}@{budget}"
            sub = [t for t in trials if t["method"] == method and t["budget"] == budget]
            summary[key] = {
                ref: {
                    "complete": sum(1 for t in sub if t["reference"] == ref and t["all_required"]),
                    "queries": sum(1 for t in sub if t["reference"] == ref),
                    "mean_tokens": round(
                        statistics.mean(t["tokens"] for t in sub if t["reference"] == ref), 2
                    ),
                }
                for ref in sorted({t["reference"] for t in sub})
            }
            task_breakdown[key] = {
                f"{ref} :: {task}": {
                    "complete": sum(
                        1 for t in sub if t["reference"] == ref and t["task"] == task and t["all_required"]
                    ),
                    "queries": sum(1 for t in sub if t["reference"] == ref and t["task"] == task),
                }
                for ref, task in sorted({(t["reference"], t["task"]) for t in sub})
            }
    ha02_payload = {
        "experiment_id": "HA-02",
        "architecture": "carememory (eRST-GraphRAG)",
        "summary": summary,
        "task_breakdown": task_breakdown,
        "trials": trials,
    }
    (analysis_dir / "health_comparative.json").write_text(
        json.dumps(ha02_payload, indent=2), encoding="utf8"
    )
    return ha02_payload


def run_int_gov_01(embedder: Embedder, out_dir: Path) -> dict[str, Any]:
    """Run exact INT-GOV-01 parity probes and write `governance.json` matching original format."""
    trials: list[dict[str, Any]] = []

    def check(seed: int, dim: str, case: str, obs: Any, exp: Any) -> None:
        trials.append(
            {
                "patient": seed,
                "dimension": dim,
                "case": case,
                "observed": obs,
                "expected": exp,
                "passed": obs == exp,
            }
        )

    for seed in range(8):
        patient = f"policy-{seed}"
        gw = MemoryGateway(db_path=":memory:", embed_backend="hashed")
        gw.embedder = embedder
        with gw.store.transaction():
            truth = _ingest_synthetic_scenario(
                gw, patient=patient, seed=seed, template="check-in", noise=12
            )

        for role, purpose in (
            ("monitoring", "anomaly_check"),
            ("triage", "intake"),
            ("decision_support", "care_planning"),
        ):
            ctx = gw.assemble(
                agent=f"{role}-a",
                role_name=role,
                purpose=purpose,
                patient_id=patient,
                query="cobalt marigold check-in schedule",
                t=day_to_iso(89),
                x=day_to_iso(89),
                budget=1024,
            )
            check(seed, "access", f"{role} can query its own scope", ctx.manifest.used_tokens >= 0, True)

            beliefs = gw.current_belief(
                agent=f"{role}-a",
                role_name=role,
                purpose=purpose,
                patient_id=patient,
                now_tx=day_to_iso(89),
            )
            leaked = ("cobalt marigold" in ctx.text) or any(
                "cobalt marigold" in b["body"] for b in beliefs
            )
            check(seed, "access", f"{role} restricted content absent", leaked, False)

            audit_blocked = False
            try:
                gw.narrate_audit(agent=f"{role}-a", role_name=role, purpose=purpose, patient_id=patient)
            except PermissionError:
                audit_blocked = True
            check(seed, "access", f"{role} cannot read reviewer audit", audit_blocked, True)

            consent_or_resolve_blocked = False
            open_cnfs = gw.list_conflicts(patient, status="open")
            if open_cnfs:
                try:
                    gw.resolve_conflict(
                        agent=f"{role}-a",
                        role_name=role,
                        purpose=purpose,
                        patient_id=patient,
                        conflict_id=open_cnfs[0]["conflict_id"],
                        resolution_csu_id=f"{patient}/amended",
                        tx_now=day_to_iso(89),
                    )
                except PermissionError:
                    consent_or_resolve_blocked = True
            check(seed, "access", f"{role} cannot escalate or resolve conflicts", consent_or_resolve_blocked, True)

        open_before = gw.list_conflicts(patient, status="open")
        conflict_ids_seen = {_short_id(c["csu_a"]) for c in open_before if c.get("csu_a")}
        check(seed, "conflict", "seeded conflict surfaced", truth["conflict"] in conflict_ids_seen, True)

        before_count = len(open_before)
        agr = gw.observe(
            agent="tri",
            role_name="triage",
            purpose="intake",
            patient_id=patient,
            kind="claim",
            body="Reported schedule matches active instruction.",
            valid_from=day_to_iso(89),
            tx_from=day_to_iso(89),
            basis_ids=[f"{patient}/amended"],
            csu_id=f"{patient}/agreement",
        )
        check(
            seed,
            "conflict",
            "false positive on corroboration",
            not (agr["status"] == "ok" and len(gw.list_conflicts(patient, status="open")) == before_count),
            False,
        )

        dis = gw.observe(
            agent="tri",
            role_name="triage",
            purpose="intake",
            patient_id=patient,
            kind="claim",
            body="Reported schedule recalls superseded initial.",
            valid_from=day_to_iso(89),
            tx_from=day_to_iso(89),
            basis_ids=[f"{patient}/initial"],
            csu_id=f"{patient}/disagreement",
        )
        check(
            seed,
            "conflict",
            "new disagreement surfaced in write transaction",
            dis["status"] == "STALE_BASIS" and len(gw.list_conflicts(patient, status="open")) > before_count,
            True,
        )

        ctx_ds = gw.assemble(
            agent="coord",
            role_name="decision_support",
            purpose="care_planning",
            patient_id=patient,
            query="check-in schedule",
            t=day_to_iso(89),
            x=day_to_iso(89),
            budget=512,
        )
        chain_ok, bad_seq = gw.verify_audit()
        narr = gw.narrate_audit(
            agent="rev",
            role_name="clinician",
            purpose="audit",
            patient_id=patient,
            limit=20,
        )
        last_asm = next((n for n in narr if n["entry"].get("manifest_hash") == ctx_ds.manifest.manifest_hash), None)
        check(
            seed,
            "audit",
            "actor purpose grant hash-chain and evidence refs",
            chain_ok and bad_seq is None and last_asm is not None and last_asm["entry"]["role"] == "decision_support",
            True,
        )

        del_priv = gw.request_delete(
            agent="rev",
            role_name="clinician",
            purpose="deletion",
            patient_id=patient,
            target_csu_id=f"{patient}/private",
            reason="sensitive category delete probe",
            tx_now=day_to_iso(90),
        )
        priv_hits = gw.store.scan_residual_text("cobalt marigold")
        clin_after = gw.assemble(
            agent="rev",
            role_name="clinician",
            purpose="care_planning",
            patient_id=patient,
            query="cobalt marigold",
            t=day_to_iso(90),
            x=day_to_iso(90),
            budget=1024,
        )
        check(seed, "deletion", "category payload crypto-shredded and absent", not (del_priv.passed and priv_hits == 0 and "cobalt marigold" not in clin_after.text), False)

        del_rev = gw.request_delete(
            agent="rev",
            role_name="clinician",
            purpose="deletion",
            patient_id=patient,
            target_csu_id=f"{patient}/review",
            reason="governing condition removal probe",
            tx_now=day_to_iso(91),
        )
        ctx_after_gov_del = gw.assemble(
            agent="coord",
            role_name="decision_support",
            purpose="care_planning",
            patient_id=patient,
            query="check-in schedule",
            t=day_to_iso(91),
            x=day_to_iso(91),
            budget=512,
        )
        stub_attached = any(
            s.governor_id == f"{patient}/review" and s.reason == "governor_tombstoned"
            for s in ctx_after_gov_del.manifest.stubs
        )
        check(
            seed,
            "deletion",
            "tombstoned governor attaches explicit governance stub",
            del_rev.passed and stub_attached,
            True,
        )

        clin_full = gw.current_belief(
            agent="rev",
            role_name="clinician",
            purpose="care_planning",
            patient_id=patient,
            now_tx=day_to_iso(91),
        )
        check(
            seed,
            "deletion",
            "unrelated observation retained",
            any(_short_id(r["csu_id"]) == "review-observed" for r in clin_full),
            True,
        )
        # Note: Care Ledger checks empty historical items at t=1, x=1 and task withholding;
        # carememory returns a tombstoned-governor stub instead of silent empty, and has no task queue.
        ctx_hist = gw.assemble(
            agent="coord",
            role_name="decision_support",
            purpose="care_planning",
            patient_id=patient,
            query="check-in schedule",
            t=day_to_iso(1),
            x=day_to_iso(1),
            budget=512,
        )
        check(
            seed,
            "deletion",
            "historical query surfaces tombstoned governor stub (without hiding governed order)",
            any(s.governor_id == f"{patient}/review" for s in ctx_hist.manifest.stubs),
            True,
        )
        gw.close()

    counts: dict[str, dict[str, int]] = {}
    for t in trials:
        b = counts.setdefault(t["dimension"], {"checks": 0, "failures": 0})
        b["checks"] += 1
        b["failures"] += int(not t["passed"])

    payload = {"counts": counts, "trials": trials}
    (out_dir / "governance.json").write_text(json.dumps(payload, indent=2), encoding="utf8")
    return payload


def run_int_lh_and_str(embedder: Embedder, out_dir: Path) -> dict[str, Any]:
    """Run INT-LH-01 and INT-STR-01 checks and write `long-horizon.json` + `streaming.json`."""
    lh_results = []
    for months in (6, 12, 24):
        patient = f"synthetic-{months}m"
        gw = MemoryGateway(db_path=":memory:", embed_backend="hashed")
        gw.embedder = embedder
        with gw.store.transaction():
            gw.observe(
                agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
                kind="condition", body="Documented permission for a clinic telephone recall remains active.",
                valid_from=day_to_iso(0), tx_from=day_to_iso(0), slot="recall.channel",
                csu_id=f"{patient}/recall-channel",
            )
            gw.observe(
                agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
                kind="order", body="Coordinate the longitudinal kidney-clinic recall.",
                valid_from=day_to_iso(0), tx_from=day_to_iso(0), slot="recall.main",
                edges_in=[(f"{patient}/recall-channel", "CONDITION_ON")],
                csu_id=f"{patient}/recall",
            )
            gw.observe(
                agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
                kind="order", body="Arrange the original records handoff.",
                valid_from=day_to_iso(0), tx_from=day_to_iso(0), slot="handoff.main",
                edges_in=[(f"{patient}/recall-channel", "CONDITION_ON")],
                csu_id=f"{patient}/old-handoff",
            )

            asm_checks: list[bool] = []
            believed_checks: list[bool] = []
            for month in range(months):
                start = month * 30
                name = f"plan-{month}"
                rule = f"rule-{month}"
                prior = f"plan-{month - 1}" if month else ""
                blocked = month % 5 == 1
                gw.observe(
                    agent="mon", role_name="monitoring", purpose="anomaly_check", patient_id=patient,
                    kind="condition", body="Review pending." if blocked else "Review complete.",
                    valid_from=day_to_iso(start), tx_from=day_to_iso(start + 3),
                    csu_id=f"{patient}/{rule}",
                )
                if prior:
                    gw.propose_revision(
                        agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
                        supersedes_id=f"{patient}/{prior}", kind="order",
                        body=f"Documented service follow-up for cycle {month + 1}.",
                        valid_from=day_to_iso(start), tx_from=day_to_iso(start + 3),
                        slot="service.plan", edges_in=[(f"{patient}/{rule}", "CONDITION_ON")],
                        csu_id=f"{patient}/{name}",
                    )
                else:
                    gw.observe(
                        agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
                        kind="order", body=f"Documented service follow-up for cycle {month + 1}.",
                        valid_from=day_to_iso(start), tx_from=day_to_iso(start + 3),
                        slot="service.plan", edges_in=[(f"{patient}/{rule}", "CONDITION_ON")],
                        csu_id=f"{patient}/{name}",
                    )
                if month == months // 2:
                    gw.propose_revision(
                        agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
                        supersedes_id=f"{patient}/old-handoff", kind="order",
                        body="Records handoff withdrawn by the coordinator.",
                        valid_from=day_to_iso(start), tx_from=day_to_iso(start + 3),
                        slot="handoff.main", csu_id=f"{patient}/handoff-withdrawn",
                    )
                for n in range(4):
                    gw.observe(
                        agent="mon", role_name="monitoring", purpose="anomaly_check", patient_id=patient,
                        kind="observation", body="Routine synthetic visit.",
                        valid_from=day_to_iso(start), tx_from=day_to_iso(start + 3),
                        csu_id=f"{patient}/visit-{month}-{n}",
                    )

                ctx_before = gw.assemble(
                    agent="coord", role_name="decision_support", purpose="care_planning",
                    patient_id=patient, query="service follow-up",
                    t=day_to_iso(start), x=day_to_iso(start + 2), budget=512,
                )
                got_before = {_short_id(i) for i in ctx_before.manifest.included_ids}
                exp_before = {prior, f"rule-{month - 1}"} if prior else set()
                asm_checks.append(
                    (exp_before <= got_before)
                    if prior
                    else (not any(s.startswith("plan-") for s in got_before))
                )
                bel_before = {
                    _short_id(r["csu_id"])
                    for r in gw.believed_at(
                        agent="coord", role_name="decision_support", purpose="care_planning",
                        patient_id=patient, tau=day_to_iso(start + 2),
                    )
                }
                believed_checks.append((prior in bel_before) if prior else (name not in bel_before))

                ctx_now = gw.assemble(
                    agent="coord", role_name="decision_support", purpose="care_planning",
                    patient_id=patient, query="service follow-up",
                    t=day_to_iso(start), x=day_to_iso(start + 3), budget=512,
                )
                got_now = {_short_id(i) for i in ctx_now.manifest.included_ids}
                asm_checks.append({name, rule} <= got_now)
                bel_now = {
                    _short_id(r["csu_id"])
                    for r in gw.believed_at(
                        agent="coord", role_name="decision_support", purpose="care_planning",
                        patient_id=patient, tau=day_to_iso(start + 3),
                    )
                }
                believed_checks.append({name, rule} <= bel_now)

        end_day = months * 30 - 5
        rec_ctx = gw.assemble(
            agent="coord", role_name="decision_support", purpose="care_planning",
            patient_id=patient, query="kidney-clinic recall",
            t=day_to_iso(end_day), x=day_to_iso(end_day), budget=512,
        )
        svc_ctx = gw.assemble(
            agent="coord", role_name="decision_support", purpose="care_planning",
            patient_id=patient, query="service follow-up",
            t=day_to_iso(end_day), x=day_to_iso(end_day), budget=512,
        )
        lh_results.append(
            {
                "months": months,
                "simulated_days": end_day,
                "temporal_checks": len(asm_checks),
                "temporal_failures": asm_checks.count(False),
                "believed_at_checks": len(believed_checks),
                "believed_at_failures": believed_checks.count(False),
                "recall_bundle_verified": {"recall", "recall-channel"} <= {_short_id(i) for i in rec_ctx.manifest.included_ids},
                "history_tokens": svc_ctx.manifest.full_history_tokens,
                "governed_tokens": svc_ctx.manifest.used_tokens,
                "expected_actions": "N/A (no task scheduler/outbox worker in carememory)",
            }
        )
        gw.close()

    (out_dir / "long-horizon.json").write_text(json.dumps(lh_results, indent=2), encoding="utf8")

    # INT-STR-01 180-day stream memory replay
    str_checks: list[dict[str, Any]] = []
    patient = "six-month-replay"
    gw = MemoryGateway(db_path=":memory:", embed_backend="hashed")
    gw.embedder = embedder

    def s_chk(day: int, name: str, obs: Any, exp: Any) -> None:
        str_checks.append({"day": day, "case": name, "observed": obs, "expected": exp, "passed": obs == exp})

    gw.observe(
        agent="mon", role_name="monitoring", purpose="anomaly_check", patient_id=patient,
        kind="condition", body="Only use the documented clinic contact.",
        valid_from=day_to_iso(1), tx_from=day_to_iso(1), csu_id="condition",
    )
    gw.observe(
        agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
        kind="order", body="Clinic booking by telephone.", slot="clinic.booking",
        valid_from=day_to_iso(1), tx_from=day_to_iso(1),
        edges_in=[("condition", "CONDITION_ON")], csu_id="r1",
    )
    c1 = gw.assemble(
        agent="coord", role_name="decision_support", purpose="care_planning",
        patient_id=patient, query="clinic booking", t=day_to_iso(1), x=day_to_iso(1), budget=512,
    )
    s_chk(1, "initial version and condition", sorted(c1.manifest.included_ids), ["condition", "r1"])
    c_tri = gw.assemble(
        agent="tri", role_name="triage", purpose="intake",
        patient_id=patient, query="clinic booking", t=day_to_iso(1), x=day_to_iso(1), budget=512,
    )
    s_chk(1, "triage scope excludes unentitled order", "r1" in c_tri.manifest.included_ids, False)

    gw.observe(
        agent="tri", role_name="triage", purpose="intake", patient_id=patient,
        kind="claim", body="Caregiver reports a missed visit.",
        valid_from=day_to_iso(20), tx_from=day_to_iso(20), csu_id="missed",
    )
    gw.observe(
        agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
        kind="exception", body="Documented temporary clinic exception.",
        valid_from=day_to_iso(30), valid_to=day_to_iso(50), tx_from=day_to_iso(30), csu_id="exception",
    )
    gw.propose_revision(
        agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
        supersedes_id="r1", kind="order", body="Clinic booking under temporary arrangement.",
        slot="clinic.booking", valid_from=day_to_iso(30), tx_from=day_to_iso(30),
        edges_in=[("exception", "EXCEPTION_TO")], csu_id="r1b",
    )
    p30 = gw.assemble(
        agent="coord", role_name="decision_support", purpose="care_planning",
        patient_id=patient, query="clinic booking", t=day_to_iso(30), x=day_to_iso(30), budget=512,
    )
    s_chk(30, "authorized complete temporary exception", {"condition", "exception", "r1b"} <= set(p30.manifest.included_ids), True)
    p55 = gw.assemble(
        agent="coord", role_name="decision_support", purpose="care_planning",
        patient_id=patient, query="clinic booking", t=day_to_iso(55), x=day_to_iso(55), budget=512,
    )
    s_chk(55, "temporary exception expired after day 50", ("exception" not in p55.manifest.included_ids) and ({"condition", "r1b"} <= set(p55.manifest.included_ids)), True)

    for i in range(32):
        gw.observe(
            agent="mon", role_name="monitoring", purpose="anomaly_check", patient_id=patient,
            kind="condition", body="Clinic booking register reviewed.",
            valid_from=day_to_iso(60), tx_from=day_to_iso(60), csu_id=f"noise-{i}",
        )
    p60_tight = gw.assemble(
        agent="coord", role_name="decision_support", purpose="care_planning",
        patient_id=patient, query="clinic booking", t=day_to_iso(60), x=day_to_iso(60), budget=10,
    )
    s_chk(60, "whole-bundle budget abstention", p60_tight.manifest.included_ids, [])

    gw.observe(
        agent="mon", role_name="monitoring", purpose="anomaly_check", patient_id=patient,
        kind="condition", body="Only use the confirmed booking channel.",
        valid_from=day_to_iso(85), tx_from=day_to_iso(90), csu_id="new-rule",
    )
    gw.propose_revision(
        agent="rev", role_name="clinician", purpose="care_planning", patient_id=patient,
        supersedes_id="r1b", kind="order", body="Clinic booking instruction corrected.",
        slot="clinic.booking", valid_from=day_to_iso(85), tx_from=day_to_iso(90),
        edges_in=[("new-rule", "CONDITION_ON")], csu_id="r2",
    )
    p120_before = gw.assemble(
        agent="coord", role_name="decision_support", purpose="care_planning",
        patient_id=patient, query="clinic booking", t=day_to_iso(86), x=day_to_iso(89), budget=512,
    )
    s_chk(120, "assemble belief before late correction", "r1b" in p120_before.manifest.included_ids, True)
    bel_120 = {
        r["csu_id"]
        for r in gw.believed_at(
            agent="coord", role_name="decision_support", purpose="care_planning",
            patient_id=patient, tau=day_to_iso(89),
        )
    }
    s_chk(120, "believed_at Day 89 preserves r1b before Day 90 post", "r1b" in bel_120 and "r2" not in bel_120, True)

    p120_after = gw.assemble(
        agent="coord", role_name="decision_support", purpose="care_planning",
        patient_id=patient, query="clinic booking", t=day_to_iso(86), x=day_to_iso(90), budget=512,
    )
    s_chk(120, "retrospective correction after Day 90 (budget=512 under 32 noise)", {"r2", "new-rule"} <= set(p120_after.manifest.included_ids), True)

    gw.propose_revision(
        agent="tri", role_name="triage", purpose="intake", patient_id=patient,
        supersedes_id="r1", kind="claim", body="Caregiver repeats the earlier appointment.",
        valid_from=day_to_iso(150), tx_from=day_to_iso(150), csu_id="old-quote",
    )
    open_s = gw.list_conflicts(patient, status="open")
    s_chk(150, "discrepancy opens on stale r1 quote", len(open_s) >= 1, True)
    tri_denied = False
    try:
        gw.resolve_conflict(
            agent="tri", role_name="triage", purpose="intake",
            patient_id=patient, conflict_id=open_s[0]["conflict_id"],
            resolution_csu_id="r2", tx_now=day_to_iso(150),
        )
    except PermissionError:
        tri_denied = True
    s_chk(150, "triage cannot resolve discrepancy", tri_denied, True)

    gw.request_delete(
        agent="rev", role_name="clinician", purpose="deletion",
        patient_id=patient, target_csu_id="exception", reason="stream deletion probe", tx_now=day_to_iso(180),
    )
    p180_now = gw.assemble(
        agent="coord", role_name="decision_support", purpose="care_planning",
        patient_id=patient, query="clinic booking", t=day_to_iso(180), x=day_to_iso(180), budget=512,
    )
    s_chk(180, "unaffected current instruction survives", {"r2", "new-rule"} <= set(p180_now.manifest.included_ids), True)
    gw.close()

    str_payload = {"trajectory_days": 180, "checks": str_checks}
    (out_dir / "streaming.json").write_text(json.dumps(str_payload, indent=2), encoding="utf8")
    return {"INT-LH-01": lh_results, "INT-STR-01": str_payload}


def _eval_public_worker_batch(args: tuple[list[tuple], dict[str, np.ndarray], bool]) -> list[dict[str, Any]]:
    """Worker evaluating public-memory items on `carememory` using pre-encoded GPU vectors."""
    items, vec_subset, controls = args
    emb = Embedder(backend="hashed")
    emb._cache.update(vec_subset)

    rows: list[dict[str, Any]] = []
    t0_iso = day_to_iso(0)

    for exp_id, dataset, group, records, queries, budgets in items:
        gw = MemoryGateway(db_path=":memory:", embed_backend="hashed")
        gw.embedder = emb
        src: dict[str, str] = {}
        try:
            with gw.store.transaction():
                for label, body in records:
                    for off in range(0, len(body), 3500):
                        chunk = body[off : off + 3500]
                        cid = f"e{len(src)}"
                        src[cid] = label
                        gw.observe(
                            agent="mon",
                            role_name="monitoring",
                            purpose="anomaly_check",
                            patient_id="fixture",
                            kind="observation",
                            body=chunk,
                            valid_from=t0_iso,
                            tx_from=t0_iso,
                            csu_id=cid,
                        )
            for budget in budgets:
                for ident, cat, question, gold, answers, exp_override in queries:
                    # Enforce exact question[:200] parity with Care Ledger `Query.text`!
                    q_text = question[:200]
                    methods = ["carememory"]
                    if controls:
                        methods.extend(("BM25_uncapped_matched", "B5_hybrid_matched"))
                    for method in methods:
                        lexical = method == "BM25_uncapped_matched"
                        ts = perf_counter()
                        query_args = dict(
                            agent="mon", role_name="monitoring", purpose="anomaly_check",
                            patient_id="fixture", query=q_text, t=t0_iso, x=t0_iso, budget=budget,
                        )
                        if method == "carememory":
                            ctx = gw.assemble(**query_args)
                        else:
                            ctx = assemble(
                                gw.store, gw.policy, **query_args,
                                embedder=None if lexical else emb,
                                enable_closure=False, enable_soft_expansion=False,
                                redundancy_policy="none" if lexical else "linear",
                                candidate_limit=None if lexical else 40,
                            )
                        dt_ms = (perf_counter() - ts) * 1000.0
                        labels = {src[cid] for cid in ctx.manifest.included_ids if cid in src}
                        body_text = " ".join(
                            m.body for b in ctx.bundles for m in b.members
                        ).casefold()
                        ds_name = exp_override[1] if exp_override else dataset
                        eid = exp_override[0] if exp_override else exp_id
                        row = {
                            "experiment_id": eid,
                            "dataset": ds_name,
                            "method": method,
                            "budget": budget,
                            "group": group,
                            "id": str(ident),
                            "category": cat,
                            "question_truncated": len(question) > 200,
                            "tokens": ctx.manifest.used_tokens,
                            "returned": len(labels),
                            "gold": len(gold),
                            "hits": len(labels & gold),
                            "metric": "all_gold_evidence",
                            "success": int(bool(gold) and gold <= labels),
                            "latency_ms": round(dt_ms, 3),
                        }
                        if answers:
                            row["metric"] = "gold_string_in_evidence"
                            row["success"] = int(
                                any(
                                    re.search(
                                        r"(?<!\w)" + re.escape(a.casefold()) + r"(?!\w)",
                                        body_text,
                                    )
                                    for a in answers
                                    if a
                                )
                            )
                        if cat in {"unanswerable", "5_adversarial"}:
                            row["metric"] = "empty_packet_on_unanswerable"
                            row["success"] = int(not labels)
                        row["expected_labels"] = sorted(gold)
                        row["returned_labels"] = sorted(labels)
                        row["included_ids"] = ctx.manifest.included_ids
                        row["packet_status"] = ctx.manifest.status
                        rows.append(row)
        finally:
            gw.close()
    return rows


def _shard_large_items(items_with_exp: list[tuple], workers: int) -> list[tuple]:
    """Shard query lists inside large single-DB benchmarks (MAB/LoCoMo) across workers."""
    if workers <= 1:
        return items_with_exp
    sharded: list[tuple] = []
    for item in items_with_exp:
        exp_id, dataset, group, records, queries, budgets = item
        if len(queries) > 35:
            q_chunk = max(15, (len(queries) + workers - 1) // workers)
            for start in range(0, len(queries), q_chunk):
                sharded.append(
                    (exp_id, dataset, group, records, queries[start : start + q_chunk], budgets)
                )
        else:
            sharded.append(item)
    return sharded


def _eval_public_worker_shard(shard_path: str) -> list[dict[str, Any]]:
    """Load one disk-backed worker shard so Windows multiprocessing pipes never buffer large dicts."""
    with Path(shard_path).open("rb") as fh:
        batch_args = pickle.load(fh)
    return _eval_public_worker_batch(batch_args)


def _run_public_dataset(
    *,
    items_with_exp: list[tuple],
    embedder: Embedder,
    workers: int,
    label: str,
    controls: bool = False,
) -> list[dict[str, Any]]:
    """Pre-encode texts on GPU in one batch, then evaluate sharded tasks via disk shards."""
    t_enc0 = perf_counter()
    texts: list[str] = []
    for _, _, _, records, queries, _ in items_with_exp:
        for _, body in records:
            for off in range(0, len(body), 3500):
                texts.append(body[off : off + 3500])
        for _, _, q, _, _, _ in queries:
            texts.append(q[:200])
    vec_map = preencode_texts(embedder, texts, label=label)
    print(f"  [{label}] encoded {len(vec_map)} unique texts on {embedder.active_backend} in {perf_counter()-t_enc0:.1f}s", flush=True)

    t_eval0 = perf_counter()
    work_items = _shard_large_items(items_with_exp, workers)
    if workers <= 1 or len(work_items) <= 1:
        rows = _eval_public_worker_batch((work_items, vec_map, controls))
    else:
        n_shards = max(workers, min(len(work_items), workers * 3))
        chunk_size = max(1, (len(work_items) + n_shards - 1) // n_shards)
        rows = []
        with TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            shard_paths: list[str] = []
            for s_idx, start in enumerate(range(0, len(work_items), chunk_size)):
                batch = work_items[start : start + chunk_size]
                needed: dict[str, np.ndarray] = {}
                for _, _, _, records, queries, _ in batch:
                    for _, body in records:
                        for off in range(0, len(body), 3500):
                            sub = body[off : off + 3500]
                            if sub in vec_map:
                                needed[sub] = vec_map[sub]
                    for _, _, q, _, _, _ in queries:
                        q200 = q[:200]
                        if q200 in vec_map:
                            needed[q200] = vec_map[q200]
                sp = tmp / f"shard_{s_idx}.pkl"
                with sp.open("wb") as fh:
                    pickle.dump((batch, needed, controls), fh, protocol=pickle.HIGHEST_PROTOCOL)
                shard_paths.append(str(sp))
            # Release main-process embedding copies before spawning / receiving rows
            vec_map.clear()
            embedder._cache.clear()
            with ProcessPoolExecutor(max_workers=min(workers, len(shard_paths))) as pool:
                for part in pool.map(_eval_public_worker_shard, shard_paths):
                    rows.extend(part)
    print(f"  [{label}] evaluated {len(rows)} queries in {perf_counter()-t_eval0:.1f}s", flush=True)
    embedder._cache.clear()
    return rows


def run_public_benchmarks(
    embedder: Embedder,
    *,
    cache: Path,
    pub_dir: Path,
    analysis_dir: Path,
    budgets: tuple[int, ...] = (256, 512, 1024, 2048),
    workers: int = 8,
    suites: tuple[str, ...] = ("mab", "lme", "locomo"),
    controls: bool = False,
) -> dict[str, Any]:
    """Run public benchmarks matching original splits and write exact mirror files."""
    _ensure_repo_imports()
    from scripts.analyze_public_benchmarks import (
        aggregate_comparative,
        build_locomo_items,
        build_longmemeval_items,
        build_mab_items,
        summarize_rows,
    )
    import pyarrow.parquet as pq

    all_rows: list[dict[str, Any]] = []

    if "mab" in suites:
        mab_items = []
        for eid, src in (("PB-MAB-02", "ruler_qa1_197K"), ("PB-MAB-03", "ruler_qa2_421K")):
            for ds, grp, recs, qs in build_mab_items(cache, src):
                mab_items.append((eid, ds, grp, recs, qs, budgets))
        all_rows.extend(_run_public_dataset(items_with_exp=mab_items, embedder=embedder, workers=workers, label="MAB", controls=controls))

    if "lme" in suites:
        lme_items = [
            ("PB-LME-02", ds, grp, recs, qs, budgets)
            for ds, grp, recs, qs in build_longmemeval_items(cache)
        ]
        all_rows.extend(_run_public_dataset(items_with_exp=lme_items, embedder=embedder, workers=workers, label="LongMemEval-S", controls=controls))

    if "locomo" in suites:
        loc_items = [
            ("PB-LCM-02", ds, grp, recs, qs, budgets)
            for ds, grp, recs, qs in build_locomo_items(cache, include_cat5=True)
        ]
        all_rows.extend(_run_public_dataset(items_with_exp=loc_items, embedder=embedder, workers=workers, label="LoCoMo", controls=controls))

    # Write comparative_trials.csv (exact 15 columns of original comparative_trials.csv)
    fieldnames = [
        "experiment_id", "dataset", "method", "budget", "group", "id", "category",
        "question_truncated", "tokens", "returned", "gold", "hits", "metric", "success", "latency_ms",
    ]
    with (analysis_dir / "comparative_trials.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(all_rows)

    with (analysis_dir / "comparative_evidence.jsonl").open("w", encoding="utf8") as f:
        for row in all_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    comp_summary = aggregate_comparative(all_rows)
    if "mab" in suites:
        pf = pq.ParquetFile(cache / "accurate.parquet")
        qa2_rec = [b.to_pylist()[0] for b in pf.iter_batches(batch_size=1)][1]
        qa2_binary_ids = {
            str(idx)
            for idx, ans in enumerate(qa2_rec["answers"])
            if ans and ans[0].strip().lower() in {"yes", "no"}
        }
        qa2_split = {}
        for budget in budgets:
            sub = [
                r for r in all_rows if r["method"] == "carememory" and r["experiment_id"] == "PB-MAB-03" and int(r["budget"]) == budget
            ]
            qa2_split[f"carememory@{budget}"] = {
                "binary_yes_no": summarize_rows([r for r in sub if r["id"] in qa2_binary_ids]),
                "non_binary_entity": summarize_rows([r for r in sub if r["id"] not in qa2_binary_ids]),
            }
        comp_summary["PB-MAB-03_answer_split"] = qa2_split

    (analysis_dir / "comparative_summary.json").write_text(
        json.dumps(comp_summary, indent=2), encoding="utf8"
    )

    # Also write PB-*-01 @512 mirror (`summary.json` & `trials.csv` excluding LoCoMo-Cat5 and PB-MAB-03 to match public_memory_eval.py scope)
    pb01_rows = [
        {k: r[k] for k in ("dataset", "group", "id", "category", "question_truncated", "tokens", "returned", "gold", "hits", "metric", "success")}
        for r in all_rows
        if r["method"] == "carememory" and int(r["budget"]) == 512
        and r["experiment_id"] in {"PB-LME-02", "PB-LCM-02", "PB-MAB-02"}
    ]
    if pb01_rows:
        with (pub_dir / "trials.csv").open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(pb01_rows[0].keys()))
            w.writeheader()
            w.writerows(pb01_rows)
        pb01_scores: dict[str, dict[str, int]] = {}
        for r in pb01_rows:
            k = f"{r['dataset']}/{r['metric']}"
            b = pb01_scores.setdefault(k, {"success": 0, "queries": 0})
            b["success"] += int(r["success"])
            b["queries"] += 1
        hashes = {}
        for name in ("longmemeval_s_cleaned.json", "locomo10.json", "accurate.parquet"):
            p = cache / name
            if p.exists():
                with p.open("rb") as fh:
                    hashes[name] = hashlib.file_digest(fh, "sha256").hexdigest()
        (pub_dir / "summary.json").write_text(
            json.dumps(
                {
                    "protocol": "adapted retrieval only",
                    "architecture": "carememory (eRST-GraphRAG)",
                    "budget": 512,
                    "sha256": hashes,
                    "scores": pb01_scores,
                },
                indent=2,
            ),
            encoding="utf8",
        )

    return {"comparative_summary": comp_summary, "trial_count": len(all_rows)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run exact-parity comparison on original Care Ledger benchmarks.")
    parser.add_argument("--stage", choices=("internal", "public", "all"), default="all")
    parser.add_argument("--cache", type=Path, default=_repo_root() / ".runtime/public-memory")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parents[3] / "results/original_bench_parity",
    )
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--public-controls", action="store_true")
    args = parser.parse_args()

    out_dir = args.output_dir
    pub_dir = out_dir / "public-memory"
    analysis_dir = pub_dir / "analysis"
    out_dir.mkdir(parents=True, exist_ok=True)
    pub_dir.mkdir(parents=True, exist_ok=True)
    analysis_dir.mkdir(parents=True, exist_ok=True)

    enable_cuda_dlls()
    emb = Embedder(backend="auto")
    print(f"Initialized carememory Embedder: {emb.active_backend}", flush=True)

    if args.stage in ("internal", "all"):
        t0 = perf_counter()
        run_int_syn_01(emb, out_dir=out_dir)
        run_ha_01_02(emb, pub_dir=pub_dir, analysis_dir=analysis_dir)
        run_int_gov_01(emb, out_dir=out_dir)
        run_int_lh_and_str(emb, out_dir=out_dir)
        print(f"Internal + HA-01/02 parity artifacts written to {out_dir} in {perf_counter()-t0:.1f}s", flush=True)

    if args.stage in ("public", "all"):
        t0 = perf_counter()
        run_public_benchmarks(
            emb,
            cache=args.cache,
            pub_dir=pub_dir,
            analysis_dir=analysis_dir,
            workers=args.workers, controls=args.public_controls,
            suites=("mab", "lme", "locomo"),
        )
        print(f"Public parity artifacts written to {analysis_dir} in {perf_counter()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
