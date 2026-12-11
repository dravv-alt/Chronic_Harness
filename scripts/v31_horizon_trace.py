"""Observe root, closure and final packet paths for synthetic monthly checkpoints."""

import argparse
from functools import wraps
from importlib import import_module
import json
from pathlib import Path
from unittest.mock import patch

from carememory.eval import extreme_horizon


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--embed-backend", default="hashed")
    args = parser.parse_args()
    assembly = import_module("carememory.assemble")
    observed = []
    original_timed = extreme_horizon._assemble_timed
    original_hard = assembly.hard_bundle
    original_pins = assembly._pinned_seed_ids
    pending = None

    @wraps(original_timed)
    def capture(gw, **kwargs):
        nonlocal pending
        pending = {"roots": {}, "pinned_seeds": []}
        try:
            packet, elapsed = original_timed(gw, **kwargs)
            observed.append({
                "t": kwargs["t"], "x": kwargs["x"], "role": kwargs["role_name"],
                "purpose": kwargs["purpose"], "query": kwargs["query"],
                "included": packet.manifest.included_ids, **pending,
                "bundles": [
                    {"root": b.root, "edges": b.edges, "pinned": b.pinned,
                     "members": [member.csu_id for member in b.members],
                     "soft_member_ids": sorted(b.soft_member_ids), "tokens": b.tokens}
                    for b in packet.bundles
                ],
            })
            return packet, elapsed
        finally:
            pending = None

    @wraps(original_hard)
    def hard(db, seed, *args, **kwargs):
        result = original_hard(db, seed, *args, **kwargs)
        if pending is not None:
            pending["roots"][seed] = sorted(result)
        return result

    @wraps(original_pins)
    def pins(*args, **kwargs):
        result = original_pins(*args, **kwargs)
        if pending is not None:
            pending["pinned_seeds"] = result
        return result

    with (args.output.open("x", encoding="utf-8") as stream,
          patch.object(extreme_horizon, "_assemble_timed", capture),
          patch.object(assembly, "hard_bundle", hard),
          patch.object(assembly, "_pinned_seed_ids", pins)):
        for years in (5, 10, 15):
            observed.clear()
            result = extreme_horizon.run_extreme_parity_horizon(
                years=(years,), embed_backend=args.embed_backend, include_careledger=False,
            )
            rows = result["horizons"][0]["checkpoint_trials"]
            expected = {
                (row["valid_time"], row["transaction_time"], tuple(row["returned_ids"])): row
                for row in rows
            }
            count = 0
            for item in observed:
                key = (item["t"], item["x"], tuple(item["included"]))
                row = expected.pop(key, None)
                if row is not None:
                    item["years"] = years
                    item["expected"] = row["expected_ids"]
                    item["extras"] = sorted(set(item["included"]) - set(item["expected"]))
                    print(json.dumps(item), file=stream)
                    count += 1
            if count != len(rows):
                raise RuntimeError(f"Captured {count} of {len(rows)} checkpoints at {years} years")


if __name__ == "__main__":
    main()
