"""Audit archived V3 development results without running public retrieval."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import mean, median

import pyarrow.parquet as pq


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--public-cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    def load(path):
        return json.loads((args.archive / path).read_text(encoding="utf-8"))

    horizons = load("v3/horizon/extreme-long-horizon.json")["EXT-LH-01"]["horizons"]
    checkpoints = [row for horizon in horizons for row in horizon["checkpoint_trials"]]
    extra_sets = Counter(tuple(sorted(set(r["returned_ids"]) - set(r["expected_ids"])))
                         for r in checkpoints if not r["exact_passed"])
    budgets = {}
    for kind, rows in (
        ("all", checkpoints),
        ("exact", [r for r in checkpoints if r["exact_passed"]]),
        ("non_exact", [r for r in checkpoints if not r["exact_passed"]]),
    ):
        vals = sorted(r["used_tokens"] for r in rows)
        budgets[kind] = {"count": len(vals), "min": vals[0], "mean": mean(vals),
                         "median": median(vals), "p95": vals[(95 * len(vals) + 99) // 100 - 1],
                         "max": vals[-1]}

    ranking = load("workflow_retry.json")["ranking"]
    by_case = defaultdict(dict)
    for trial in ranking["trials"]:
        by_case[(trial["case"], trial["budget"])][trial["policy"]] = trial["returned"]
    ranking_differences = [
        {"case": case, "budget": budget, "returned": selections}
        for (case, budget), selections in by_case.items()
        if len({tuple(ids) for ids in selections.values()}) > 1
    ]
    health = load("v3/parity/public-memory/analysis/health_comparative.json")["trials"]
    low_budget = [
        {"seed": r["seed"], "tokens": r["tokens"],
         "missing": sorted(set(r["expected"]) - set(r["observed"]))}
        for r in health if r["task"] == "cross-visit instruction and visit observation"
        and r["budget"] == 256 and r["method"] == "eRST" and not r["all_required"]
    ]

    eventqa = defaultdict(Counter)
    for row in pq.read_table(args.public_cache / "accurate.parquet").to_pylist():
        source = row["metadata"]["source"]
        if source.startswith("eventqa"):
            history = str(row["context"]).lower()
            answers = [
                [str(value).lower() for value in (answer if isinstance(answer, list) else [answer])
                 if str(value).strip()]
                for answer in row["answers"]
            ]
            eventqa[source]["questions"] += len(answers)
            eventqa[source]["legacy_strings_in_full_history"] += sum(
                any(candidate in history for candidate in alternatives) for alternatives in answers
            )

    track_b = load("track_b_retry/track_b_summary.json")
    report = {
        "historical_extra_sets": [{"ids": ids, "packets": count} for ids, count in extra_sets.items()],
        "historical_regex_units": budgets,
        "e10_archived_scores": ranking["scores"],
        "e10_cases_with_any_returned_order_difference": ranking_differences,
        "ha02_failed_joint_packets_at_256": low_budget,
        "eventqa_full_history_string_ceiling": eventqa,
        "long_questions_answer_string_diagnostic": track_b["section_3_public_track_b"]["longmemeval_gt200_truncation_check"],
        "archived_discourse_matrix": track_b["section_2_discourse_and_stress"]["matrix_2x2"],
    }
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
