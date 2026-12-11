"""Multi-seed evaluation runner (5+ seeds, paired CIs, exact sign tests, SHA-256 freeze, Phase 1 vs Phase 2)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ..gen.build import generate_patient_bundle
from .freeze import freeze_configuration, verify_freeze
from .metrics import exact_sign_test, paired_bootstrap_ci
from .probes import evaluate_seed


def run_evaluation_suite(
    *,
    carememory_root: Path | str | None = None,
    output_dir: Path | str = "results",
    dev_seeds: list[int] | None = None,
    sealed_seeds: list[int] | None = None,
    noise_scales: list[int] | None = None,
    budget: int = 800,
    embed_backend: str = "auto",
) -> dict[str, Any]:
    """Run disjoint dev & sealed 5-seed sweeps with paired CIs, sign tests, and freeze verification."""
    root = Path(carememory_root) if carememory_root else Path(__file__).resolve().parents[3]
    out = Path(output_dir)
    if not out.is_absolute():
        out = root / out
    out.mkdir(parents=True, exist_ok=True)

    d_seeds = list(dev_seeds or [100, 101, 102, 103, 104])
    s_seeds = list(sealed_seeds or [200, 201, 202, 203, 204])
    scales = list(noise_scales or [0, 10, 100])

    lock_path = out / "sealed_freeze.json"
    freeze_info = freeze_configuration(
        root,
        dev_seeds=d_seeds,
        sealed_seeds=s_seeds,
        noise_scales=scales,
        output_path=lock_path,
    )

    def _run_seed_group(seeds: list[int], mode: str, noise_mult: int) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for idx, sd in enumerate(seeds):
            pid = f"SYN-{sd:05d}"
            evs, prb = generate_patient_bundle(
                patient_id=pid,
                seed=sd,
                noise_multiplier=noise_mult,
            )
            rows.append(
                evaluate_seed(
                    patient_id=pid,
                    events=evs,
                    probes=prb,
                    ingestion_mode=mode,
                    budget=budget,
                    embed_backend=embed_backend,
                    db_path=":memory:",
                )
            )
        return rows

    def _summarize_group(rows: list[dict[str, Any]]) -> dict[str, Any]:
        methods = ("eRST", "eRST_no_closure", "B3_filtered_recency", "B1_chunked_rag", "B2_rolling_summary")
        fidelity_summary: dict[str, Any] = {}
        for m in methods:
            b_rates = [r["fidelity"][m]["bundle_rate"] for r in rows]
            d_accs = [r["fidelity"][m]["decision_acc"] for r in rows]
            toks = [r["fidelity"][m]["mean_tokens"] for r in rows]
            fidelity_summary[m] = {
                "bundle_rate_ci": paired_bootstrap_ci(b_rates),
                "decision_acc_ci": paired_bootstrap_ci(d_accs),
                "mean_tokens": round(sum(toks) / max(1, len(toks)), 2),
            }

        erst_b = [r["fidelity"]["eRST"]["bundle_rate"] for r in rows]
        erst_d = [r["fidelity"]["eRST"]["decision_acc"] for r in rows]
        b3_b = [r["fidelity"]["B3_filtered_recency"]["bundle_rate"] for r in rows]
        b3_d = [r["fidelity"]["B3_filtered_recency"]["decision_acc"] for r in rows]
        b1_b = [r["fidelity"]["B1_chunked_rag"]["bundle_rate"] for r in rows]

        return {
            "n_seeds": len(rows),
            "fidelity": fidelity_summary,
            "paired_tests": {
                "eRST_vs_B3_bundle": exact_sign_test(erst_b, b3_b),
                "eRST_vs_B3_decision": exact_sign_test(erst_d, b3_d),
                "eRST_vs_B1_bundle": exact_sign_test(erst_b, b1_b),
            },
            "revision": {
                "eRST_acc_ci": paired_bootstrap_ci([r["revision"]["eRST_accuracy"] for r in rows]),
                "eRST_stale_rate": round(sum(r["revision"]["eRST_stale_rate"] for r in rows) / max(1, len(rows)), 4),
            },
            "conflicts": {
                "recall_ci": paired_bootstrap_ci([r["conflicts"]["eRST_recall"] for r in rows]),
                "silent_persistence_rate": round(sum(r["conflicts"]["silent_persistence_rate"] for r in rows) / max(1, len(rows)), 4),
            },
            "access": {
                "leakage_rate": round(sum(r["access"]["leakage_rate"] for r in rows) / max(1, len(rows)), 4),
                "over_restriction_rate": round(sum(r["access"]["over_restriction_rate"] for r in rows) / max(1, len(rows)), 4),
                "stub_presence_rate": round(sum(r["access"]["stub_present"] for r in rows) / max(1, len(rows)), 4),
            },
            "deletion": {
                "verifier_pass_rate": round(sum(r["deletion"]["verifier_pass"] for r in rows) / max(1, len(rows)), 4),
                "max_residual_hits": max((r["deletion"]["residual_hits"] for r in rows), default=0),
                "hashes_intact_rate": round(sum(r["deletion"]["hashes_intact"] for r in rows) / max(1, len(rows)), 4),
            },
            "auditability": {
                "chain_verified_rate": round(sum(float(r["auditability"]["chain_verified"]) for r in rows) / max(1, len(rows)), 4),
                "who_what_why_rate": round(sum(r["auditability"]["who_what_why_rate"] for r in rows) / max(1, len(rows)), 4),
            },
            "compression_curve": rows[0]["compression_curve"] if rows else [],
            "rejected_events_mean": round(sum(r["rejected_events"] for r in rows) / max(1, len(rows)), 2),
        }

    # Verify freeze integrity before sealed run
    if not verify_freeze(root, lock_path):
        raise RuntimeError("Code/config modified after freeze lockfile generation")

    noise_sweep: dict[str, Any] = {}
    for mult in scales:
        sealed_rows = _run_seed_group(s_seeds, "oracle", mult)
        noise_sweep[f"{mult}x"] = _summarize_group(sealed_rows)

    # Extraction ablation at mid noise (10x) on sealed seeds: Phase 1 (oracle) vs Phase 2 (rules & slm)
    mid_noise = 10 if 10 in scales else scales[0]
    ablation_extractors = {
        "oracle": _summarize_group(_run_seed_group(s_seeds, "oracle", mid_noise)),
        "rules": _summarize_group(_run_seed_group(s_seeds, "rules", mid_noise)),
        "slm": _summarize_group(_run_seed_group(s_seeds, "slm", mid_noise)),
    }

    dev_baseline = _summarize_group(_run_seed_group(d_seeds, "oracle", mid_noise))

    report = {
        "freeze_sha256": freeze_info["freeze_sha256"],
        "freeze_verified_post_run": verify_freeze(root, lock_path),
        "dev_seeds": d_seeds,
        "sealed_seeds": s_seeds,
        "noise_scales": scales,
        "budget": budget,
        "embed_backend": embed_backend,
        "dev_summary": dev_baseline,
        "sealed_noise_sweep": noise_sweep,
        "extractor_ablation": ablation_extractors,
    }

    json_out = out / "eval_summary.json"
    json_out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")

    # Emit crisp human-readable evaluation report
    lines = [
        "# eRST-GraphRAG (`carememory`) Multi-Seed Evaluation Report",
        "",
        f"- **Freeze SHA-256**: `{report['freeze_sha256']}` (`verified={report['freeze_verified_post_run']}`)",
        f"- **Disjoint Dev Seeds**: `{d_seeds}` | **Sealed Seeds**: `{s_seeds}` | **Budget**: `{budget}` tokens",
        "",
        "## Sealed Trajectory Fidelity Across Noise Scales (Mean, Bootstrap 95% CI)",
        "",
        "| Noise | `eRST` Bundle / Decision | `eRST_no_closure` Bundle / Decision | `B3` Filtered RAG Bundle / Decision | `B1` Chunked RAG Bundle / Decision | `B2` Rolling Summary Bundle / Decision | `eRST vs B3` Sign-Test p |",
        "|---:|---|---|---|---|---|---|",
    ]
    for mult in scales:
        key = f"{mult}x"
        g = noise_sweep[key]
        f = g["fidelity"]
        pval = g["paired_tests"]["eRST_vs_B3_decision"]["p_value"]
        lines.append(
            f"| {key} | "
            f"`{f['eRST']['bundle_rate_ci'][0]}` / `{f['eRST']['decision_acc_ci'][0]}` | "
            f"`{f['eRST_no_closure']['bundle_rate_ci'][0]}` / `{f['eRST_no_closure']['decision_acc_ci'][0]}` | "
            f"`{f['B3_filtered_recency']['bundle_rate_ci'][0]}` / `{f['B3_filtered_recency']['decision_acc_ci'][0]}` | "
            f"`{f['B1_chunked_rag']['bundle_rate_ci'][0]}` / `{f['B1_chunked_rag']['decision_acc_ci'][0]}` | "
            f"`{f['B2_rolling_summary']['bundle_rate_ci'][0]}` / `{f['B2_rolling_summary']['decision_acc_ci'][0]}` | "
            f"`{pval}` |"
        )
    lines.extend(["", "## Phase 1 Oracle vs. Phase 2 Extractors (`10x` Noise, Sealed)", ""])
    lines.append("| Mode | `eRST` Bundle Rate | `eRST` Decision Acc | Revision Acc | Conflict Recall | Rejected Events/Seed |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for mode_name in ("oracle", "rules", "slm"):
        ag = ablation_extractors[mode_name]
        lines.append(
            f"| `{mode_name}` | `{ag['fidelity']['eRST']['bundle_rate_ci'][0]}` | "
            f"`{ag['fidelity']['eRST']['decision_acc_ci'][0]}` | "
            f"`{ag['revision']['eRST_acc_ci'][0]}` | "
            f"`{ag['conflicts']['recall_ci'][0]}` | `{ag['rejected_events_mean']}` |"
        )

    (out / "eval_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 5-seed comparative evaluation of carememory vs baselines.")
    parser.add_argument("--dev-seeds", type=int, nargs="+", default=[100, 101, 102, 103, 104])
    parser.add_argument("--sealed-seeds", type=int, nargs="+", default=[200, 201, 202, 203, 204])
    parser.add_argument("--noise-scales", type=int, nargs="+", default=[0, 10, 100])
    parser.add_argument("--budget", type=int, default=800)
    parser.add_argument("--output", type=str, default="results")
    parser.add_argument("--embed-backend", type=str, default="auto")
    args = parser.parse_args()
    res = run_evaluation_suite(
        dev_seeds=args.dev_seeds,
        sealed_seeds=args.sealed_seeds,
        noise_scales=args.noise_scales,
        budget=args.budget,
        output_dir=args.output,
        embed_backend=args.embed_backend,
    )
    print(json.dumps({"freeze_sha256": res["freeze_sha256"], "noise_scales": list(res["sealed_noise_sweep"].keys())}, indent=2))


if __name__ == "__main__":
    main()
