"""Defect-first Phase 1 v2 tests: canonical bitemporal slices, 3-deep revisions, retractions, historical edges, and differential oracle."""

from __future__ import annotations

import pytest

from carememory.closure import verify_closure
from carememory.gateway import MemoryGateway
from carememory.models import AUTHORITY_CLINICIAN, day_to_iso


def test_bitemporal_before_and_late_preserve_governor_edge() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-BT-01"
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="condition",
        body="Hold plan if renal clearance unstable.",
        slot="cond:renal",
        valid_from=day_to_iso(1),
        tx_from=day_to_iso(1),
        authority=AUTHORITY_CLINICIAN,
        csu_id="rev-guard",
    )
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="order",
        body="Initial protocol: enalapril 5 mg daily.",
        slot="med:acei:plan",
        valid_from=day_to_iso(1),
        tx_from=day_to_iso(1),
        authority=AUTHORITY_CLINICIAN,
        edges_in=[("rev-guard", "CONDITION_ON")],
        csu_id="ord-init",
    )
    gw.propose_revision(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        supersedes_id="ord-init",
        kind="order",
        body="Amended protocol: enalapril 10 mg daily.",
        slot="med:acei:plan",
        valid_from=day_to_iso(35),
        tx_from=day_to_iso(40),
        authority=AUTHORITY_CLINICIAN,
        csu_id="ord-amend",
    )

    # before (t=34, x=89): ord-init + rev-guard active, ord-amend excluded
    ctx_before = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="enalapril protocol",
        t=day_to_iso(34),
        x=day_to_iso(89),
        budget=800,
    )
    assert {"ord-init", "rev-guard"}.issubset(set(ctx_before.manifest.included_ids))
    assert "ord-amend" not in ctx_before.manifest.included_ids
    assert verify_closure(gw.store.conn, gw.policy, ctx_before.manifest).passed

    # late (t=35, x=39): before tx=40 correction arrived, system still believed ord-init
    ctx_late = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="enalapril protocol",
        t=day_to_iso(35),
        x=day_to_iso(39),
        budget=800,
    )
    assert {"ord-init", "rev-guard"}.issubset(set(ctx_late.manifest.included_ids))
    assert "ord-amend" not in ctx_late.manifest.included_ids
    assert verify_closure(gw.store.conn, gw.policy, ctx_late.manifest).passed

    # corrected (t=35, x=40): ord-amend active, ord-init excluded
    ctx_corr = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="enalapril protocol",
        t=day_to_iso(35),
        x=day_to_iso(40),
        budget=800,
    )
    assert {"ord-amend", "rev-guard"}.issubset(set(ctx_corr.manifest.included_ids))
    assert "ord-init" not in ctx_corr.manifest.included_ids
    gw.close()


def test_three_deep_overlapping_backdated_revisions_and_partial_split() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-3DEEP"
    # r1: valid [10, inf), tx [10, inf)
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="diagnosis",
        body="Diagnosis alpha stage 1",
        slot="dx:stage",
        valid_from=day_to_iso(10),
        tx_from=day_to_iso(10),
        authority=AUTHORITY_CLINICIAN,
        csu_id="r1",
    )
    # r2: supersedes r1 at valid [30, inf), tx=40
    gw.propose_revision(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        supersedes_id="r1",
        kind="diagnosis",
        body="Diagnosis alpha stage 2",
        slot="dx:stage",
        valid_from=day_to_iso(30),
        tx_from=day_to_iso(40),
        authority=AUTHORITY_CLINICIAN,
        csu_id="r2",
    )
    # r3: supersedes r2 backdated earlier to valid [20, inf), tx=60
    gw.propose_revision(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        supersedes_id="r2",
        kind="diagnosis",
        body="Diagnosis alpha stage 3 revised",
        slot="dx:stage",
        valid_from=day_to_iso(20),
        tx_from=day_to_iso(60),
        authority=AUTHORITY_CLINICIAN,
        csu_id="r3",
    )

    expectations = [
        (15, 25, "r1"),  # initial belief before any revisions
        (25, 50, "r1"),  # after r2 (valid 30), before r3 (valid 20, tx 60)
        (35, 50, "r2"),  # after r2, before r3
        (15, 70, "r1"),  # unaffected earlier window [10, 20) after r3
        (25, 70, "r3"),  # overridden [20, 30) after r3
        (35, 70, "r3"),  # overridden [30, inf) after r3
    ]
    all_ids = {"r1", "r2", "r3"}
    for t_day, x_day, expected in expectations:
        ctx = gw.assemble(
            agent="ds",
            role_name="decision_support",
            purpose="care_planning",
            patient_id=pid,
            query="Diagnosis alpha",
            t=day_to_iso(t_day),
            x=day_to_iso(x_day),
            budget=800,
        )
        got = set(ctx.manifest.included_ids) & all_ids
        assert got == {expected}, f"Mismatch at (t={t_day}, x={x_day}): got={got}, expected={expected}"

        bel = {
            r["csu_id"]
            for r in gw.believed_at(
                agent="ds",
                role_name="decision_support",
                purpose="care_planning",
                patient_id=pid,
                tau=day_to_iso(x_day),
                t=day_to_iso(t_day),
            )
        } & all_ids
        assert bel == {expected}, f"believed_at(t, x) mismatch at ({t_day}, {x_day}): {bel}"

        tru = {
            r["csu_id"]
            for r in gw.true_at(
                agent="ds",
                role_name="decision_support",
                purpose="care_planning",
                patient_id=pid,
                t=day_to_iso(t_day),
                now_tx=day_to_iso(x_day),
            )
        } & all_ids
        assert tru == {expected}, f"true_at(t, now_tx) mismatch at ({t_day}, {x_day}): {tru}"
    gw.close()


def test_retraction_future_effective_and_temp_exception_semantics() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-EDGE-CASES"

    # Retraction test: r_orig valid [5, inf), tx=5; retracted on [15, inf) at tx=20
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="diagnosis",
        body="Provisional gout flare suspected.",
        slot="dx:gout",
        valid_from=day_to_iso(5),
        tx_from=day_to_iso(5),
        authority=AUTHORITY_CLINICIAN,
        csu_id="r-gout",
    )
    gw.propose_revision(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        supersedes_id="r-gout",
        kind="diagnosis",
        body="Retracted gout suspicion from Day 15 onward.",
        slot="dx:gout",
        valid_from=day_to_iso(15),
        tx_from=day_to_iso(20),
        temporal_rel="RETRACTS",
        authority=AUTHORITY_CLINICIAN,
        csu_id="r-retract",
    )

    # Prior belief before tx=20 still reconstructible at (20, 15)
    b_pre = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="gout",
        t=day_to_iso(20),
        x=day_to_iso(15),
        budget=800,
    )
    assert "r-gout" in b_pre.manifest.included_ids

    # After retraction at (20, 25): neither r-gout nor retraction replaces it as an active dx
    b_post = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="gout",
        t=day_to_iso(20),
        x=day_to_iso(25),
        budget=800,
    )
    assert "r-gout" not in b_post.manifest.included_ids
    assert "r-retract" not in b_post.manifest.included_ids

    # Future-effective order: valid [50, inf), written at tx=10
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="order",
        body="Scheduled switch to maintenance dose Day 50.",
        slot="med:future",
        valid_from=day_to_iso(50),
        tx_from=day_to_iso(10),
        authority=AUTHORITY_CLINICIAN,
        csu_id="ord-future",
    )
    f_early = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="maintenance dose",
        t=day_to_iso(20),
        x=day_to_iso(20),
        budget=800,
    )
    assert "ord-future" not in f_early.manifest.included_ids
    f_active = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="maintenance dose",
        t=day_to_iso(50),
        x=day_to_iso(20),
        budget=800,
    )
    assert "ord-future" in f_active.manifest.included_ids

    # Temporary exception [30, 50)
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="exception",
        body="Temporary bridge therapy exception Days 30 to 50.",
        slot="exc:bridge",
        valid_from=day_to_iso(30),
        valid_to=day_to_iso(50),
        tx_from=day_to_iso(30),
        authority=AUTHORITY_CLINICIAN,
        csu_id="exc-tmp",
    )
    exc_in = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="bridge therapy",
        t=day_to_iso(35),
        x=day_to_iso(35),
        budget=800,
    )
    exc_out = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="bridge therapy",
        t=day_to_iso(50),
        x=day_to_iso(55),
        budget=800,
    )
    assert "exc-tmp" in exc_in.manifest.included_ids
    assert "exc-tmp" not in exc_out.manifest.included_ids
    gw.close()


def test_historical_tombstoned_governor_stub_at_t1_x1() -> None:
    """Reproduce INT-GOV-01 historical failure: deleting governor preserves stub on t=1, x=1."""
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-GOV-T1"
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="condition",
        body="Review guard for initial dose.",
        slot="cond:dose",
        valid_from=day_to_iso(1),
        tx_from=day_to_iso(1),
        authority=AUTHORITY_CLINICIAN,
        csu_id="gov-1",
    )
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="order",
        body="Initial dose aspirin 75 mg daily.",
        slot="med:asa",
        valid_from=day_to_iso(1),
        tx_from=day_to_iso(1),
        authority=AUTHORITY_CLINICIAN,
        edges_in=[("gov-1", "CONDITION_ON")],
        csu_id="ord-1",
    )
    gw.propose_revision(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        supersedes_id="ord-1",
        kind="order",
        body="Updated dose aspirin 150 mg daily.",
        slot="med:asa",
        valid_from=day_to_iso(10),
        tx_from=day_to_iso(12),
        authority=AUTHORITY_CLINICIAN,
        csu_id="ord-2",
    )
    gw.request_delete(
        agent="clin",
        role_name="clinician",
        purpose="deletion",
        patient_id=pid,
        target_csu_id="gov-1",
        reason="Patient requested removal of review guard",
        tx_now=day_to_iso(20),
    )

    ctx_hist = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="aspirin dose",
        t=day_to_iso(1),
        x=day_to_iso(1),
        budget=800,
    )
    assert "ord-1" in ctx_hist.manifest.included_ids
    assert "NEEDS_REVIEW" in ctx_hist.text or "GOVERNANCE_REDACTED" in ctx_hist.text
    assert any(s.governor_id == "gov-1" and s.governored_id == "ord-1" for s in ctx_hist.manifest.stubs)
    assert verify_closure(gw.store.conn, gw.policy, ctx_hist.manifest).passed
    gw.close()


def test_differential_reference_oracle_equivalence() -> None:
    """Differential check comparing true_at, believed_at(t, x), and assemble against a pure-Python slice oracle."""
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-ORACLE"

    # Independent pure-Python oracle tracking (csu_id, lineage, v_from, v_to, x_from, x_to)
    oracle_slices: list[dict[str, object]] = []

    def _oracle_add(cid: str, lin: str, vf: int, vt: int | None, xf: int) -> None:
        oracle_slices.append({"cid": cid, "lin": lin, "vf": vf, "vt": vt, "xf": xf, "xt": None})

    def _oracle_revise(
        old_lin: str, new_cid: str | None, r_vf: int, r_vt: int | None, r_xf: int, retract: bool = False
    ) -> None:
        for s in list(oracle_slices):
            if s["lin"] != old_lin or s["xt"] is not None:
                continue
            svf, svt = int(s["vf"]), s["vt"]
            overlaps = (svt is None or r_vf < svt) and (r_vt is None or svf < r_vt)
            if not overlaps:
                continue
            s["xt"] = r_xf
            if svf < r_vf:
                _oracle_add(str(s["cid"]), old_lin, svf, r_vf, r_xf)
            if r_vt is not None and (svt is None or r_vt < svt):
                _oracle_add(str(s["cid"]), old_lin, r_vt, svt, r_xf)
        if not retract and new_cid is not None:
            _oracle_add(new_cid, old_lin, r_vf, r_vt, r_xf)

    def _oracle_query(t_day: int, x_day: int) -> set[str]:
        out: set[str] = set()
        for s in oracle_slices:
            vf, vt = int(s["vf"]), s["vt"]
            xf, xt = int(s["xf"]), s["xt"]
            if vf <= t_day and (vt is None or t_day < vt) and xf <= x_day and (xt is None or x_day < xt):
                out.add(str(s["cid"]))
        return out

    # Event timeline: two lineages interacting over 100 days
    gw.observe(
        agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid,
        kind="medication", body="Regimen beta: drugB 10 mg daily", slot="med:drugB",
        valid_from=day_to_iso(1), tx_from=day_to_iso(1), authority=AUTHORITY_CLINICIAN, csu_id="b1",
    )
    _oracle_add("b1", "b1", 1, None, 1)

    gw.propose_revision(
        agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid,
        supersedes_id="b1", kind="medication", body="Regimen beta: drugB 20 mg daily",
        slot="med:drugB", valid_from=day_to_iso(40), tx_from=day_to_iso(50),
        authority=AUTHORITY_CLINICIAN, csu_id="b2",
    )
    _oracle_revise("b1", "b2", 40, None, 50)

    gw.propose_revision(
        agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid,
        supersedes_id="b2", kind="medication", body="Regimen beta: drugB 15 mg partial correction",
        slot="med:drugB", valid_from=day_to_iso(20), valid_to=day_to_iso(60), tx_from=day_to_iso(70),
        authority=AUTHORITY_CLINICIAN, csu_id="b3",
    )
    _oracle_revise("b1", "b3", 20, 60, 70)

    gw.observe(
        agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid,
        kind="condition", body="Regimen beta allergy watch on rash.", slot="cond:rash",
        valid_from=day_to_iso(5), tx_from=day_to_iso(5), authority=AUTHORITY_CLINICIAN, csu_id="c1",
    )
    _oracle_add("c1", "c1", 5, None, 5)

    gw.propose_revision(
        agent="clin", role_name="clinician", purpose="care_planning", patient_id=pid,
        supersedes_id="c1", kind="condition", body="Rash alert retracted after allergy test.",
        slot="cond:rash", valid_from=day_to_iso(30), tx_from=day_to_iso(80),
        temporal_rel="RETRACTS", authority=AUTHORITY_CLINICIAN, csu_id="c1-ret",
    )
    _oracle_revise("c1", None, 30, None, 80, retract=True)

    # Probe full grid across (t, x)
    for t_day in (2, 15, 25, 45, 65):
        for x_day in (10, 55, 75, 90):
            expected = _oracle_query(t_day, x_day)
            t_iso, x_iso = day_to_iso(t_day), day_to_iso(x_day)

            bel_got = {
                r["csu_id"]
                for r in gw.believed_at(
                    agent="ds", role_name="decision_support", purpose="care_planning",
                    patient_id=pid, tau=x_iso, t=t_iso,
                )
            }
            tru_got = {
                r["csu_id"]
                for r in gw.true_at(
                    agent="ds", role_name="decision_support", purpose="care_planning",
                    patient_id=pid, t=t_iso, now_tx=x_iso,
                )
            }
            asm_got = set(
                gw.assemble(
                    agent="ds", role_name="decision_support", purpose="care_planning",
                    patient_id=pid, query="Regimen beta", t=t_iso, x=x_iso, budget=4000,
                ).manifest.included_ids
            )
            assert bel_got == expected, f"believed_at mismatch ({t_day},{x_day}): {bel_got} vs {expected}"
            assert tru_got == expected, f"true_at mismatch ({t_day},{x_day}): {tru_got} vs {expected}"
            assert asm_got == expected, f"assemble mismatch ({t_day},{x_day}): {asm_got} vs {expected}"
    gw.close()
