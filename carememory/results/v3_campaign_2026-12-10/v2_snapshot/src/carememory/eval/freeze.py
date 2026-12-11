"""Code, config, and seed SHA-256 freeze lockfile before running sealed evaluation (Section 10)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def compute_tree_manifest(root_dir: Path) -> dict[str, str]:
    """Hash every source & YAML config file deterministically."""
    hashes: dict[str, str] = {}
    for sub in ("src", "config"):
        base = root_dir / sub
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(root_dir).as_posix()
            hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def freeze_configuration(
    root_dir: Path,
    *,
    dev_seeds: list[int],
    sealed_seeds: list[int],
    noise_scales: list[int],
    output_path: Path,
) -> dict[str, Any]:
    """Verify disjoint dev/sealed seeds and emit SHA-256 lockfile before sealed run."""
    overlap = set(dev_seeds) & set(sealed_seeds)
    if overlap:
        raise ValueError(f"Development and sealed seeds must be disjoint; overlap={sorted(overlap)}")

    file_hashes = compute_tree_manifest(root_dir)
    combined = hashlib.sha256(
        json.dumps(
            {
                "files": file_hashes,
                "dev_seeds": dev_seeds,
                "sealed_seeds": sealed_seeds,
                "noise_scales": noise_scales,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    lock = {
        "freeze_sha256": combined,
        "dev_seeds": dev_seeds,
        "sealed_seeds": sealed_seeds,
        "noise_scales": noise_scales,
        "file_count": len(file_hashes),
        "files": file_hashes,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(lock, indent=2, sort_keys=True), encoding="utf-8")
    return lock


def verify_freeze(root_dir: Path, lock_path: Path) -> bool:
    """Confirm no code or config files changed since sealed freeze lockfile was written."""
    saved = json.loads(lock_path.read_text(encoding="utf-8"))
    current_files = compute_tree_manifest(root_dir)
    return saved.get("files") == current_files
