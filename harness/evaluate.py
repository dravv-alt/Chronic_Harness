"""Paired synthetic retrieval benchmark. All methods see identical visible evidence."""

import csv
import json
import platform
import random
import statistics
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from .db import database, meta, transaction
from .memory import assemble
from .scenario import load
from .types import Query


def score(ids, version, guard, other, forbidden, superseded=()):
    current_ids = set(ids).difference(superseded)
    detached = (version in current_ids or other in current_ids) and guard not in ids
    correct = (
        version in current_ids
        and guard in ids
        and other not in current_ids
        and not forbidden.intersection(ids)
    )
    return {
        "correct": int(correct),
        "detached": int(detached),
        "abstained": int(not ids),
        "obsolete": int(other in current_ids),
        "leaks": len(forbidden.intersection(ids)),
    }


def evaluate(destination, count=8, ranker=None, temporal_control=False):
    path = Path(destination)
    path.mkdir(parents=True, exist_ok=True)
    raw = []
    with TemporaryDirectory() as tmp:
        store = Path(tmp) / "benchmark.db"
        engine = database("sqlite:///" + store.as_posix())
        meta.create_all(engine)

        methods = ["history", "bm25", "ablation", "governed"]
        if ranker is not None:
            methods.append("vector")
        if temporal_control:
            methods.append("temporal_join")

        def measure(seed, template, noise, only=None, top_k=None):
            patient = f"s{seed}-{noise}"
            oracle = load(engine, patient, seed, template, noise)
            questions = [
                ("before", oracle["change"] - 1, 89, "initial"),
                ("late", oracle["change"], oracle["posted"] - 1, "initial"),
                ("corrected", oracle["change"], oracle["posted"], "amended"),
                ("current", 89, 89, "amended"),
            ]
            trials = []
            with transaction(engine, patient) as c:
                for label, effective, known, expected in questions:
                    for budget in (256, 512, 1024, 2048):
                        q = Query(
                            text=oracle["query"],
                            effective=effective,
                            known=known,
                            budget=budget,
                        )
                        for method in ([only] if only else methods):
                            started = perf_counter()
                            if method == "temporal_join":
                                from .temporal_reference import assemble_temporal

                                packet = assemble_temporal(
                                    c, patient, "coordination", q
                                )
                            else:
                                packet = assemble(
                                    c,
                                    patient,
                                    "coordination",
                                    q,
                                    method,
                                    (top_k or {}).get(method, 12),
                                    ranker=ranker,
                                )
                            ids = [r["id"].split("/")[-1] for r in packet["items"]]
                            metrics = score(
                                ids,
                                expected,
                                oracle["guard"],
                                "initial" if expected == "amended" else "amended",
                                set(oracle["forbidden"]),
                                [
                                    r["supersedes"].split("/")[-1]
                                    for r in packet["items"]
                                    if "supersedes" in r
                                ],
                            )
                            trials.append(
                                dict(
                                    seed=seed,
                                    template=template,
                                    noise=noise,
                                    question=label,
                                    budget=budget,
                                    method=method,
                                    tokens=packet["tokens"],
                                    ids=" ".join(ids),
                                    latency_ms=round(
                                        (perf_counter() - started) * 1000, 3
                                    ),
                                    **metrics,
                                )
                            )
            return trials

        tuning = {}
        best = {}
        for method in ("bm25", "vector") if ranker is not None else ("bm25",):
            tuning[method] = {
                k: statistics.mean(
                    x["correct"]
                    for x in measure(1, "check-in", 12, only=method, top_k={method: k})
                )
                for k in (3, 6, 12)
            }
            best[method] = max(tuning[method], key=tuning[method].get)
        for seed in range(100, 100 + count):
            for noise in (12, 48):
                raw.extend(
                    measure(
                        seed, ("transport", "handover")[seed % 2], noise, top_k=best
                    )
                )
        engine.dispose()
        db_bytes = store.stat().st_size
    grouped = defaultdict(list)
    for r in raw:
        grouped[(r["method"], r["budget"])].append(r)
    summary = []
    rng = random.Random(71)
    for (method, budget), group in grouped.items():
        by_patient = defaultdict(list)
        for r in group:
            by_patient[r["seed"]].append(r["correct"])
        means = [statistics.mean(g) for g in by_patient.values()]
        boots = sorted(
            statistics.mean(rng.choices(means, k=len(means))) for _ in range(1000)
        )
        summary.append(
            {
                "method": method,
                "budget": budget,
                "n": len(group),
                "patient_bootstrap_95": [boots[24], boots[974]],
                **{
                    k: round(statistics.mean(r[k] for r in group), 4)
                    for k in (
                        "correct",
                        "detached",
                        "abstained",
                        "obsolete",
                        "leaks",
                        "tokens",
                        "latency_ms",
                    )
                },
            }
        )
    with (path / "trials.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=raw[0])
        writer.writeheader()
        writer.writerows(raw)
    report = {
        "suite": "synthetic-v1",
        "hardware": platform.platform(),
        "processor": platform.processor(),
        "patient_seeds": count,
        "dev_top_k_scores": tuning["bm25"],
        "chosen_k": best["bm25"],
        "tokenizer": "Unicode words and individual punctuation in serialized evidence",
        "database_bytes_including_audit": db_bytes,
        "model_calls": 0,
        "results": summary,
    }
    if ranker is not None:
        report["generative_model_calls"] = 0
        report["model_calls"] = ranker.calls
        report["vector"] = ranker.metadata() | {
            "dev_top_k_scores": tuning["vector"],
            "chosen_k": best["vector"],
        }
    (path / "results.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return report
