"""Test whether optional expansion accounts for HA-02's 256-unit joint misses."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

from carememory.eval.orig_benches import enable_cuda_dlls, run_ha_01_02
from carememory.gateway import MemoryGateway
from carememory.search.embed import Embedder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    enable_cuda_dlls()
    embedder = Embedder()
    assemble = MemoryGateway.assemble

    def disable_optional_for_joint_query(gateway, **kwargs):
        if (kwargs["enable_closure"] and kwargs["budget"] == 256
                and kwargs["query"] == "clinic check-in and diary collection"):
            kwargs["enable_soft_expansion"] = False
        return assemble(gateway, **kwargs)

    arms = {}
    for arm, method in (("original", assemble), ("without_optional_expansion", disable_optional_for_joint_query)):
        directory = args.output / arm
        directory.mkdir()
        with patch.object(MemoryGateway, "assemble", method):
            run_ha_01_02(embedder, pub_dir=directory, analysis_dir=directory)
        report = json.loads((directory / "health_comparative.json").read_text(encoding="utf-8"))
        arms[arm] = [row for row in report["trials"] if row["task"] ==
                     "cross-visit instruction and visit observation" and row["method"] == "eRST"]
    (args.output / "paired-joint.json").write_text(
        json.dumps({"backend": embedder.active_backend, "arms": arms}, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
