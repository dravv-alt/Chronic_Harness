"""Run and audit a frozen CareMemory v3 campaign using fresh output paths."""

from __future__ import annotations

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import zipfile


ROOT = Path(__file__).resolve().parents[1]
CM = ROOT / "carememory"
CACHE = ROOT / ".runtime/public-memory"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_write(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")


def source_paths():
    for base in (CM / "src", CM / "config", CM / "tests", ROOT / "careledger/harness"):
        yield from (p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    yield Path(__file__).resolve()
    yield ROOT / "scripts/analyze_public_benchmarks.py"
    yield ROOT / "scripts/public_memory_eval.py"


def make_v2_snapshot(out: Path) -> Path:
    root = out / "v2_snapshot"
    lock = json.loads((CM / "results/native_v2/sealed_freeze.json").read_text(encoding="utf-8"))
    with zipfile.ZipFile(CM / "results/v3_provenance/v2_source.zip") as archive:
        if set(archive.namelist()) != set(lock["files"]):
            raise ValueError("Archived v2 source differs from its manifest")
        for name, expected in lock["files"].items():
            data = archive.read(name)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"v2 source hash mismatch: {name}")
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    return root


def run_stage(out: Path, name: str, args: list[str], *, src: Path, reader_deps: Path | None = None):
    env = os.environ.copy()
    search = [str(src), str(ROOT / "careledger"), str(ROOT)]
    if reader_deps is not None:
        search.insert(0, str(reader_deps))
    env["PYTHONPATH"] = os.pathsep.join(search)
    env["PYTHONUNBUFFERED"] = "1"
    env["HF_HUB_OFFLINE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    command = [sys.executable, *args]
    meta = {
        "command": command, "cwd": str(ROOT), "pythonpath": search,
        "started_utc": datetime.now(timezone.utc).isoformat(),
    }
    json_write(out / f"{name}.running.json", meta)
    start = time.perf_counter()
    print(f"{name}: started", flush=True)
    with (out / f"{name}.log").open("wb") as log:
        proc = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    meta.update(exit_code=proc.returncode, elapsed_s=round(time.perf_counter() - start, 3))
    json_write(out / f"{name}.stage.json", meta)
    print(f"{name}: exit {proc.returncode} ({meta['elapsed_s']}s)", flush=True)
    return name, proc.returncode


def score_public(path: Path) -> list[dict]:
    tallies = Counter()
    seen = set()
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[k] for k in ("experiment_id", "dataset", "method", "budget", "metric"))
            trial = (*key, row["group"], row["id"])
            if trial in seen:
                raise ValueError(f"Duplicate public evaluation trial: {trial}")
            seen.add(trial)
            tallies[(*key, "n")] += 1
            tallies[(*key, "hits")] += int(row["success"])
    return [
        dict(zip(("experiment", "dataset", "method", "budget", "metric"), key[:-1]))
        | {"n": n, "hits": tallies[(*key[:-1], "hits")]}
        for key, n in sorted(tallies.items()) if key[-1] == "n"
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--reader-deps", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    v2 = make_v2_snapshot(out)
    source_before = {str(p.relative_to(ROOT)): digest(p) for p in sorted(source_paths())}
    json_write(out / "inputs.json", {
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "git_status": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True),
        "platform": platform.platform(), "python": sys.version,
        "packages": subprocess.check_output([sys.executable, "-m", "pip", "list", "--format=json"], text=True),
        "source": source_before, "datasets": {
            p.name: digest(p) for p in sorted(CACHE.iterdir()) if p.is_file()
        },
    })
    src = CM / "src"
    tests = [
        run_stage(out, "carememory_tests", ["-m", "pytest", str(CM / "tests"), "-q", "-p", "no:cacheprovider"], src=src),
        run_stage(out, "careledger_tests", ["-m", "unittest", "discover", "-s", str(ROOT / "careledger/tests"), "-p", "test_[ap]*.py"], src=src),
    ]
    if any(code for _, code in tests):
        return 1

    def native_and_workflow():
        for version, tree in (("v3", CM), ("v2", v2)):
            yield run_stage(out, f"{version}_native", [
                "-m", "carememory.eval.run", "--budget", "700", "--output", str(out / version / "native"),
            ], src=tree / "src")
        yield run_stage(out, "v3_workflow", [
            "-m", "carememory.eval.workflow_v3", "--output", str(out / "workflow.json"),
            "--model", str(args.model.resolve()),
        ], src=src, reader_deps=args.reader_deps.resolve() if args.reader_deps else None)

    def parity():
        for version, tree in (("v3", CM), ("v2", v2)):
            cmd = [
                "-m", "carememory.eval.orig_benches", "--stage", "all", "--workers", str(args.workers),
                "--cache", str(CACHE), "--output-dir", str(out / version / "parity"),
            ]
            if version == "v3":
                cmd.append("--public-controls")
            yield run_stage(out, f"{version}_parity", cmd, src=tree / "src")

    def track_b():
        for version, tree in (("v3", CM), ("v2", v2)):
            yield run_stage(out, f"{version}_track_b", [
                "-m", "carememory.eval.track_b_eval", "--output-dir", str(out / version / "track_b"),
            ], src=tree / "src")

    def horizon():
        # The isolated v2 tree still executes the same relocated Care Ledger arm.
        wrapper = (
            "from pathlib import Path; from carememory.eval import extreme_horizon as m; "
            "m._repo_root = Path.cwd; m.main()"
        )
        for version, tree in (("v3", CM), ("v2", v2)):
            yield run_stage(out, f"{version}_horizon", [
                "-c", wrapper, "--years", "5", "10", "15", "--checkpoint-stride", "1",
                "--output-dir", str(out / version / "horizon"),
            ], src=tree / "src")

    with ThreadPoolExecutor(max_workers=4) as pool:
        groups = list(pool.map(lambda run: list(run()), (native_and_workflow, parity, track_b, horizon)))
    statuses = dict(tests + [row for group in groups for row in group])
    changed = source_before != {str(p.relative_to(ROOT)): digest(p) for p in sorted(source_paths())}
    reports = {}
    for name, path in (
        ("care_ledger_archived", ROOT / "careledger/evidence/public-memory/analysis/comparative_trials.csv"),
        ("v1_archived", CM / "results/original_bench_parity/public-memory/analysis/comparative_trials.csv"),
        ("v2_archived", CM / "results/original_bench_parity_v2/public-memory/analysis/comparative_trials.csv"),
        ("v2_matched", out / "v2/parity/public-memory/analysis/comparative_trials.csv"),
        ("v3", out / "v3/parity/public-memory/analysis/comparative_trials.csv"),
    ):
        if path.exists():
            try:
                reports[name] = score_public(path)
            except ValueError as error:
                reports[name] = {"error": str(error)}
    json_write(out / "public_score_audit.json", reports)
    v3_rows = reports.get("v3", [])
    control_counts = Counter()
    if isinstance(v3_rows, list):
        for row in v3_rows:
            control_counts[row["method"]] += row["n"]
    expected_counts = {
        "carememory": 10_716, "BM25_uncapped_matched": 10_716, "B5_hybrid_matched": 10_716,
    }
    public_coverage_ok = control_counts == expected_counts
    json_write(out / "completion.json", {
        "stages": statuses, "source_changed_during_run": changed,
        "public_coverage_ok": public_coverage_ok, "public_counts": control_counts,
        "artifact_sha256": {
            str(p.relative_to(out)): digest(p) for p in sorted(out.rglob("*"))
            if p.is_file() and "v2_snapshot" not in p.parts
        },
    })
    return int(changed or any(statuses.values()) or not public_coverage_ok)


if __name__ == "__main__":
    raise SystemExit(main())
