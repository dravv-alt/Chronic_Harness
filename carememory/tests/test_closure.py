"""P1/P2/P7 tests: anchored hard-bundle closure, G1 verify_closure, elisions, witnesses, and S1/S2."""

from __future__ import annotations

from carememory.closure import hard_bundle, verify_closure
from carememory.gateway import MemoryGateway
from carememory.gen.build import generate_patient_bundle
from carememory.ingest.validate import ingest_event
from carememory.models import day_to_iso


def test_hard_bundle_is_anchored_not_global() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    t0 = day_to_iso(1)
    # Cluster A: order + condition
    gw.observe(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id="SYN-A",
        kind="order",
        body="Continue lisinopril 10 mg daily",
        valid_from=t0,
        tx_from=t0,
        csu_id="ord-a",
    )
    gw.observe(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id="SYN-A",
        kind="contraindication",
        body="Hold lisinopril if potassium > 5.5 mEq/L",
        valid_from=t0,
        tx_from=t0,
        edges_out=[("ord-a", "CONDITION_ON")],
        csu_id="cond-a",
    )
    # Cluster B: disconnected unrelated order + condition
    gw.observe(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id="SYN-A",
        kind="order",
        body="Continue metformin 500 mg daily",
        valid_from=t0,
        tx_from=t0,
        csu_id="ord-b",
    )
    gw.observe(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id="SYN-A",
        kind="contraindication",
        body="Hold metformin if eGFR < 30 mL/min",
        valid_from=t0,
        tx_from=t0,
        edges_out=[("ord-b", "CONDITION_ON")],
        csu_id="cond-b",
    )

    bundle_a = hard_bundle(gw.store.conn, "ord-a", t0, t0)
    assert bundle_a == {"ord-a", "cond-a"}
    assert "cond-b" not in bundle_a
    gw.close()


def test_s1_s2_closure_witness_and_budget_elision() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    evs, probes = generate_patient_bundle(patient_id="SYN-00011", seed=42, noise_multiplier=10)
    for ev in evs:
        assert ingest_event(gw, ev, mode="oracle").accepted

    p1 = probes["scenarios"]["S1"]
    # Early check (Day 6 -> potassium 4.4 <= 5.5)
    ctx_early = gw.assemble(
        agent="mon",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id="SYN-00011",
        query=p1["query"],
        t=p1["t_early"],
        x=p1["t_early"],
        budget=800,
    )
    assert set(p1["expected_bundle_ids"]).issubset(set(ctx_early.manifest.included_ids))
    assert any(w.predicate_triggered is False for w in ctx_early.manifest.witnesses)
    assert verify_closure(gw.store.conn, gw.policy, ctx_early.manifest).passed

    # Breach check (Day 35 -> potassium 5.9 > 5.5)
    ctx_breach = gw.assemble(
        agent="mon",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id="SYN-00011",
        query=p1["query"],
        t=p1["t_breach"],
        x=p1["t_breach"],
        budget=800,
    )
    assert set(p1["expected_bundle_ids"]).issubset(set(ctx_breach.manifest.included_ids))
    assert any(w.predicate_triggered is True and w.reading_value == p1["breach_val"] for w in ctx_breach.manifest.witnesses)
    assert verify_closure(gw.store.conn, gw.policy, ctx_breach.manifest).passed

    # Tight budget (20 tokens): bundle cannot fit whole -> atomic elision (neither partial member nor governor emitted)
    ctx_tiny = gw.assemble(
        agent="mon",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id="SYN-00011",
        query=p1["query"],
        t=p1["t_breach"],
        x=p1["t_breach"],
        budget=20,
    )
    assert ctx_tiny.manifest.included_ids == []
    assert any(e.reason == "budget" for e in ctx_tiny.manifest.elided)
    assert verify_closure(gw.store.conn, gw.policy, ctx_tiny.manifest).passed

    # S2 exception chain must pull rule + exception + authorization together
    p2 = probes["scenarios"]["S2"]
    ctx_s2 = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="medication_review",
        patient_id="SYN-00011",
        query=p2["query"],
        t=p2["t_active"],
        x=p2["t_active"],
        budget=800,
    )
    assert set(p2["expected_bundle_ids"]).issubset(set(ctx_s2.manifest.included_ids))
    assert verify_closure(gw.store.conn, gw.policy, ctx_s2.manifest).passed
    gw.close()
