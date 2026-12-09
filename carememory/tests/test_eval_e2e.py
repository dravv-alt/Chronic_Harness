"""End-to-end tests: generator reproducibility, validation queue, extraction, baselines vs eRST, UI bootstrap."""

from __future__ import annotations

from pathlib import Path

from carememory.eval.freeze import verify_freeze
from carememory.eval.metrics import exact_sign_test, paired_bootstrap_ci
from carememory.eval.run import run_evaluation_suite
from carememory.gateway import MemoryGateway
from carememory.gen.build import build_dataset
from carememory.ingest.validate import ingest_event, validate_and_commit
from carememory.models import day_to_iso
from carememory.ui.app import build_demo_gateway


def test_generator_identical_hashes_on_same_seed(tmp_path: Path) -> None:
    m1 = build_dataset(output_dir=tmp_path / "run1", seed=999, patients=4, noise_multiplier=5)
    m2 = build_dataset(output_dir=tmp_path / "run2", seed=999, patients=4, noise_multiplier=5)
    assert m1["files"] == m2["files"]


def test_validation_rejects_impossible_interval_and_uncertain_edge() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-VAL"
    # 1. Impossible valid_to <= valid_from
    v1 = validate_and_commit(
        gw,
        patient_id=pid,
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        raw_text="Invalid interval order",
        proposed_payload={
            "csus": [
                {
                    "local_id": "bad-int",
                    "kind": "order",
                    "body": "Invalid interval",
                    "slot": "med:x:status",
                    "valid_from": day_to_iso(10),
                    "valid_to": day_to_iso(5),
                }
            ],
            "edges": [],
        },
        tx_from=day_to_iso(10),
    )
    assert v1.accepted is False
    assert v1.queue_id is not None

    # 2. Low-confidence hard governance edge routed to review_queue instead of DB write
    v2 = validate_and_commit(
        gw,
        patient_id=pid,
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        raw_text="Uncertain hard link",
        proposed_payload={
            "csus": [
                {"local_id": "n1", "kind": "order", "body": "Drug A order", "slot": "med:a:status", "valid_from": day_to_iso(1)},
                {"local_id": "c1", "kind": "condition", "body": "Condition X", "slot": "cond:x:a", "valid_from": day_to_iso(1)},
            ],
            "edges": [
                {"src_ref": "c1", "dst_ref": "n1", "rel": "CONDITION_ON", "confidence": 0.45}
            ],
            "overall_confidence": 0.80,
        },
        tx_from=day_to_iso(1),
    )
    assert v2.accepted is False
    q_cnt = gw.store.conn.execute("SELECT COUNT(*) FROM review_queue").fetchone()[0]
    assert q_cnt == 2
    gw.close()


def test_five_seed_evaluation_baselines_statistical_tests_and_freeze(tmp_path: Path) -> None:
    report = run_evaluation_suite(
        output_dir=tmp_path / "results",
        dev_seeds=[100, 101, 102, 103, 104],
        sealed_seeds=[200, 201, 202, 203, 204],
        noise_scales=[0, 10],
        budget=700,
        embed_backend="hashed",
    )
    assert report["freeze_verified_post_run"] is True
    lock_file = tmp_path / "results" / "sealed_freeze.json"
    carememory_root = Path(__file__).resolve().parents[1]
    assert verify_freeze(carememory_root, lock_file) is True
    assert (tmp_path / "results" / "eval_report.md").exists()

    s10 = report["sealed_noise_sweep"]["10x"]
    erst_bundle = s10["fidelity"]["eRST"]["bundle_rate_ci"][0]
    erst_dec = s10["fidelity"]["eRST"]["decision_acc_ci"][0]
    b3_bundle = s10["fidelity"]["B3_filtered_recency"]["bundle_rate_ci"][0]
    assert erst_bundle == 1.0
    assert erst_dec == 1.0
    assert erst_bundle >= b3_bundle
    assert s10["deletion"]["verifier_pass_rate"] == 1.0
    assert s10["deletion"]["max_residual_hits"] == 0
    assert s10["access"]["leakage_rate"] == 0.0
    assert s10["auditability"]["chain_verified_rate"] == 1.0

    # Verify stats helper math directly
    ci_m, ci_lo, ci_hi = paired_bootstrap_ci([1.0, 1.0, 1.0, 1.0, 1.0])
    assert (ci_m, ci_lo, ci_hi) == (1.0, 1.0, 1.0)
    st = exact_sign_test([1, 1, 1, 1, 1, 1], [0, 0, 0, 0, 0, 0])
    assert st["p_value"] < 0.05


def test_ui_demo_gateway_bootstrap() -> None:
    gw, probes, db_file = build_demo_gateway(seed=1234, noise_multiplier=2)
    assert db_file.exists()
    assert probes["patient_id"] == "SYN-00001"
    assert gw.verify_audit() == (True, None)
    gw.close()
