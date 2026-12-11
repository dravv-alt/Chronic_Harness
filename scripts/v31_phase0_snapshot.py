"""Preserve local source bytes and identify campaign artifacts for Phase 0."""
import hashlib
import json
import platform
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / "carememory/results/v3_1/phase0"
out.mkdir(parents=True, exist_ok=False)
paths = []
for directory in ("carememory/src", "carememory/config", "carememory/tests", "scripts"):
    paths.extend(p for p in (root / directory).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix not in {".pyc", ".pyo"})
manifest = {}
with zipfile.ZipFile(out / "current-source.zip", "x", compression=zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(paths):
        relative = path.relative_to(root).as_posix()
        data = path.read_bytes()
        manifest[relative] = hashlib.sha256(data).hexdigest()
        archive.writestr(relative, data)
campaign = root / "carememory/results/v3_campaign_2026-12-10"
references = [campaign / "inputs.json", campaign / "completion.json", campaign / "v3/native/sealed_freeze.json", campaign / "v2/native/sealed_freeze.json", root / "carememory/results/v3_provenance/v2_source.zip", root / "carememory/results/v3_abstention_followup/workflow.json", root / "carememory/results/v3_abstention_followup/workflow_retry.json"]
metadata = {"head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
            "status": subprocess.check_output(["git", "status", "--short"], cwd=root, text=True),
            "python": sys.version, "platform": platform.platform(), "current_files": manifest,
            "references": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None for p in references}}
(out / "inventory.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
print(out)
