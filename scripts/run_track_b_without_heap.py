"""Replay Track B scoring without the optional Python heap profiler."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

from carememory.eval import track_b_eval
from carememory.eval.orig_benches import enable_cuda_dlls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--cuda-dlls", action="store_true")
    args = parser.parse_args()
    if args.output_dir.exists():
        raise SystemExit("Use a fresh output directory")
    if args.cuda_dlls:
        enable_cuda_dlls()
    track_b_eval.tracemalloc = SimpleNamespace(
        start=lambda: None, stop=lambda: None, get_traced_memory=lambda: (0, 0),
    )
    data = track_b_eval.run_track_b(output_dir=args.output_dir)
    telemetry = data["section_3_public_track_b"].get("e11_latency_and_tokenizer_telemetry")
    if telemetry is not None:
        telemetry["peak_python_heap_mb"] = None
        telemetry["heap_profile_enabled"] = False
    data["replay_cuda_dlls_preloaded"] = args.cuda_dlls
    output = args.output_dir / "track_b_summary.json"
    output.write_text(json.dumps(data, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
