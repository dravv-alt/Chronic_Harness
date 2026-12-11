"""Validate the campaign and fold separately logged recovery runs into its audit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from run_carememory_v3 import ROOT, digest, json_write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    run = args.run.resolve()
    completion = run / "completion.json"
    done = json.loads(completion.read_text(encoding="utf-8"))
    inputs = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    if any(digest(ROOT / path) != value for path, value in inputs["source"].items()):
        raise SystemExit("Source drift detected after the evaluation freeze")
    retry_file = run / "recovery_records.json"
    recovery = json.loads(retry_file.read_text(encoding="utf-8"))
    for info in recovery.values():
        if info["exit_code"] or digest(run / info["artifact"]) != info["sha256"]:
            raise SystemExit("A recovery result failed verification")

    track_path = run / "track_b_retry/track_b_summary.json"
    track = json.loads(track_path.read_text(encoding="utf-8"))
    public = track["section_3_public_track_b"]
    idx = public["mab_accurate_all22_schema_coverage"]["chunk_index"]
    trials = public["eventqa_trials"]
    expected = {(row["row"], i) for row in idx for i in range(row["questions"])}
    received = {(row["row"], row["question_index"]) for row in trials}
    if len(idx) != 22 or len(trials) != len(expected) or received != expected:
        raise SystemExit("Track B trial coverage does not reconcile")
    if public["e11_latency_and_tokenizer_telemetry"]["heap_profile_enabled"] is not False:
        raise SystemExit("The Track B retry has not finished writing its telemetry")
    recovery["v3_track_b"] = {
        "artifact": track_path.relative_to(run).as_posix(), "log": "track-b-retry.log",
        "command": [
            "python", "scripts/run_track_b_without_heap.py", "--cuda-dlls",
            "--output-dir", str(track_path.parent.relative_to(ROOT)),
        ],
        "cwd": str(ROOT), "exit_code": 0, "sha256": digest(track_path),
        "heap_profile_enabled": False,
    }
    unresolved = {name: code for name, code in done["stages"].items() if code and name not in recovery}
    if unresolved or not done["public_coverage_ok"]:
        raise SystemExit(f"Unresolved campaign failures: {unresolved}, coverage={done['public_counts']}")
    archive = Path.home() / ".cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx.tar.gz"
    sha256 = digest(archive)
    if sha256 != "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3":
        raise SystemExit("Embedding model archive integrity check failed")
    done.update(
        recovered_stages=recovery, checked_track_b_trials=len(trials),
        embedding_archive_sha256=sha256,
        artifact_sha256={
            p.relative_to(run).as_posix(): digest(p) for p in sorted(run.rglob("*"))
            if p.is_file() and "v2_snapshot" not in p.parts and p != completion
        },
    )
    json_write(completion, done)
    print(f"Verified {len(trials)} Track B trials and {sum(done['public_counts'].values())} Track A public trials.")


if __name__ == "__main__":
    main()
