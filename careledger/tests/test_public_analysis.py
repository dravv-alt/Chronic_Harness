"""Unit tests for the public benchmark analysis and comparative evaluation module."""

import csv
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.analyze_public_benchmarks import (
    GpuVectorRanker,
    _classify_missed_gold,
    _eval_records_task,
    _serialized_chunk_tokens,
    aggregate_comparative,
    cluster_bootstrap_ci,
    run_health_comparative,
    summarize_rows,
    verify_and_analyze_baseline,
    wilson_ci,
)
from harness.vector import VectorRanker


class PublicAnalysisTest(TestCase):
    def test_statistical_summaries_and_intervals(self):
        lo, hi = wilson_ci(317, 470)
        self.assertGreater(lo, 0.62)
        self.assertLess(hi, 0.72)
        self.assertEqual(wilson_ci(0, 0), [0.0, 0.0])

        rows = [
            {
                "group": "c1",
                "success": 1,
                "tokens": 100,
                "returned": 2,
                "gold": 2,
                "hits": 2,
                "question_truncated": False,
                "latency_ms": 1.5,
            },
            {
                "group": "c1",
                "success": 0,
                "tokens": 200,
                "returned": 4,
                "gold": 2,
                "hits": 1,
                "question_truncated": True,
                "latency_ms": 2.5,
            },
            {
                "group": "c2",
                "success": 1,
                "tokens": 150,
                "returned": 2,
                "gold": 1,
                "hits": 1,
                "question_truncated": False,
                "latency_ms": 3.0,
            },
        ]
        summary = summarize_rows(rows, cluster_key="group")
        self.assertEqual(summary["n"], 3)
        self.assertEqual(summary["success"], 2)
        self.assertEqual(summary["any_hit_count"], 3)
        self.assertAlmostEqual(summary["micro_recall"], 4 / 5, places=4)
        self.assertAlmostEqual(summary["micro_precision"], 4 / 8, places=4)
        self.assertEqual(summary["truncated_queries"], 1)
        ci = cluster_bootstrap_ci(rows, "group")
        self.assertLessEqual(ci[0], summary["rate"])
        self.assertGreaterEqual(ci[1], summary["rate"])

    def test_failure_classification_categories(self):
        # 1. topic_filter_dropped: gold chunk shares no non-stopword query terms
        chunks = [
            ("fixture/e0", "s0", "user discussed classical piano practice"),
            ("fixture/e1", "s1", "user adopted a rescue terrier named Milo"),
        ]
        cause, _ = _classify_missed_gold(chunks, "Where is my bicycle?", {"s0"}, 512)
        self.assertEqual(cause, "topic_filter_dropped")

        # 2. oversized_gold_chunk_gt_budget: matches topic but serialized size > budget
        big_body = "user bicycle " + " ".join(["pedal"] * 300)
        chunks_big = [("fixture/e0", "s0", big_body)]
        self.assertGreater(_serialized_chunk_tokens("fixture/e0", big_body), 256)
        cause_big, _ = _classify_missed_gold(
            chunks_big, "Where is my bicycle?", {"s0"}, 256
        )
        self.assertEqual(cause_big, "oversized_gold_chunk_gt_budget")

        # 3. ranked_below_budget_cutoff: small matching chunk exists and fits budget
        chunks_fit = [
            ("fixture/e0", "s0", "user likes red bicycle handlebars"),
            ("fixture/e1", "s1", "user bought bicycle lock"),
        ]
        cause_fit, info = _classify_missed_gold(
            chunks_fit, "Where is my bicycle?", {"s0"}, 512
        )
        self.assertEqual(cause_fit, "ranked_below_budget_cutoff")
        self.assertIsNotNone(info["best_rank"])

    def test_synthetic_eval_records_task_and_aggregation(self):
        records = [
            ("s1", "user My dog is named Barnaby and lives in Seattle."),
            ("s2", "assistant That sounds wonderful for your dog."),
            ("s3", "user I enjoy hiking near Rainier every summer."),
        ]
        queries = [
            ("q1", "single-session-user", "What is the name of my dog?", {"s1"}, [], None),
            ("q2_abs", "unanswerable", "What is the name of my dog?", set(), [], None),
            ("q3", "qa", "Where is the dog?", set(), ["Seattle"], None),
        ]
        items = [("EXP-TEST", "TestDS", "grp1", records, queries, ("governed", "bm25"), (256, 512))]
        rows = _eval_records_task((items, None))
        self.assertEqual(len(rows), 12)
        # q1 should succeed under governed@512
        q1_gov = next(
            r for r in rows if r["id"] == "q1" and r["method"] == "governed" and r["budget"] == 512
        )
        self.assertEqual(q1_gov["success"], 1)
        # q2_abs overlaps on "dog" and "name" -> fails abstention (success == 0)
        q2_gov = next(
            r for r in rows if r["id"] == "q2_abs" and r["method"] == "governed" and r["budget"] == 512
        )
        self.assertEqual(q2_gov["metric"], "empty_packet_on_unanswerable")
        self.assertEqual(q2_gov["success"], 0)
        # q3 matches "Seattle" with word boundaries
        q3_gov = next(
            r for r in rows if r["id"] == "q3" and r["method"] == "governed" and r["budget"] == 512
        )
        self.assertEqual(q3_gov["metric"], "gold_string_in_evidence")
        self.assertEqual(q3_gov["success"], 1)

        agg = aggregate_comparative(rows)
        self.assertIn("EXP-TEST", agg)
        self.assertIn("governed@512", agg["EXP-TEST"])
        self.assertIn("bm25@256", agg["EXP-TEST"])

    def test_verify_and_analyze_baseline_reconciles_fixture(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            trials_path = root / "trials.csv"
            summary_path = root / "summary.json"
            health_path = root / "health.json"
            with trials_path.open("w", encoding="utf8", newline="") as f:
                w = csv.DictWriter(
                    f,
                    fieldnames=[
                        "dataset",
                        "group",
                        "id",
                        "category",
                        "question_truncated",
                        "tokens",
                        "returned",
                        "gold",
                        "hits",
                        "metric",
                        "success",
                    ],
                )
                w.writeheader()
                w.writerow(
                    {
                        "dataset": "LongMemEval-S",
                        "group": "q1",
                        "id": "q1",
                        "category": "single-session-user",
                        "question_truncated": "False",
                        "tokens": 120,
                        "returned": 1,
                        "gold": 1,
                        "hits": 1,
                        "metric": "all_gold_evidence",
                        "success": 1,
                    }
                )
                w.writerow(
                    {
                        "dataset": "LoCoMo",
                        "group": "conv-1",
                        "id": "0",
                        "category": "4",
                        "question_truncated": "False",
                        "tokens": 180,
                        "returned": 2,
                        "gold": 1,
                        "hits": 0,
                        "metric": "all_gold_evidence",
                        "success": 0,
                    }
                )
            summary_path.write_text(
                json.dumps(
                    {
                        "sha256": {"dummy": "abc"},
                        "scores": {
                            "LongMemEval-S/all_gold_evidence": {"success": 1, "queries": 1},
                            "LoCoMo/all_gold_evidence": {"success": 0, "queries": 1},
                        },
                    }
                ),
                encoding="utf8",
            )
            health_path.write_text(
                json.dumps(
                    {
                        "trials": [
                            {
                                "reference": "MedMemoryBench",
                                "task": "updated instruction",
                                "seed": 0,
                                "all_required": True,
                                "tokens": 149,
                            }
                        ]
                    }
                ),
                encoding="utf8",
            )
            res = verify_and_analyze_baseline(trials_path, summary_path, health_path)
            self.assertEqual(res["total_public_trials"], 2)
            self.assertEqual(
                res["by_benchmark_metric"]["LongMemEval-S/all_gold_evidence"]["success"],
                1,
            )
            self.assertEqual(res["health_analogues"]["MedMemoryBench"]["complete"], 1)

    def test_gpu_vector_ranker_matches_cpu_and_health_comparative(self):
        gpu_r = GpuVectorRanker()
        cpu_r = VectorRanker()
        recs = [
            {"id": "e0", "recorded": 0, "body": "Monthly kidney clinic check-in schedule."},
            {"id": "e1", "recorded": 0, "body": "Routine weather observation."},
            {"id": "e2", "recorded": 0, "body": "Specialist review required before booking."},
        ]
        q = "kidney clinic check-in"
        self.assertEqual(
            [r["id"] for r in gpu_r.rank(recs, q)],
            [r["id"] for r in cpu_r.rank(recs, q)],
        )
        hc = run_health_comparative(gpu_r)
        self.assertEqual(hc["summary"]["governed@256"]["MedMemoryBench"]["complete"], 16)
        self.assertEqual(hc["summary"]["governed@256"]["LongMedBench"]["complete"], 8)
        self.assertEqual(hc["summary"]["ablation@256"]["MedMemoryBench"]["complete"], 0)
