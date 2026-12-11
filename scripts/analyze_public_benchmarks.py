"""Comprehensive analysis and comparative evaluation on public benchmarks.

Analyzes existing public-memory baseline outputs, classifies root-cause failure
modes against the raw pinned datasets, and runs controlled method x budget
comparisons (governed, bm25, all-MiniLM-L6-v2 vector) across LongMemEval-S,
LoCoMo, MemoryAgentBench, and locally authored healthcare benchmark analogues.
"""

import argparse
import collections
import csv
import hashlib
import json
import math
import os
import random
import re
import statistics
import sys
import tarfile
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

_REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_REPO_ROOT / "careledger"), str(_REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np
import onnxruntime as ort
import pyarrow.parquet as pq
from tokenizers import Tokenizer

from harness import memory as m
from harness.db import database, meta, transaction
from harness.scenario import load as load_scenario
from harness.types import Event, Query
from harness.vector import ARCHIVE_SHA256, DEFAULT_ARCHIVE
from scripts.public_memory_eval import inputs, load_snapshot


STOPWORDS = {
    "a",
    "an",
    "the",
    "to",
    "for",
    "is",
    "in",
    "of",
    "what",
    "was",
    "when",
    "my",
    "and",
    "how",
}

DEFAULT_BUDGETS = (256, 512, 1024, 2048)
DEFAULT_METHODS = ("governed", "bm25", "vector")


class GpuVectorRanker:
    """Checksum-verified MiniLM ONNX ranker using CUDA GPU with bucketed padding."""

    BUCKETS = (32, 64, 128, 192, 256)

    def __init__(self, archive: Path | None = None, batch_size: int = 64):
        self.batch_size = batch_size
        self.provider = "CPUExecutionProvider"
        providers: list = ["CPUExecutionProvider"]
        try:
            import torch

            torch_lib = Path(torch.__file__).parent / "lib"
            if torch_lib.exists():
                os.environ["PATH"] = (
                    str(torch_lib) + os.pathsep + os.environ.get("PATH", "")
                )
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(str(torch_lib))
            if "CUDAExecutionProvider" in ort.get_available_providers():
                providers = [
                    (
                        "CUDAExecutionProvider",
                        {"gpu_mem_limit": str(int(4.5 * 1024**3))},
                    ),
                    "CPUExecutionProvider",
                ]
        except Exception:
            providers = ["CPUExecutionProvider"]

        path = Path(archive or DEFAULT_ARCHIVE)
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != ARCHIVE_SHA256:
                raise ValueError("Unexpected MiniLM archive checksum")
            source.seek(0)
            with tarfile.open(fileobj=source, mode="r:gz") as bundle:
                self.tokenizer = Tokenizer.from_str(
                    bundle.extractfile("onnx/tokenizer.json").read().decode()
                )
                model = bundle.extractfile("onnx/model.onnx").read()
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.no_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            model, sess_options=options, providers=providers
        )
        active = self.session.get_providers()
        self.provider = active[0] if active else "CPUExecutionProvider"
        self.vectors: dict[str, np.ndarray] = {}
        self.calls = 0

    def encode(self, texts: list[str]) -> None:
        """Encode unseen strings sorted by length and padded to 5 fixed buckets."""
        missing = sorted(
            {t for t in texts if t not in self.vectors},
            key=len,
        )
        for start in range(0, len(missing), self.batch_size):
            batch = missing[start : start + self.batch_size]
            encoded = self.tokenizer.encode_batch(batch)
            raw_max = max(len(e.ids) for e in encoded)
            bucket = next(b for b in self.BUCKETS if raw_max <= b)
            n_b = len(encoded)
            ids = np.zeros((n_b, bucket), dtype=np.int64)
            mask = np.zeros((n_b, bucket), dtype=np.int64)
            types = np.zeros((n_b, bucket), dtype=np.int64)
            for row_i, enc in enumerate(encoded):
                seq_len = len(enc.ids)
                ids[row_i, :seq_len] = enc.ids
                mask[row_i, :seq_len] = enc.attention_mask
                types[row_i, :seq_len] = enc.type_ids
            hidden = self.session.run(
                None,
                {"input_ids": ids, "attention_mask": mask, "token_type_ids": types},
            )[0]
            mask_f = mask[:, :, None]
            pooled = (hidden * mask_f).sum(axis=1) / mask_f.sum(axis=1).clip(min=1)
            normalized = pooled / np.linalg.norm(pooled, axis=1, keepdims=True).clip(
                min=1e-12
            )
            self.vectors.update(zip(batch, normalized))
            self.calls += 1
            if self.calls % 500 == 0:
                print(
                    f"  [GPU encode] {self.calls} batches ({len(self.vectors)} cached vectors)",
                    flush=True,
                )

    def rank(self, records: list[dict], query: str) -> list[dict]:
        """Rank visible records by exact cosine similarity, then recorded day and ID."""
        if not records:
            return []
        self.encode([query, *[r["body"] for r in records]])
        qvec = self.vectors[query]
        mat = np.stack([self.vectors[r["body"]] for r in records])
        scores = mat @ qvec
        return [
            records[i]
            for i in sorted(
                range(len(records)),
                key=lambda i: (float(scores[i]), records[i]["recorded"], records[i]["id"]),
                reverse=True,
            )
        ]

    def metadata(self) -> dict:
        return {
            "model": "all-MiniLM-L6-v2",
            "archive_sha256": ARCHIVE_SHA256,
            "provider": self.provider,
            "batch_size": self.batch_size,
            "unique_texts_encoded": len(self.vectors),
            "embedding_batches": self.calls,
            "versions": {p: version(p) for p in ["onnxruntime", "numpy", "tokenizers"]},
        }


def wilson_ci(successes: int, total: int, z: float = 1.959963984540054) -> list[float]:
    """Compute a 95% Wilson score interval for a binomial proportion."""
    if total <= 0:
        return [0.0, 0.0]
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total) / denom
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def cluster_bootstrap_ci(
    rows: list[dict], group_key: str, value_key: str = "success", seed: int = 71
) -> list[float]:
    """Resample cluster groups (e.g., conversations) with replacement for 95% CI."""
    by_cluster = collections.defaultdict(list)
    for row in rows:
        by_cluster[row[group_key]].append(float(row[value_key]))
    if len(by_cluster) < 2:
        return [0.0, 0.0]
    clusters = list(by_cluster.values())
    rng = random.Random(seed)
    samples = []
    for _ in range(1000):
        picked = rng.choices(clusters, k=len(clusters))
        flat = [v for grp in picked for v in grp]
        samples.append(sum(flat) / len(flat))
    samples.sort()
    return [round(samples[24], 4), round(samples[974], 4)]


def summarize_rows(rows: list[dict], cluster_key: str | None = None) -> dict:
    """Compute standardized retrieval, token, and latency metrics over trial rows."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    succ = sum(int(r["success"]) for r in rows)
    tokens_list = sorted(int(r["tokens"]) for r in rows)
    returned_list = [int(r["returned"]) for r in rows]
    gold_list = [int(r["gold"]) for r in rows]
    hits_list = [int(r["hits"]) for r in rows]
    total_gold = sum(gold_list)
    total_hits = sum(hits_list)
    total_ret = sum(returned_list)
    any_hit_rows = [r for r in rows if int(r["gold"]) > 0]
    latencies = sorted(float(r["latency_ms"]) for r in rows if "latency_ms" in r)

    out = {
        "n": n,
        "success": succ,
        "rate": round(succ / n, 4),
        "wilson_95": wilson_ci(succ, n),
        "mean_tokens": round(sum(tokens_list) / n, 2),
        "median_tokens": tokens_list[n // 2],
        "p95_tokens": tokens_list[min(n - 1, int(0.95 * (n - 1)))],
        "mean_returned": round(sum(returned_list) / n, 3),
        "empty_packets": sum(1 for r in rows if int(r["returned"]) == 0),
        "truncated_queries": sum(
            1
            for r in rows
            if str(r.get("question_truncated", "")).lower() == "true"
            or r.get("question_truncated") is True
        ),
    }
    if any_hit_rows:
        out["any_hit_count"] = sum(1 for r in any_hit_rows if int(r["hits"]) > 0)
        out["any_hit_rate"] = round(out["any_hit_count"] / len(any_hit_rows), 4)
        out["total_gold"] = total_gold
        out["total_hits"] = total_hits
        out["micro_recall"] = round(total_hits / total_gold, 4) if total_gold else 0.0
        out["macro_recall"] = round(
            sum(int(r["hits"]) / int(r["gold"]) for r in any_hit_rows)
            / len(any_hit_rows),
            4,
        )
    if total_ret:
        out["micro_precision"] = round(total_hits / total_ret, 4)
    if cluster_key:
        out["cluster_bootstrap_95"] = cluster_bootstrap_ci(rows, cluster_key)
    if latencies:
        out["mean_latency_ms"] = round(sum(latencies) / len(latencies), 3)
        out["p95_latency_ms"] = round(
            latencies[min(len(latencies) - 1, int(0.95 * (len(latencies) - 1)))], 3
        )
    return out


def verify_and_analyze_baseline(
    trials_path: Path, summary_path: Path, health_path: Path
) -> dict:
    """Audit existing public-memory baseline outputs and compute granular breakdowns."""
    with trials_path.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    summary_ref = json.loads(summary_path.read_text(encoding="utf8"))
    health_ref = json.loads(health_path.read_text(encoding="utf8"))

    recomputed = {}
    for r in rows:
        k = f"{r['dataset']}/{r['metric']}"
        entry = recomputed.setdefault(k, {"success": 0, "queries": 0})
        entry["success"] += int(r["success"])
        entry["queries"] += 1
    assert recomputed == summary_ref["scores"], (
        f"Mismatch between trials.csv and summary.json: {recomputed} vs {summary_ref['scores']}"
    )

    by_benchmark_metric = {}
    for k in sorted(recomputed):
        ds, metric = k.split("/", 1)
        sub = [r for r in rows if r["dataset"] == ds and r["metric"] == metric]
        by_benchmark_metric[k] = summarize_rows(
            sub, cluster_key="group" if ds == "LoCoMo" else None
        )

    lme_by_cat = {
        cat: summarize_rows(
            [r for r in rows if r["dataset"] == "LongMemEval-S" and r["category"] == cat]
        )
        for cat in sorted({r["category"] for r in rows if r["dataset"] == "LongMemEval-S"})
    }
    lme_ans = [
        r
        for r in rows
        if r["dataset"] == "LongMemEval-S" and r["metric"] == "all_gold_evidence"
    ]
    lme_by_gold_card = {
        label: summarize_rows([r for r in lme_ans if pred(int(r["gold"]))])
        for label, pred in [("gold_eq_1", lambda g: g == 1), ("gold_ge_2", lambda g: g >= 2)]
    }
    lme_by_trunc = {
        f"truncated_{flag.lower()}": summarize_rows(
            [r for r in lme_ans if r["question_truncated"] == flag]
        )
        for flag in ("False", "True")
    }

    locomo_rows = [r for r in rows if r["dataset"] == "LoCoMo"]
    locomo_by_cat = {
        cat: summarize_rows(
            [r for r in locomo_rows if r["category"] == cat], cluster_key="group"
        )
        for cat in sorted({r["category"] for r in locomo_rows})
    }
    locomo_by_group = {
        grp: summarize_rows([r for r in locomo_rows if r["group"] == grp])
        for grp in sorted({r["group"] for r in locomo_rows})
    }
    locomo_by_gold_card = {
        label: summarize_rows(
            [r for r in locomo_rows if pred(int(r["gold"]))], cluster_key="group"
        )
        for label, pred in [("gold_eq_1", lambda g: g == 1), ("gold_ge_2", lambda g: g >= 2)]
    }

    health_by_ref = {}
    for ref in sorted({t["reference"] for t in health_ref["trials"]}):
        sub = [t for t in health_ref["trials"] if t["reference"] == ref]
        by_task = {}
        for task in sorted({t["task"] for t in sub}):
            tsub = [t for t in sub if t["task"] == task]
            by_task[task] = {
                "complete": sum(1 for x in tsub if x["all_required"]),
                "queries": len(tsub),
                "mean_tokens": round(sum(x["tokens"] for x in tsub) / len(tsub), 2),
            }
        health_by_ref[ref] = {
            "complete": sum(1 for x in sub if x["all_required"]),
            "queries": len(sub),
            "tasks": by_task,
        }

    return {
        "verified_sha256": summary_ref["sha256"],
        "total_public_trials": len(rows),
        "by_benchmark_metric": by_benchmark_metric,
        "longmemeval_s": {
            "by_category": lme_by_cat,
            "answerable_by_gold_cardinality": lme_by_gold_card,
            "answerable_by_truncation": lme_by_trunc,
        },
        "locomo": {
            "by_category": locomo_by_cat,
            "by_conversation": locomo_by_group,
            "by_gold_cardinality": locomo_by_gold_card,
        },
        "health_analogues": health_by_ref,
    }


def _query_terms_set(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower())) - STOPWORDS


def _chunk_records(records: list[tuple[str, str]]) -> list[tuple[str, str, str]]:
    chunks = []
    for label, body in records:
        for off in range(0, len(body), 3500):
            chunks.append((f"fixture/e{len(chunks)}", label, body[off : off + 3500]))
    return chunks


def _serialized_chunk_tokens(ident: str, body: str) -> int:
    item = {
        "id": ident,
        "kind": "observation",
        "body": body,
        "effective": 0,
        "recorded": 0,
        "actor": "monitoring",
    }
    return m.tokens([item])


def _precompute_corpus(chunks: list[tuple[str, str, str]]) -> dict:
    """Pre-tokenize chunk bodies once so diagnostics reuse term counts across queries."""
    doc_counts = [collections.Counter(m.terms(b)) for _, _, b in chunks]
    doc_lengths = [sum(d.values()) for d in doc_counts]
    mean_dl = sum(doc_lengths) / max(len(doc_counts), 1) or 1.0
    df = collections.Counter()
    for d in doc_counts:
        for w in d:
            df[w] += 1
    return {
        "chunks": chunks,
        "doc_counts": doc_counts,
        "doc_lengths": doc_lengths,
        "mean_dl": mean_dl,
        "df": df,
        "n_docs": len(doc_counts),
        "scales": [1.2 * (0.25 + 0.75 * dl / mean_dl) for dl in doc_lengths],
    }


def _rank_precomputed(corpus: dict, query_text: str) -> tuple[list[int], float]:
    """Compute exact Okapi BM25 ranking order and top score using cached term counts."""
    n_docs = corpus["n_docs"]
    if n_docs == 0:
        return [], 0.0
    q_terms = set(m.terms(query_text))
    df = corpus["df"]
    idf = {
        w: math.log(1.0 + (n_docs - df[w] + 0.5) / (df[w] + 0.5))
        for w in q_terms
    }
    doc_counts = corpus["doc_counts"]
    scales = corpus["scales"]
    chunks = corpus["chunks"]
    scores = [
        sum(idf[w] * doc_counts[i][w] * 2.2 / (doc_counts[i][w] + scales[i]) for w in q_terms)
        for i in range(n_docs)
    ]
    order = sorted(
        range(n_docs),
        key=lambda i: (scores[i], 0, chunks[i][0]),
        reverse=True,
    )
    return order, scores[order[0]]


def _simulate_governed_packet(
    corpus: dict, question: str, budget: int
) -> tuple[set[str], set[str], list[int]]:
    """Simulate governed retrieval on precomputed corpus to extract got labels & missed causes."""
    q_200 = question[:200]
    q_words = _query_terms_set(q_200)
    order, _ = _rank_precomputed(corpus, q_200)
    doc_counts = corpus["doc_counts"]
    chunks = corpus["chunks"]
    matched_idx = {
        i for i in range(corpus["n_docs"]) if any(w in doc_counts[i] for w in q_words)
    }
    items = []
    got_labels = set()
    for idx in order:
        if idx not in matched_idx:
            continue
        cid, lbl, body = chunks[idx]
        entry = {
            "id": cid,
            "kind": "observation",
            "body": body,
            "effective": 0,
            "recorded": 0,
            "actor": "monitoring",
        }
        if m.tokens(items + [entry]) > budget:
            continue
        items.append(entry)
        got_labels.add(lbl)
    return got_labels, q_words, order


def _classify_missed_gold(
    chunks: list[tuple[str, str, str]],
    question: str,
    missed_gold_labels: set[str],
    budget: int,
    corpus: dict | None = None,
) -> tuple[str, dict]:
    """Classify why a missed gold label failed under governed @ budget."""
    c = corpus or _precompute_corpus(chunks)
    q_words = _query_terms_set(question[:200])
    order, _ = _rank_precomputed(c, question[:200])
    rank_pos = {idx: pos for pos, idx in enumerate(order)}
    doc_counts = c["doc_counts"]

    has_matched = False
    has_fitting = False
    only_oversized = True
    best_rank = None

    for i, (cid, lbl, body) in enumerate(c["chunks"]):
        if lbl not in missed_gold_labels:
            continue
        if any(w in doc_counts[i] for w in q_words):
            has_matched = True
            if _serialized_chunk_tokens(cid, body) <= budget:
                has_fitting = True
                only_oversized = False
            pos = rank_pos[i]
            best_rank = pos if best_rank is None else min(best_rank, pos)

    if not has_matched:
        return "topic_filter_dropped", {"best_rank": None}
    if not has_fitting and only_oversized:
        return "oversized_gold_chunk_gt_budget", {"best_rank": best_rank}
    return "ranked_below_budget_cutoff", {"best_rank": best_rank}


def diagnose_raw_datasets(cache: Path, trials_path: Path) -> dict:
    """Compute exact root-cause failure diagnostics against the pinned datasets."""
    with trials_path.open(encoding="utf8") as f:
        trial_map = {
            (r["dataset"], r["group"], r["id"]): r for r in csv.DictReader(f)
        }

    # 1. LongMemEval-S diagnostics
    lme = json.loads((cache / "longmemeval_s_cleaned.json").read_text(encoding="utf8"))
    lme_failures = collections.Counter()
    lme_hit_split = collections.Counter()
    lme_trunc_lost_terms = 0
    lme_abs_diagnostics = []
    lme_ans_top_scores = []

    for rec in lme:
        qid = rec["question_id"]
        is_abs = qid.endswith("_abs")
        row = trial_map[("LongMemEval-S", qid, qid)]
        q_full = rec["question"]
        q_200 = q_full[:200]
        if len(q_full) > 200 and (_query_terms_set(q_full) - _query_terms_set(q_200)):
            lme_trunc_lost_terms += 1

        records = [
            (sid, turn["role"] + " " + turn["content"])
            for sid, sess in zip(rec["haystack_session_ids"], rec["haystack_sessions"])
            for turn in sess
        ]
        chunks = _chunk_records(records)
        corpus = _precompute_corpus(chunks)
        _, top_score = _rank_precomputed(corpus, q_200)
        q_words = _query_terms_set(q_200)

        if is_abs:
            matching_chunks = sum(
                1 for d in corpus["doc_counts"] if any(w in d for w in q_words)
            )
            lme_abs_diagnostics.append(
                {
                    "id": qid,
                    "question_type": rec["question_type"],
                    "query_nonstop_terms": len(q_words),
                    "matching_chunks_in_corpus": matching_chunks,
                    "returned_sessions": int(row["returned"]),
                    "tokens": int(row["tokens"]),
                    "accidental_gold_session_hits": int(row["hits"]),
                    "top_bm25_score": round(top_score, 3),
                }
            )
            continue

        lme_ans_top_scores.append(top_score)
        if int(row["success"]) == 1:
            continue
        lme_hit_split["partial_hit" if int(row["hits"]) > 0 else "zero_hit"] += 1
        got, _, _ = _simulate_governed_packet(corpus, q_full, 512)
        missed = set(rec["answer_session_ids"]) - got
        cause, _ = _classify_missed_gold(chunks, q_full, missed, 512, corpus=corpus)
        lme_failures[cause] += 1

    # 2. LoCoMo diagnostics
    locomo = json.loads((cache / "locomo10.json").read_text(encoding="utf8"))
    loc_skipped = collections.Counter()
    loc_failures = collections.Counter()
    loc_hit_split = collections.Counter()
    for convo in locomo:
        sid = convo["sample_id"]
        hist = convo["conversation"]
        records = [
            (t["dia_id"], t["speaker"] + " " + t["text"])
            for k, s in hist.items()
            if re.fullmatch(r"session_\d+", k)
            for t in s
        ]
        ids = {i for i, _ in records}
        chunks = _chunk_records(records)
        corpus = _precompute_corpus(chunks)
        for idx, q in enumerate(convo["qa"]):
            cat = q["category"]
            if cat == 5:
                loc_skipped["category_5_adversarial"] += 1
                continue
            gold = set(re.findall(r"D\d+:\d+", " ".join(q.get("evidence", []))))
            if not gold:
                loc_skipped[f"category_{cat}_empty_gold"] += 1
                continue
            if not gold <= ids:
                loc_skipped[f"category_{cat}_unresolvable_dia_id"] += 1
                continue
            row = trial_map[("LoCoMo", sid, str(idx))]
            if int(row["success"]) == 0:
                loc_hit_split["partial_hit" if int(row["hits"]) > 0 else "zero_hit"] += 1
                got, _, _ = _simulate_governed_packet(corpus, q["question"], 512)
                missed = gold - got
                cause, _ = _classify_missed_gold(
                    chunks, q["question"], missed, 512, corpus=corpus
                )
                loc_failures[f"cat{cat}:{cause}"] += 1
                loc_failures[f"all:{cause}"] += 1

    # 3. MemoryAgentBench accurate.parquet audit (all 22 rows)
    pf = pq.ParquetFile(cache / "accurate.parquet")
    mab_rows_audit = []
    for idx, batch in enumerate(pf.iter_batches(batch_size=1)):
        rec = batch.to_pylist()[0]
        src = rec["metadata"].get("source", "unknown")
        doc_splits = [d for d in re.split(r"(?m)^Document \d+:\s*", rec["context"]) if d]
        answers = rec["answers"]
        yes_no = sum(
            1 for ans in answers if ans and ans[0].strip().lower() in {"yes", "no"}
        )
        truncated_qs = sum(1 for q in rec["questions"] if len(q) > 200)
        mab_rows_audit.append(
            {
                "row_index": idx,
                "source": src,
                "num_questions": len(rec["questions"]),
                "context_chars": len(rec["context"]),
                "document_chunks": len(doc_splits),
                "yes_no_questions": yes_no,
                "questions_gt_200_chars": truncated_qs,
                "compatible_with_doc_adapter": len(doc_splits) > 1 and truncated_qs == 0,
            }
        )

    abs_scores = sorted(x["top_bm25_score"] for x in lme_abs_diagnostics)
    ans_scores = sorted(lme_ans_top_scores)
    return {
        "longmemeval_s": {
            "total_records": len(lme),
            "answerable_failures_total": sum(lme_failures.values()),
            "answerable_failure_hit_split": dict(lme_hit_split),
            "answerable_failure_causes": dict(lme_failures),
            "truncated_queries_losing_nonstop_terms": lme_trunc_lost_terms,
            "unanswerable_abs_count": len(lme_abs_diagnostics),
            "unanswerable_abs_with_accidental_gold_session_hit": sum(
                1 for x in lme_abs_diagnostics if x["accidental_gold_session_hits"] > 0
            ),
            "unanswerable_abs_mean_matching_chunks": round(
                statistics.mean(x["matching_chunks_in_corpus"] for x in lme_abs_diagnostics),
                2,
            ),
            "unanswerable_top_bm25_summary": {
                "min": round(abs_scores[0], 3),
                "median": round(abs_scores[len(abs_scores) // 2], 3),
                "max": round(abs_scores[-1], 3),
            },
            "answerable_top_bm25_summary": {
                "min": round(ans_scores[0], 3),
                "median": round(ans_scores[len(ans_scores) // 2], 3),
                "max": round(ans_scores[-1], 3),
            },
        },
        "locomo": {
            "total_qa_items": sum(loc_skipped.values()) + 1533,
            "evaluated_qa_items": 1533,
            "skipped_breakdown": dict(loc_skipped),
            "failure_hit_split": dict(loc_hit_split),
            "failure_causes": dict(loc_failures),
        },
        "memory_agent_bench_accurate_parquet": {
            "total_rows": len(mab_rows_audit),
            "total_questions": sum(x["num_questions"] for x in mab_rows_audit),
            "rows": mab_rows_audit,
        },
    }


def _score_packet(
    dataset: str,
    group: str,
    ident: str | int,
    category: str,
    question: str,
    gold: set[str],
    answers: list[str],
    packet: dict,
    source: dict[str, str],
    latency_ms: float,
    experiment_id: str,
    method: str,
    budget: int,
) -> dict:
    labels = {source[r["id"]] for r in packet["items"]}
    text = " ".join(r["body"] for r in packet["items"]).casefold()
    row = {
        "experiment_id": experiment_id,
        "dataset": dataset,
        "method": method,
        "budget": budget,
        "group": group,
        "id": str(ident),
        "category": category,
        "question_truncated": len(question) > 200,
        "tokens": packet["tokens"],
        "returned": len(labels),
        "gold": len(gold),
        "hits": len(labels & gold),
        "metric": "all_gold_evidence",
        "success": int(bool(gold) and gold <= labels),
        "latency_ms": round(latency_ms, 3),
    }
    if answers:
        row.update(
            metric="gold_string_in_evidence",
            success=int(
                any(
                    re.search(
                        r"(?<!\w)" + re.escape(a.casefold()) + r"(?!\w)", text
                    )
                    for a in answers
                    if a
                )
            ),
        )
    if category in {"unanswerable", "5_adversarial"}:
        row.update(metric="empty_packet_on_unanswerable", success=int(not labels))
    return row


def _eval_records_task(args: tuple) -> list[dict]:
    """Evaluate a batch of items cleanly (CPU worker-safe for bm25/governed)."""
    items, ranker = args
    out = []
    for experiment_id, dataset, group, records, queries, methods, budgets in items:
        engine, source = load_snapshot(records)
        try:
            with transaction(engine, "fixture") as c:
                for method in methods:
                    for budget in budgets:
                        for ident, cat, question, gold, answers, exp_override in queries:
                            t0 = perf_counter()
                            pkt = m.assemble(
                                c,
                                "fixture",
                                "monitoring",
                                Query(text=question[:200], budget=budget),
                                method=method,
                                ranker=ranker if method == "vector" else None,
                            )
                            dt_ms = (perf_counter() - t0) * 1000.0
                            out.append(
                                _score_packet(
                                    dataset if not exp_override else exp_override[1],
                                    group,
                                    ident,
                                    cat,
                                    question,
                                    gold,
                                    answers,
                                    pkt,
                                    source,
                                    dt_ms,
                                    experiment_id if not exp_override else exp_override[0],
                                    method,
                                    budget,
                                )
                            )
        finally:
            engine.dispose()
    return out


def _run_cpu_parallel(items: list[tuple], workers: int) -> list[dict]:
    if workers <= 1 or len(items) <= 1:
        return _eval_records_task((items, None))
    chunk_size = max(1, (len(items) + workers - 1) // workers)
    batches = [
        (items[i : i + chunk_size], None)
        for i in range(0, len(items), chunk_size)
    ]
    rows = []
    with ProcessPoolExecutor(max_workers=min(workers, len(batches))) as pool:
        for part in pool.map(_eval_records_task, batches):
            rows.extend(part)
    return rows


def _run_gpu_vector(items: list[tuple], ranker: GpuVectorRanker) -> list[dict]:
    """Pre-encode all unique texts for the item batch on GPU, then score all budgets."""
    unique_texts = []
    for _, _, _, records, queries, _, _ in items:
        for _, body in records:
            for off in range(0, len(body), 3500):
                unique_texts.append(body[off : off + 3500])
        for _, _, question, _, _, _ in queries:
            unique_texts.append(question[:200])
    ranker.encode(unique_texts)
    return _eval_records_task((items, ranker))


def build_longmemeval_items(cache: Path) -> list[tuple]:
    lme = json.loads((cache / "longmemeval_s_cleaned.json").read_text(encoding="utf8"))
    items = []
    for rec in lme:
        cat = "unanswerable" if rec["question_id"].endswith("_abs") else rec["question_type"]
        records = [
            (sid, turn["role"] + " " + turn["content"])
            for sid, sess in zip(rec["haystack_session_ids"], rec["haystack_sessions"])
            for turn in sess
        ]
        queries = [
            (rec["question_id"], cat, rec["question"], set(rec["answer_session_ids"]), [], None)
        ]
        items.append(("LongMemEval-S", rec["question_id"], records, queries))
    return items


def build_locomo_items(cache: Path, include_cat5: bool = True) -> list[tuple]:
    locomo = json.loads((cache / "locomo10.json").read_text(encoding="utf8"))
    items = []
    for convo in locomo:
        hist = convo["conversation"]
        records = [
            (t["dia_id"], t["speaker"] + " " + t["text"])
            for k, s in hist.items()
            if re.fullmatch(r"session_\d+", k)
            for t in s
        ]
        ids = {i for i, _ in records}
        qs = []
        for idx, q in enumerate(convo["qa"]):
            cat = q["category"]
            if cat == 5:
                if include_cat5:
                    qs.append(
                        (idx, "5_adversarial", q["question"], set(), [], ("PB-LCM-03", "LoCoMo-Cat5"))
                    )
                continue
            gold = set(re.findall(r"D\d+:\d+", " ".join(q.get("evidence", []))))
            if not gold or not gold <= ids:
                continue
            qs.append((idx, str(cat), q["question"], gold, [], None))
        items.append(("LoCoMo", convo["sample_id"], records, qs))
    return items


def build_mab_items(cache: Path, source_name: str) -> list[tuple]:
    pf = pq.ParquetFile(cache / "accurate.parquet")
    for batch in pf.iter_batches(batch_size=1):
        rec = batch.to_pylist()[0]
        if rec["metadata"]["source"] != source_name:
            continue
        docs = re.split(r"(?m)^Document \d+:\s*", rec["context"])
        qs = [
            (idx, source_name, question, set(), rec["answers"][idx], None)
            for idx, question in enumerate(rec["questions"])
        ]
        return [
            (
                "MemoryAgentBench",
                source_name,
                [(str(i), d) for i, d in enumerate(docs) if d],
                qs,
            )
        ]
    raise ValueError(f"Source not found in accurate.parquet: {source_name}")


def run_health_comparative(ranker: GpuVectorRanker) -> dict:
    """Compare governed, bm25, ablation, and vector across the 8 health-protocol seeds."""
    trials = []
    with TemporaryDirectory() as tmp:
        engine = database("sqlite:///" + (Path(tmp) / "health_cmp.db").as_posix())
        try:
            meta.create_all(engine)
            for seed in range(8):
                patient = f"local-{seed}"
                truth = load_scenario(engine, patient, seed, noise=12 + seed)
                with transaction(engine, patient) as c:
                    for day, identifier, body in [
                        (91, "device", "Diary device replaced at collection."),
                        (92, "first", f"Diary collection count {10+seed}."),
                        (94, "second", f"Diary collection count {18+seed}."),
                        (
                            95,
                            "comment",
                            "Clinic documented a diary collection count change after the device replacement.",
                        ),
                    ]:
                        m.advance(c, patient, day)
                        m.ingest(
                            c,
                            patient,
                            "monitoring",
                            Event(
                                id=identifier,
                                kind="observation",
                                category="observation",
                                body=body,
                                effective=day,
                            ),
                        )
                    cases = [
                        ("MedMemoryBench", "updated instruction", "coordination", "check-in schedule", 95, 95, {"amended", "review"}),
                        ("MedMemoryBench", "temporal localization", "coordination", "check-in schedule", truth["change"], truth["posted"] - 1, {"initial", "review"}),
                        ("ESL-Bench", "lookup before second measurement", "monitoring", "diary collection count", 92, 92, {"first"}),
                        ("ESL-Bench", "trend input pair", "monitoring", "diary collection count", 95, 95, {"first", "second"}),
                        ("ESL-Bench", "explanation input pair", "monitoring", "why did diary collection change", 95, 95, {"device", "comment"}),
                        ("LongMedBench", "cross-visit documented instruction", "coordination", "check-in schedule", 95, 95, {"amended", "review"}),
                        ("LongMedBench", "cross-visit instruction and visit observation", "reviewer", "clinic check-in and diary collection", 95, 95, {"amended", "review", "second"}),
                    ]
                    for method in ("governed", "bm25", "ablation", "vector"):
                        for budget in (256, 512):
                            for ref, task, role, topic, eff, known, gold in cases:
                                pkt = m.assemble(
                                    c,
                                    patient,
                                    role,
                                    Query(text=topic, effective=eff, known=known, budget=budget),
                                    method=method,
                                    ranker=ranker if method == "vector" else None,
                                )
                                ids = {r["id"].split("/")[-1] for r in pkt["items"]}
                                trials.append(
                                    {
                                        "experiment_id": "HA-02",
                                        "reference": ref,
                                        "task": task,
                                        "seed": seed,
                                        "method": method,
                                        "budget": budget,
                                        "all_required": gold <= ids,
                                        "tokens": pkt["tokens"],
                                        "expected": sorted(gold),
                                        "observed": sorted(ids),
                                    }
                                )
        finally:
            engine.dispose()

    summary = {}
    for method in ("governed", "bm25", "ablation", "vector"):
        for budget in (256, 512):
            key = f"{method}@{budget}"
            sub = [t for t in trials if t["method"] == method and t["budget"] == budget]
            summary[key] = {
                ref: {
                    "complete": sum(1 for t in sub if t["reference"] == ref and t["all_required"]),
                    "queries": sum(1 for t in sub if t["reference"] == ref),
                    "mean_tokens": round(
                        sum(t["tokens"] for t in sub if t["reference"] == ref)
                        / sum(1 for t in sub if t["reference"] == ref),
                        2,
                    ),
                }
                for ref in sorted({t["reference"] for t in sub})
            }
    return {"experiment_id": "HA-02", "summary": summary, "trials": trials}


def aggregate_comparative(rows: list[dict]) -> dict:
    """Aggregate comparative experiment rows indexed by experiment_id -> method@budget."""
    grouped = collections.defaultdict(list)
    for r in rows:
        grouped[(r["experiment_id"], r["dataset"], r["method"], int(r["budget"]))].append(r)
    out = {}
    for (exp_id, ds, method, budget), sub in sorted(grouped.items()):
        exp_bucket = out.setdefault(exp_id, {})
        key = f"{method}@{budget}"
        cluster = "group" if ds in {"LoCoMo", "LoCoMo-Cat5"} else None
        if ds == "LongMemEval-S":
            ans = [r for r in sub if r["metric"] == "all_gold_evidence"]
            unans = [r for r in sub if r["metric"] == "empty_packet_on_unanswerable"]
            by_cat = {
                cat: summarize_rows([r for r in sub if r["category"] == cat])
                for cat in sorted({r["category"] for r in sub})
            }
            exp_bucket[key] = {
                "answerable": summarize_rows(ans),
                "unanswerable": summarize_rows(unans),
                "by_category": by_cat,
            }
        elif ds == "LoCoMo":
            by_cat = {
                cat: summarize_rows(
                    [r for r in sub if r["category"] == cat], cluster_key="group"
                )
                for cat in sorted({r["category"] for r in sub})
            }
            exp_bucket[key] = {
                "overall": summarize_rows(sub, cluster_key="group"),
                "by_category": by_cat,
            }
        else:
            exp_bucket[key] = {"overall": summarize_rows(sub, cluster_key=cluster)}
    return out


def build_experiment_index(
    baseline: dict,
    comp_summary: dict,
    health_cmp: dict,
    ranker_meta: dict,
) -> dict:
    """Create a machine-readable master registry indexing every public/analogue experiment."""
    hashes = baseline["verified_sha256"]
    return {
        "vector_backend": ranker_meta,
        "PB-LME-01": {
            "benchmark": "LongMemEval-S (cleaned)",
            "source_file": "longmemeval_s_cleaned.json",
            "sha256": hashes["longmemeval_s_cleaned.json"],
            "protocol": "adapted retrieval only (observation-flattened, effective=0, recorded=0, role=monitoring)",
            "methods": ["governed"],
            "budgets": [512],
            "queries": {"answerable": 470, "unanswerable": 30, "total": 500},
            "artifact": "careledger/evidence/public-memory/summary.json",
        },
        "PB-LME-02": {
            "benchmark": "LongMemEval-S (cleaned)",
            "source_file": "longmemeval_s_cleaned.json",
            "sha256": hashes["longmemeval_s_cleaned.json"],
            "protocol": "full 3-method x 4-budget retrieval sweep across all 500 queries",
            "methods": list(DEFAULT_METHODS),
            "budgets": list(DEFAULT_BUDGETS),
            "queries": {"answerable": 470, "unanswerable": 30, "total": 500},
            "artifact": "careledger/evidence/public-memory/analysis/comparative_summary.json",
        },
        "PB-LCM-01": {
            "benchmark": "LoCoMo (Cat 1-4)",
            "source_file": "locomo10.json",
            "sha256": hashes["locomo10.json"],
            "protocol": "adapted retrieval only (turn-level all_gold_evidence, Cat 5 & unresolvable skipped)",
            "methods": ["governed"],
            "budgets": [512],
            "queries": {"evaluated": 1533, "skipped": 453, "total_raw": 1986},
            "artifact": "careledger/evidence/public-memory/summary.json",
        },
        "PB-LCM-02": {
            "benchmark": "LoCoMo (Cat 1-4)",
            "source_file": "locomo10.json",
            "sha256": hashes["locomo10.json"],
            "protocol": "full 3-method x 4-budget comparative sweep across all 10 conversations",
            "methods": list(DEFAULT_METHODS),
            "budgets": list(DEFAULT_BUDGETS),
            "queries": {"evaluated": 1533, "conversations": 10},
            "artifact": "careledger/evidence/public-memory/analysis/comparative_summary.json",
        },
        "PB-LCM-03": {
            "benchmark": "LoCoMo (Cat 5 Adversarial)",
            "source_file": "locomo10.json",
            "sha256": hashes["locomo10.json"],
            "protocol": "empty_packet_on_unanswerable abstention diagnostic on Cat 5 adversarial queries",
            "methods": list(DEFAULT_METHODS),
            "budgets": list(DEFAULT_BUDGETS),
            "queries": {"evaluated": 446, "conversations": 10},
            "artifact": "careledger/evidence/public-memory/analysis/comparative_summary.json",
        },
        "PB-MAB-01": {
            "benchmark": "MemoryAgentBench (Accurate Retrieval: ruler_qa1_197K)",
            "source_file": "accurate.parquet",
            "sha256": hashes["accurate.parquet"],
            "protocol": "adapted retrieval only (gold_string_in_evidence, word-boundary match)",
            "methods": ["governed"],
            "budgets": [512],
            "queries": {"evaluated": 100},
            "artifact": "careledger/evidence/public-memory/summary.json",
        },
        "PB-MAB-02": {
            "benchmark": "MemoryAgentBench (Accurate Retrieval: ruler_qa1_197K)",
            "source_file": "accurate.parquet",
            "sha256": hashes["accurate.parquet"],
            "protocol": "full 3-method x 4-budget comparative sweep on single-hop QA (1,204 docs)",
            "methods": list(DEFAULT_METHODS),
            "budgets": list(DEFAULT_BUDGETS),
            "queries": {"evaluated": 100},
            "artifact": "careledger/evidence/public-memory/analysis/comparative_summary.json",
        },
        "PB-MAB-03": {
            "benchmark": "MemoryAgentBench (Accurate Retrieval: ruler_qa2_421K)",
            "source_file": "accurate.parquet",
            "sha256": hashes["accurate.parquet"],
            "protocol": "full 3-method x 4-budget multi-hop extension (3,307 docs) with binary/entity split",
            "methods": list(DEFAULT_METHODS),
            "budgets": list(DEFAULT_BUDGETS),
            "queries": {"evaluated": 100, "binary_yes_no": 12, "non_binary_entity": 88},
            "artifact": "careledger/evidence/public-memory/analysis/comparative_summary.json",
        },
        "HA-01": {
            "benchmark": "Team-Authored Healthcare Analogues (MedMemoryBench, ESL-Bench, LongMedBench)",
            "source_file": "scripts/health_protocol_eval.py",
            "protocol": "locally authored evidence coverage only (8 seeds x 7 tasks)",
            "methods": ["governed"],
            "budgets": [256],
            "queries": {"evaluated": 56},
            "artifact": "careledger/evidence/public-memory/health-analogues.json",
        },
        "HA-02": {
            "benchmark": "Team-Authored Healthcare Analogues (Comparative)",
            "source_file": "scripts/analyze_public_benchmarks.py",
            "protocol": "4-method x 2-budget comparative run across the 8 seeds x 7 tasks",
            "methods": ["governed", "bm25", "ablation", "vector"],
            "budgets": [256, 512],
            "queries": {"evaluated": 56, "runs": len(health_cmp["trials"])},
            "artifact": "careledger/evidence/public-memory/analysis/health_comparative.json",
        },
    }


def run_all(
    cache: Path,
    out_dir: Path,
    trials_path: Path,
    summary_path: Path,
    health_path: Path,
    workers: int = 12,
    archive: Path | None = None,
    skip_experiments: bool = False,
) -> dict:
    """Execute baseline audit, raw-dataset diagnostics, and full comparative runs."""
    inputs(cache, fetch=False)
    out_dir.mkdir(parents=True, exist_ok=True)

    t_start = perf_counter()
    print("[1/6] Running baseline audit and raw-dataset diagnostics...", flush=True)
    baseline = verify_and_analyze_baseline(trials_path, summary_path, health_path)
    diagnostics = diagnose_raw_datasets(cache, trials_path)
    (out_dir / "baseline_analysis.json").write_text(
        json.dumps(baseline, indent=2), encoding="utf8"
    )
    (out_dir / "diagnostics.json").write_text(
        json.dumps(diagnostics, indent=2), encoding="utf8"
    )
    print(f"  done in {perf_counter()-t_start:.1f}s", flush=True)

    if skip_experiments:
        return {"baseline": baseline, "diagnostics": diagnostics}

    ranker = GpuVectorRanker(archive=archive)
    print(f"[2/6] Initialized GpuVectorRanker ({ranker.provider}, batch={ranker.batch_size})", flush=True)
    all_rows = []

    # 1. PB-LME-02: Full 500-query LongMemEval-S (governed, bm25 on CPU workers; vector on CUDA GPU)
    lme_items = build_longmemeval_items(cache)
    t_lme_cpu = perf_counter()
    all_rows.extend(
        _run_cpu_parallel(
            [("PB-LME-02", ds, grp, recs, qs, ("governed", "bm25"), DEFAULT_BUDGETS) for ds, grp, recs, qs in lme_items],
            workers=workers,
        )
    )
    print(f"[3/6] LongMemEval-S governed+bm25 (500 Q x 4 budgets) done in {perf_counter()-t_lme_cpu:.1f}s", flush=True)
    t_lme_gpu = perf_counter()
    all_rows.extend(
        _run_gpu_vector(
            [("PB-LME-02", ds, grp, recs, qs, ("vector",), DEFAULT_BUDGETS) for ds, grp, recs, qs in lme_items],
            ranker=ranker,
        )
    )
    print(f"[4/6] LongMemEval-S vector (500 Q x 4 budgets) done in {perf_counter()-t_lme_gpu:.1f}s", flush=True)

    # Clear huge LongMemEval vector cache before LoCoMo + MAB + HA to keep RAM low
    lme_encoded = len(ranker.vectors)
    lme_batches = ranker.calls
    ranker.vectors.clear()

    # 2. PB-LCM-02 & PB-LCM-03: Full LoCoMo Cat 1-4 (1533) & Cat 5 (446)
    t_loc = perf_counter()
    loc_items = build_locomo_items(cache, include_cat5=True)
    all_rows.extend(
        _run_cpu_parallel(
            [("PB-LCM-02", ds, grp, recs, qs, ("governed", "bm25"), DEFAULT_BUDGETS) for ds, grp, recs, qs in loc_items],
            workers=min(workers, len(loc_items)),
        )
    )
    all_rows.extend(
        _run_gpu_vector(
            [("PB-LCM-02", ds, grp, recs, qs, ("vector",), DEFAULT_BUDGETS) for ds, grp, recs, qs in loc_items],
            ranker=ranker,
        )
    )
    print(f"[5/6] LoCoMo Cat 1-5 (1979 Q x 3 methods x 4 budgets) done in {perf_counter()-t_loc:.1f}s", flush=True)

    # 3. PB-MAB-02 (ruler_qa1_197K) & PB-MAB-03 (ruler_qa2_421K)
    t_mab = perf_counter()
    mab_cpu_items = []
    mab_gpu_items = []
    for exp_id, src in [("PB-MAB-02", "ruler_qa1_197K"), ("PB-MAB-03", "ruler_qa2_421K")]:
        mab_items = build_mab_items(cache, src)
        mab_cpu_items.extend(
            (exp_id, ds, grp, recs, qs, ("governed", "bm25"), DEFAULT_BUDGETS)
            for ds, grp, recs, qs in mab_items
        )
        mab_gpu_items.extend(
            (exp_id, ds, grp, recs, qs, ("vector",), DEFAULT_BUDGETS)
            for ds, grp, recs, qs in mab_items
        )
    all_rows.extend(_run_cpu_parallel(mab_cpu_items, workers=2))
    all_rows.extend(_run_gpu_vector(mab_gpu_items, ranker=ranker))
    print(f"[6/6] MemoryAgentBench ruler_qa1+qa2 & HA-02 finishing (MAB took {perf_counter()-t_mab:.1f}s)", flush=True)

    # Split binary yes/no vs non-binary entity on ruler_qa2_421K
    pf = pq.ParquetFile(cache / "accurate.parquet")
    qa2_rec = [b.to_pylist()[0] for b in pf.iter_batches(batch_size=1)][1]
    qa2_binary_ids = {
        str(idx)
        for idx, ans in enumerate(qa2_rec["answers"])
        if ans and ans[0].strip().lower() in {"yes", "no"}
    }

    comp_summary = aggregate_comparative(all_rows)
    qa2_split = {}
    for method in DEFAULT_METHODS:
        for budget in DEFAULT_BUDGETS:
            sub = [
                r
                for r in all_rows
                if r["experiment_id"] == "PB-MAB-03"
                and r["method"] == method
                and int(r["budget"]) == budget
            ]
            qa2_split[f"{method}@{budget}"] = {
                "binary_yes_no": summarize_rows(
                    [r for r in sub if r["id"] in qa2_binary_ids]
                ),
                "non_binary_entity": summarize_rows(
                    [r for r in sub if r["id"] not in qa2_binary_ids]
                ),
            }
    comp_summary["PB-MAB-03_answer_split"] = qa2_split

    # Verify exact reproduction of baseline public_memory_eval.py @ governed/512
    assert comp_summary["PB-LME-02"]["governed@512"]["answerable"]["success"] == 317
    assert comp_summary["PB-LME-02"]["governed@512"]["unanswerable"]["success"] == 0
    assert comp_summary["PB-LCM-02"]["governed@512"]["overall"]["success"] == 611
    assert comp_summary["PB-MAB-02"]["governed@512"]["overall"]["success"] == 84

    # 4. HA-02: Comparative healthcare protocol analogues
    health_cmp = run_health_comparative(ranker=ranker)

    ranker_meta = ranker.metadata() | {
        "longmemeval_unique_texts_encoded": lme_encoded,
        "longmemeval_embedding_batches": lme_batches,
        "remaining_datasets_unique_texts_encoded": len(ranker.vectors),
    }
    experiment_index = build_experiment_index(
        baseline=baseline,
        comp_summary=comp_summary,
        health_cmp=health_cmp,
        ranker_meta=ranker_meta,
    )

    with (out_dir / "comparative_trials.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_rows)
    (out_dir / "comparative_summary.json").write_text(
        json.dumps(comp_summary, indent=2), encoding="utf8"
    )
    (out_dir / "health_comparative.json").write_text(
        json.dumps(health_cmp, indent=2), encoding="utf8"
    )
    (out_dir / "experiment_index.json").write_text(
        json.dumps(experiment_index, indent=2), encoding="utf8"
    )
    return {
        "baseline": baseline,
        "diagnostics": diagnostics,
        "comparative": comp_summary,
        "health_comparative": health_cmp["summary"],
        "experiment_index": experiment_index,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=Path(".runtime/public-memory"))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("careledger/evidence/public-memory/analysis"),
    )
    parser.add_argument(
        "--trials",
        type=Path,
        default=Path("careledger/evidence/public-memory/trials.csv"),
    )
    parser.add_argument(
        "--summary",
        type=Path,
        default=Path("careledger/evidence/public-memory/summary.json"),
    )
    parser.add_argument(
        "--health",
        type=Path,
        default=Path("careledger/evidence/public-memory/health-analogues.json"),
    )
    parser.add_argument("--archive", type=Path, default=None)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--skip-experiments", action="store_true")
    args = parser.parse_args()
    result = run_all(
        cache=args.cache,
        out_dir=args.output,
        trials_path=args.trials,
        summary_path=args.summary,
        health_path=args.health,
        workers=args.workers,
        archive=args.archive,
        skip_experiments=args.skip_experiments,
    )
    print(
        json.dumps(
            {k: list(v.keys()) if isinstance(v, dict) else v for k, v in result.items()},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
