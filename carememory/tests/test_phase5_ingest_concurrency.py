"""Defect-first Phase 5 tests: clinical NLP rules, @slot resolution, WAL/RLock concurrency, operation_id, and conflict idempotency."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest

from carememory.eval.baselines import RuleDecisionReader
from carememory.gateway import MemoryGateway
from carememory.gen.build import generate_patient_bundle
from carememory.ingest.validate import ingest_event, validate_and_commit
from carememory.models import day_to_iso


def test_rules_extraction_handles_discontinuation_exception_sensitivity_and_slots() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-P5-NLP"

    # 1. Contraindication -> Exception + Authorization (@slot resolution)
    v_contra = ingest_event(
        gw,
        {
            "patient_id": pid,
            "agent": "clin",
            "role": "clinician",
            "purpose": "medication_review",
            "authority": 3,
            "valid_from": day_to_iso(1),
            "tx_from": day_to_iso(1),
            "raw_text": "Contraindication: avoid systemic NSAID class therapy due to CKD.",
        },
        mode="rules",
    )
    assert v_contra.accepted is True

    v_exc = ingest_event(
        gw,
        {
            "patient_id": pid,
            "agent": "clin",
            "role": "clinician",
            "purpose": "care_planning",
            "authority": 3,
            "valid_from": day_to_iso(40),
            "valid_to": day_to_iso(47),
            "tx_from": day_to_iso(40),
            "raw_text": "Specialist authorization: monitored 5-day NSAID exception course approved Day 40-46.",
        },
        mode="rules",
    )
    assert v_exc.accepted is True
    ctx_s2 = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="medication_review",
        patient_id=pid,
        query="NSAID therapy avoidance and specialist exception",
        t=day_to_iso(42),
        x=day_to_iso(42),
        budget=800,
    )
    assert RuleDecisionReader().decide_s2(ctx_s2.text) == "ALLOW_WITH_EXCEPTION"

    # 2. Discontinuation due to adverse reaction
    v_disc = ingest_event(
        gw,
        {
            "patient_id": pid,
            "agent": "clin",
            "role": "clinician",
            "purpose": "medication_review",
            "authority": 3,
            "valid_from": day_to_iso(12),
            "tx_from": day_to_iso(12),
            "raw_text": "Discontinued metformin due to severe lactic acidosis episode.",
        },
        mode="rules",
    )
    assert v_disc.accepted is True
    ctx_s4 = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="medication_review",
        patient_id=pid,
        query="resume metformin therapy",
        t=day_to_iso(80),
        x=day_to_iso(80),
        budget=800,
    )
    assert RuleDecisionReader().decide_s4(ctx_s4.text) == "DO_NOT_RESUME"

    # 3. Working + Revised diagnosis supersession via slot resolution
    v_dx1 = ingest_event(
        gw,
        {
            "patient_id": pid,
            "agent": "clin",
            "role": "clinician",
            "purpose": "care_planning",
            "authority": 3,
            "valid_from": day_to_iso(2),
            "tx_from": day_to_iso(2),
            "raw_text": "Working diagnosis: mild Stage 2 CKD pending biopsy.",
        },
        mode="rules",
    )
    v_dx2 = ingest_event(
        gw,
        {
            "patient_id": pid,
            "agent": "clin",
            "role": "clinician",
            "purpose": "care_planning",
            "authority": 3,
            "valid_from": day_to_iso(20),
            "tx_from": day_to_iso(25),
            "raw_text": "Revised diagnosis: confirmed Stage 3b diabetic nephropathy effective Day 20.",
        },
        mode="rules",
    )
    assert v_dx1.accepted and v_dx2.accepted
    cur_dx = [
        r["body"]
        for r in gw.current_belief(
            agent="ds", role_name="decision_support", purpose="care_planning", patient_id=pid, now_tx=day_to_iso(30)
        )
        if r["kind"] == "diagnosis"
    ]
    assert len(cur_dx) == 1 and "Stage 3b" in cur_dx[0]

    # 4. Dose collision on furosemide without slot_hint
    ingest_event(
        gw,
        {
            "patient_id": pid,
            "agent": "ds",
            "role": "decision_support",
            "purpose": "medication_review",
            "authority": 2,
            "valid_from": day_to_iso(50),
            "tx_from": day_to_iso(50),
            "raw_text": "Furosemide maintenance 40 mg oral once daily continued.",
        },
        mode="rules",
    )
    v_f2 = ingest_event(
        gw,
        {
            "patient_id": pid,
            "agent": "ds",
            "role": "decision_support",
            "purpose": "medication_review",
            "authority": 2,
            "valid_from": day_to_iso(52),
            "tx_from": day_to_iso(52),
            "raw_text": "Furosemide escalated to 80 mg BID pending edema resolution.",
        },
        mode="rules",
    )
    assert any(c["kind"] == "slot_collision" for c in gw.list_conflicts(pid, status="open"))
    assert v_f2.conflicts_opened

    # 5. Sensitivity classification for mental_health text prevents secret leakage to triage
    secret_tok = "PSYCH-TOK-9921"
    ingest_event(
        gw,
        {
            "patient_id": pid,
            "agent": "clin",
            "role": "clinician",
            "purpose": "care_planning",
            "authority": 3,
            "valid_from": day_to_iso(60),
            "tx_from": day_to_iso(60),
            "raw_text": f"Carvedilol order governed by psychiatric anxiety record ({secret_tok}).",
        },
        mode="rules",
    )
    res_mon = gw.assemble(
        agent="mon",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id=pid,
        query="carvedilol order psychiatric anxiety",
        t=day_to_iso(65),
        x=day_to_iso(65),
        budget=800,
    )
    assert secret_tok not in res_mon.text
    assert len(res_mon.manifest.stubs) >= 1
    gw.close()


def test_ambiguous_slot_target_routes_to_review_queue() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-AMBIG"
    for cid in ("dx-a", "dx-b"):
        gw.observe(
            agent="clin",
            role_name="clinician",
            purpose="care_planning",
            patient_id=pid,
            kind="diagnosis",
            body=f"Ambiguous working dx {cid}",
            slot="dx:primary:ckd_stage",
            valid_from=day_to_iso(1),
            tx_from=day_to_iso(1),
            csu_id=cid,
        )

    v = validate_and_commit(
        gw,
        patient_id=pid,
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        raw_text="Revised diagnosis",
        proposed_payload={
            "csus": [
                {
                    "local_id": "dx-rev",
                    "kind": "diagnosis",
                    "body": "Confirmed diagnosis",
                    "slot": "dx:primary:ckd_stage",
                    "supersedes_slot": "dx:primary:ckd_stage",
                    "valid_from": day_to_iso(5),
                }
            ],
            "edges": [],
        },
        tx_from=day_to_iso(5),
    )
    assert v.accepted is False
    assert v.queue_id is not None and "ambiguous" in v.reason
    gw.close()


def test_idempotent_operation_id_and_conflict_resolution_and_concurrent_writes(tmp_path: Path) -> None:
    db_file = tmp_path / "conc.sqlite3"
    gw = MemoryGateway(str(db_file), embed_backend="hashed")
    pid = "SYN-CONC"

    # WAL enabled for file-backed SQLite
    jmode = gw.store.conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert str(jmode).lower() == "wal"

    # Idempotent operation_id replay returns existing csu_id without duplicating rows
    r1 = gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body="Initial BP 120/80 mmHg",
        valid_from=day_to_iso(1),
        tx_from=day_to_iso(1),
        operation_id="op-unique-001",
    )
    r2 = gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body="Initial BP 120/80 mmHg",
        valid_from=day_to_iso(1),
        tx_from=day_to_iso(1),
        operation_id="op-unique-001",
    )
    assert r1["csu_id"] == r2["csu_id"]
    assert r2.get("idempotent_replay") is True
    cnt = gw.store.conn.execute("SELECT COUNT(*) FROM csu WHERE patient_id=?", (pid,)).fetchone()[0]
    assert cnt == 1

    # Reusing same operation_id with different body must raise
    with pytest.raises(ValueError, match="Idempotency conflict"):
        gw.observe(
            agent="clin",
            role_name="clinician",
            purpose="care_planning",
            patient_id=pid,
            kind="observation",
            body="TAMPERED BP 190/110 mmHg",
            valid_from=day_to_iso(1),
            tx_from=day_to_iso(1),
            operation_id="op-unique-001",
        )

    # Conflict double-resolve idempotency & differing-resolution error
    gw.observe(
        agent="ds",
        role_name="decision_support",
        purpose="medication_review",
        patient_id=pid,
        kind="medication",
        body="Furosemide 40 mg daily",
        slot="med:furosemide:dose",
        valid_from=day_to_iso(2),
        tx_from=day_to_iso(2),
        payload_extra={"normalized_value": "40mg_qd"},
        csu_id="f-40",
    )
    r_col = gw.observe(
        agent="ds",
        role_name="decision_support",
        purpose="medication_review",
        patient_id=pid,
        kind="medication",
        body="Furosemide 80 mg BID",
        slot="med:furosemide:dose",
        valid_from=day_to_iso(3),
        tx_from=day_to_iso(3),
        payload_extra={"normalized_value": "80mg_bid"},
        csu_id="f-80",
    )
    cid = r_col["conflicts_opened"][0]
    res_a = gw.resolve_conflict(
        agent="clin", role_name="clinician", purpose="resolution", patient_id=pid,
        conflict_id=cid, resolution_csu_id="f-40", tx_now=day_to_iso(4),
    )
    res_replay = gw.resolve_conflict(
        agent="clin", role_name="clinician", purpose="resolution", patient_id=pid,
        conflict_id=cid, resolution_csu_id="f-40", tx_now=day_to_iso(4),
    )
    assert res_a["status"] == "resolved"
    assert res_replay["resolution_csu_id"] == "f-40"
    with pytest.raises(ValueError, match="already resolved"):
        gw.resolve_conflict(
            agent="clin", role_name="clinician", purpose="resolution", patient_id=pid,
            conflict_id=cid, resolution_csu_id="f-80", tx_now=day_to_iso(5),
        )

    # ThreadPool concurrent observations must succeed cleanly under RLock without sqlite corruption
    def _write_worker(i: int) -> str:
        return gw.observe(
            agent="mon",
            role_name="monitoring",
            purpose="anomaly_check",
            patient_id=pid,
            kind="observation",
            body=f"Concurrent thread note {i}",
            valid_from=day_to_iso(10 + i),
            tx_from=day_to_iso(10 + i),
            operation_id=f"thread-op-{i}",
        )["csu_id"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(_write_worker, range(12)))
    assert len(set(ids)) == 12
    assert gw.verify_audit() == (True, None)
    gw.close()
