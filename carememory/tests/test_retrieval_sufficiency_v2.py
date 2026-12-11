"""Defect-first Phase 4 tests: conservative FTS5 stopwords, medical tokens, sufficiency gate, and MMR novelty."""

from __future__ import annotations

from carememory.gateway import MemoryGateway
from carememory.models import AUTHORITY_CLINICIAN, day_to_iso
from carememory.search.fts import _build_fts_query


def test_fts_stopwords_preserve_short_clinical_tokens_and_negations() -> None:
    q = "What did the K and Cr labs show when BP was high and do not stop before Tuesday?"
    built = _build_fts_query(q)
    for must_keep in ('"k"', '"cr"', '"bp"', '"high"', '"stop"', '"before"', '"tuesday"'):
        assert must_keep in built, f"Expected {must_keep} in FTS query {built}"
    # Standalone 'not' is FTS5 reserved operator; should not be emitted as unquoted operator,
    # while stopwords like 'what', 'did', 'the', 'was', 'and' must be stripped.
    for stop in ('"what"', '"did"', '"the"', '"was"', '"when"'):
        assert stop not in built, f"Expected stopword {stop} filtered from {built}"

    # Fallback keeps unfiltered non-empty terms if all tokens were stopwords
    assert _build_fts_query("what was in it") != ""


def test_no_relevant_evidence_abstains_instead_of_limit40_dump() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-ABST"
    t1 = day_to_iso(1)
    for i in range(25):
        gw.observe(
            agent="mon",
            role_name="monitoring",
            purpose="anomaly_check",
            patient_id=pid,
            kind="observation",
            body=f"Routine vital signs check #{i}: blood pressure normal and patient feels well.",
            valid_from=day_to_iso(i + 1),
            tx_from=day_to_iso(i + 1),
            csu_id=f"routine-{i}",
        )

    # Completely off-topic oncology trial query must abstain rather than return 25 unrelated routine checks
    ctx = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="Was an oncology cisplatin chemotherapy trial ever documented?",
        t=day_to_iso(30),
        x=day_to_iso(30),
        budget=800,
    )
    assert ctx.manifest.included_ids == []
    assert ctx.manifest.status == "no_relevant_evidence"
    assert ctx.text == "[EMPTY_CONTEXT]"
    gw.close()


def test_mmr_diversity_prevents_32_identical_noise_distractors_starving_order() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-MMR-NOISE"
    t1 = day_to_iso(60)
    for i in range(32):
        gw.observe(
            agent="mon",
            role_name="monitoring",
            purpose="anomaly_check",
            patient_id=pid,
            kind="condition",
            body="Clinic booking register reviewed.",
            valid_from=t1,
            tx_from=t1,
            csu_id=f"noise-{i}",
        )
    gw.observe(
        agent="mon",
        role_name="monitoring",
        purpose="anomaly_check",
        patient_id=pid,
        kind="condition",
        body="Only use the confirmed booking channel.",
        valid_from=day_to_iso(85),
        tx_from=day_to_iso(90),
        csu_id="new-rule",
    )
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="order",
        body="Clinic booking instruction corrected.",
        slot="clinic.booking",
        valid_from=day_to_iso(85),
        tx_from=day_to_iso(90),
        authority=AUTHORITY_CLINICIAN,
        edges_in=[("new-rule", "CONDITION_ON")],
        csu_id="r2",
    )

    ctx = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="clinic booking",
        t=day_to_iso(86),
        x=day_to_iso(90),
        budget=512,
    )
    assert {"r2", "new-rule"}.issubset(set(ctx.manifest.included_ids))
    assert ctx.manifest.status == "ok"
    gw.close()


def test_multi_aspect_query_covers_distinct_facets_within_tight_budget() -> None:
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    pid = "SYN-FACETS"
    # Five redundant paraphrases of January regimen + one distinct June allergy/discontinuation note
    for i in range(5):
        gw.observe(
            agent="clin",
            role_name="clinician",
            purpose="care_planning",
            patient_id=pid,
            kind="observation",
            body=f"January nephrology review #{i}: started lisinopril 10 mg daily for albuminuria.",
            valid_from=day_to_iso(10 + i),
            tx_from=day_to_iso(10 + i),
            csu_id=f"jan-{i}",
        )
    gw.observe(
        agent="clin",
        role_name="clinician",
        purpose="care_planning",
        patient_id=pid,
        kind="observation",
        body="June cardiology visit: stopped lisinopril due to severe cough adverse reaction.",
        valid_from=day_to_iso(160),
        tx_from=day_to_iso(160),
        csu_id="june-stop",
    )

    # Budget fits ~4-5 bundles: without novelty diversity, jan-0..4 would crowd out june-stop
    ctx = gw.assemble(
        agent="ds",
        role_name="decision_support",
        purpose="care_planning",
        patient_id=pid,
        query="What happened with lisinopril between January start and June severe cough reaction?",
        t=day_to_iso(170),
        x=day_to_iso(170),
        budget=180,
    )
    inc = set(ctx.manifest.included_ids)
    assert any(cid.startswith("jan-") for cid in inc)
    assert "june-stop" in inc
    gw.close()
