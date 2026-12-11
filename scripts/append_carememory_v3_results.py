"""Render the frozen v3 campaign report and verify an optional append."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "carememory/results"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def internal(path):
    out = {}
    for row in load(path / "results.json")["results"]:
        if row["method"] in ("governed", "eRST"):
            out[f'INT-SYN-01 @{row["budget"]}'] = f'{round(row["correct"] * row["n"])}/{row["n"]}'
    for label, entries in (
        ("INT-GOV-01", list(load(path / "governance.json")["counts"].values())),
        ("INT-LH-01", [
            {"checks": x["temporal_checks"], "failures": x["temporal_failures"]}
            for x in load(path / "long-horizon.json")
        ]),
        ("INT-STR-01", [
            {"checks": 1, "failures": not x["passed"]}
            for x in load(path / "streaming.json")["checks"]
        ]),
    ):
        out[label] = f'{sum(r["checks"] - r["failures"] for r in entries)}/{sum(r["checks"] for r in entries)}'
    ha = load(path / "public-memory/analysis/health_comparative.json")["summary"]
    for method, by_suite in ha.items():
        if method.startswith(("eRST@", "governed@")):
            n = sum(x["queries"] for x in by_suite.values())
            hits = sum(x["complete"] for x in by_suite.values())
            out[f'HA-02 @{method.split("@")[1]}'] = f'{hits}/{n}'
    return out


def public_pairs(paths: list[tuple[Path, str]], current: Path) -> list[str]:
    def by_case(path, method):
        with path.open(encoding="utf-8", newline="") as stream:
            return {
                tuple(r[k] for k in ("experiment_id", "dataset", "budget", "metric", "group", "id")):
                int(r["success"])
                for r in csv.DictReader(stream) if r["method"] == method
            }

    if not current.exists():
        return []
    v3 = by_case(current, "carememory")
    lines = [
        "", "| Reference | Experiment | Budget | Paired cases | v3 wins | Reference wins | v3 only | Reference only |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for path, name in paths:
        if not path.exists():
            continue
        candidate = by_case(path, "governed" if name == "Care Ledger" else "carememory")
        groups = defaultdict(lambda: [0, 0, 0, 0, 0])
        for key in v3.keys() | candidate.keys():
            experiment, _, budget, *_ = key
            g = groups[experiment, budget]
            if key in v3 and key in candidate:
                g[0] += 1
                g[1] += v3[key] > candidate[key]
                g[2] += v3[key] < candidate[key]
            else:
                g[3] += key in v3
                g[4] += key in candidate
        for (experiment, budget), counts in sorted(groups.items(), key=lambda x: (x[0][0], int(x[0][1]))):
            lines.append("| " + " | ".join(map(str, (name, experiment, budget, *counts))) + " |")
    return lines


def report(run: Path) -> str:
    done = load(run / "completion.json")
    recovered = done.get("recovered_stages", {})
    link = "../" + run.relative_to(ROOT).as_posix()
    audited = done["public_coverage_ok"] and not done["source_changed_during_run"]
    complete = audited and all(code == 0 or stage in recovered for stage, code in done["stages"].items())
    date = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M IST")
    lines = [
        "", f"## RUN-CM-V3 — CareMemory V3 ({date})", "",
        f"- Campaign execution status: **{'complete' if complete else 'incomplete'}**.",
        f"- [Input hashes and environment]({link}/inputs.json), [exit codes and artifact hashes]({link}/completion.json), "
        f"[recomputed public scores]({link}/public_score_audit.json).",
        "- Historical data and native seeds are regression references. Workflow cases are synthetic development and pilot data. "
        "A separately authored holdout and clinical transfer remain unmeasured.",
        "- The historical SLM arm is rules-based simulation. The local model is evaluated separately as an extractive reader.",
        "- Concurrent stages may contend for compute. Treat these wall times as descriptive.",
        "", "| Stage | Exit | Seconds | Artifacts |", "|---|---:|---:|---|",
    ]
    for stage, code in done["stages"].items():
        meta = load(run / f"{stage}.stage.json")
        lines.append(f'| {stage} | {code} | {meta["elapsed_s"]} | [Command]({link}/{stage}.stage.json) · [Log]({link}/{stage}.log) |')
    for stage, retry in recovered.items():
        lines.append(f'| {stage} retry | 0 | {retry.get("elapsed_s", "—")} | [Log]({link}/{retry["log"]}) · [Artifact]({link}/{retry["artifact"]}) |')

    if (run / "v3/native/eval_summary.json").exists():
        n = load(run / "v3/native/eval_summary.json")
        lines.extend(["", "### Native and Track A", "",
                      f'- Native freeze SHA-256: {n["freeze_sha256"]}. Post-run verification: {n["freeze_verified_post_run"]}. '
                      f'[Full native results]({link}/v3/native/eval_summary.json).'])
    paths = [
        ROOT / "careledger/evidence", RESULTS / "original_bench_parity",
        RESULTS / "original_bench_parity_v2", run / "v2/parity", run / "v3/parity",
    ]
    scores = [internal(path) if all((path / name).exists() for name in (
        "results.json", "governance.json", "long-horizon.json", "streaming.json",
        "public-memory/analysis/health_comparative.json",
    )) else {} for path in paths]
    lines.extend(["", "| Internal metric | Care Ledger | v1 | v2 archive | v2 replay | v3 |",
                  "|---|---:|---:|---:|---:|---:|"])
    for key in sorted(set().union(*(d.keys() for d in scores))):
        lines.append("| " + " | ".join([key] + [d.get(key, "—") for d in scores]) + " |")

    lines.extend(["", "### Public evaluation", "",
                  "| Experiment | Dataset | Metric | Budget | Care Ledger governed | v1 | v2 archive | v2 replay | v3 | Uncapped BM25 | Flat hybrid |",
                  "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
    matrix = defaultdict(dict)
    series = ["care_ledger_archived", "v1_archived", "v2_archived", "v2_matched", "v3",
              "BM25_uncapped_matched", "B5_hybrid_matched"]
    for reference, entries in load(run / "public_score_audit.json").items():
        if not isinstance(entries, list):
            continue
        for row in entries:
            method = row["method"]
            if reference == "care_ledger_archived" and method != "governed":
                continue
            key = tuple(row[x] for x in ("experiment", "dataset", "metric", "budget"))
            column = reference if method in ("governed", "carememory") else method
            matrix[key][column] = f'{row["hits"]}/{row["n"]}'
    for key, value in sorted(matrix.items(), key=lambda pair: (*pair[0][:3], int(pair[0][3]))):
        lines.append("| " + " | ".join([*key] + [value.get(c, "—") for c in series]) + " |")
    v3_cells = [row for row in matrix.values() if "v3" in row]
    if v3_cells and all(row.get("v2 archive") == row["v3"] == row.get("v2 replay") for row in v3_cells):
        lines.append(f"\nThe CareMemory v3 aggregate matched both v2 references in all {len(v3_cells)} public score cells.")
    if v3_cells and all(row.get("B5_hybrid_matched") == row["v3"] for row in v3_cells):
        lines.append("The flat hybrid matched CareMemory in every cell. These flat-ingestion benchmarks yielded no measured discourse advantage.")
    lines.extend(["", f"[Public score rows and evidence IDs]({link}/v3/parity/public-memory/analysis/comparative_evidence.jsonl). "
                  "Each numerator uses its original scoring unit. Legacy empty packets and semantic abstention measure separate outcomes."])
    suffix = Path("public-memory/analysis/comparative_trials.csv")
    lines.extend(public_pairs(
        [(path / suffix, name) for path, name in zip(paths[:4], ("Care Ledger", "v1", "v2 archive", "v2 replay"))],
        paths[4] / suffix,
    ))

    for version in ("v3", "v2"):
        relative = Path(recovered.get(f"{version}_horizon", {}).get(
            "artifact", f"{version}/horizon/extreme-long-horizon.json",
        ))
        h = (run / relative).with_name("extreme_horizon_report.md")
        if h.exists():
            lines.extend(["", f"### {version} long-horizon results", "", h.read_text(encoding="utf-8"),
                          f"[Exact scores and checkpoints]({link}/{relative.as_posix()})."])
    horizon = run / "v3/horizon/extreme-long-horizon.json"
    if horizon.exists():
        for row in load(horizon)["EXT-LH-01"]["horizons"]:
            trials = row["checkpoint_trials"]
            if len(trials) != row["temporal_checks"] or sum(t["target_passed"] for t in trials) != row["assemble_target_passed"]:
                raise ValueError("Long-horizon trial counts do not reconcile")
            extras = Counter(
                cid for t in trials if not t["exact_passed"]
                for cid in set(t["returned_ids"]) - set(t["expected_ids"])
            )
            lines.append(f'- {row["years"]} years: frequent extra records on non-exact packets: {extras.most_common(5)}.')
    track_relative = recovered.get("v3_track_b", {}).get("artifact", "v3/track_b/track_b_summary.json")
    t = run / track_relative
    if t.exists():
        d = load(t)
        ext = d["section_2_discourse_and_stress"]
        b = d["section_3_public_track_b"]
        lines.extend(["", "### Track B and downstream reader", "",
                      f"- [Track B case scores and exact metrics]({link}/{track_relative}).",
                      f'- EXT-DISC-01 matrix: {json.dumps(ext["matrix_2x2"], sort_keys=True)}.',
                      f'- Paired tests: {json.dumps(ext["paired_significance"], sort_keys=True)}.',
                      f'- Public telemetry: {json.dumps(b.get("e11_latency_and_tokenizer_telemetry"), sort_keys=True)}.'])
        trials = b.get("eventqa_trials", [])
        lines.extend(["", "| Track B source | Trials | String hits at 512 | String hits at 2,048 |",
                      "|---|---:|---:|---:|"])
        for source in sorted({r["source"] for r in trials}):
            rows = [r for r in trials if r["source"] == source]
            lines.append(f'| {source} | {len(rows)} | {sum(r["hits_512"] for r in rows)} '
                         f'| {sum(r["hits_2048"] for r in rows)} |')
        lines.append("")
        for rid in (7, 8, 9):
            rows = [r for r in trials if r["row"] == rid]
            if rows:
                lines.append(f'- EventQA row {rid}: {sum(r["hits_512"] for r in rows)}/{len(rows)} '
                             f'at 512, {sum(r["hits_2048"] for r in rows)}/{len(rows)} at 2,048. '
                             'The v2 single-chunk runner reported zero on both budgets.')
        lines.append("- EventQA's prose chunks now fit into packets. Containment remains near zero under its full-string scorer. "
                     "This outcome establishes neither semantic answer quality nor improved EventQA retrieval.")
    workflow_relative = recovered.get("v3_workflow", {}).get("artifact", "workflow.json")
    if (run / workflow_relative).exists():
        w = load(run / workflow_relative)
        lines.append(f'- Development retrieval policies: {w["ranking"]["scores"]}. Selected: {w["ranking"]["winner"]}.')
        for arm in (True, False):
            trials = [r for r in w.get("reader_pilot", {}).get("trials", []) if r["closure"] == arm]
            for known in (True, False):
                rows = [r for r in trials if (r["expected"] is not None) == known]
                lines.append(f'- Reader closure={arm}, answerable={known}: {sum(r["correct"] for r in rows)}/{len(rows)} correct.')
        lines.append(f'- [Reader inputs, model hashes, citations and outcomes]({link}/{workflow_relative}).')
    tests = run / "careledger-full-tests.log"
    if tests.exists():
        lines.extend(["", f"[Supplementary full Care Ledger test log]({link}/careledger-full-tests.log)."])
    lines.extend([
        "", "### Inference and remaining gaps", "",
        "- The long-chain target metric checks the plan and governing rule IDs. The exact metric also penalizes "
        "other context in the packet. Improvement in target recovery alone does not establish minimal packets.",
        "- Compare CareMemory to the matched flat hybrid on the public suites to isolate changes visible under flat ingestion. "
        "Discourse effects are evaluated by the Track B ablations, whose fixture and workloads differ.",
        "- A valid citation can quote a note that says a fact was never recorded. Strict reader scoring requires an "
        "explicit abstention for that question. Preserve the distinction when interpreting the pilot.",
        "- Review the per-case and paired public results before attributing gains to a component. Ranking policy selection "
        "used authored development cases only. No calibration used the public abstention sets.",
    ])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--append", action="store_true")
    args = parser.parse_args()
    run = args.run.resolve()
    rendered = report(run)
    if not args.append:
        print(rendered)
        return
    ledger = ROOT / "docs/evalruns.md"
    previous = ledger.read_bytes()
    if f"/{run.name}/".encode() in previous:
        raise SystemExit("This campaign already appears in the ledger")
    payload = ("\n" + rendered).encode("utf-8")
    with ledger.open("ab") as stream:
        stream.write(payload)
    if ledger.read_bytes() != previous + payload:
        raise RuntimeError("Ledger failed the exact append verification")
    print(f"Appended {len(payload)} bytes. Original ledger SHA-256={hashlib.sha256(previous).hexdigest()}")


if __name__ == "__main__":
    main()
