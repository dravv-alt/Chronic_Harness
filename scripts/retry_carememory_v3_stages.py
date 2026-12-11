"""Retry failed frozen campaign stages sequentially after contention clears."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import time

from run_carememory_v3 import ROOT, digest, json_write, score_public


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    run = args.run.resolve()
    completion_path = run / "completion.json"
    completion = json.loads(completion_path.read_text(encoding="utf-8"))
    inputs = json.loads((run / "inputs.json").read_text(encoding="utf-8"))
    if any(digest(ROOT / path) != value for path, value in inputs["source"].items()):
        raise SystemExit("The campaign source changed. Run a new frozen campaign.")
    retry = run / f"retry_{time.time_ns()}"
    retry.mkdir()
    for name, status in list(completion["stages"].items()):
        if not status:
            continue
        original = run / f"{name}.stage.json"
        meta = json.loads(original.read_text(encoding="utf-8"))
        new = meta["command"].copy()
        for flag in ("--output", "--output-dir"):
            if flag in new:
                i = new.index(flag) + 1
                destination = Path(new[i]).resolve()
                if not destination.is_relative_to(run) or destination == run:
                    raise ValueError(f"Stage output is outside the campaign directory: {destination}")
                if destination.is_dir() and any(destination.iterdir()):
                    destination.rename(retry / f"{name}_previous_outputs")
        env = os.environ.copy()
        env.update(PYTHONPATH=os.pathsep.join(meta["pythonpath"]), PYTHONUNBUFFERED="1",
                   PYTHONIOENCODING="utf-8", HF_HUB_OFFLINE="1")
        start = time.perf_counter()
        logfile = run / f"{name}.log"
        logfile.rename(retry / logfile.name)
        original.rename(retry / original.name)
        print(f"{name}: retry started", flush=True)
        with logfile.open("xb") as output:
            result = subprocess.run(new, cwd=meta["cwd"], env=env, stdout=output, stderr=subprocess.STDOUT)
        meta.update(exit_code=result.returncode, elapsed_s=round(time.perf_counter() - start, 3),
                    previous_attempt=str(retry.relative_to(run)))
        json_write(original, meta)
        completion["stages"][name] = result.returncode
        print(f"{name}: retry exit {result.returncode}", flush=True)
    public = run / "public_score_audit.json"
    scores = json.loads(public.read_text(encoding="utf-8"))
    for version, name in (("v2", "v2_matched"), ("v3", "v3")):
        path = run / version / "parity/public-memory/analysis/comparative_trials.csv"
        if path.exists():
            scores[name] = score_public(path)
    json_write(public, scores)
    counts: dict[str, int] = {}
    for row in scores.get("v3", []):
        method = row["method"]
        counts[method] = counts.get(method, 0) + row["n"]
    completion["public_counts"] = counts
    completion["public_coverage_ok"] = counts == {
        "carememory": 10716, "BM25_uncapped_matched": 10716, "B5_hybrid_matched": 10716,
    }
    completion["artifact_sha256"] = {
        str(p.relative_to(run)): digest(p) for p in sorted(run.rglob("*"))
        if p.is_file() and "v2_snapshot" not in p.parts and p != completion_path
    }
    json_write(completion_path, completion)
    return int(any(completion["stages"].values()) or not completion["public_coverage_ok"])


if __name__ == "__main__":
    raise SystemExit(main())
