from carememory.gateway import MemoryGateway
from carememory.models import count_tokens, day_to_iso, split_text_windows


def test_prose_windows_preserve_original_text_and_token_bounds():
    text = "  " + ("Repeated phrase, with punctuation! " * 400) + "\n Last line."
    chunks = split_text_windows(text)
    assert "".join(chunks) == text
    assert all(0 < count_tokens(chunk) <= 240 for chunk in chunks)


def test_slot_support_requires_authorized_explicit_value():
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    args = dict(agent="c", role_name="clinician", patient_id="p", purpose="care_planning")
    ts = day_to_iso(1)
    try:
        observed = gw.observe(**args, kind="medication", body="Example regimen 5 mg daily",
                              valid_from=ts, tx_from=ts, slot="med:example:dose",
                              payload_extra={"normalized_value": "5mg_daily"})
        packet = gw.assemble(**args, t=ts, x=ts, query="Example regimen")
        partial = packet.assess_slot_values(["med:example:dose", "med:other:dose"])
        assert partial["status"] == "partial"
        assert partial["supported"]["med:example:dose"]["evidence_ids"] == [observed["csu_id"]]
        assert packet.assess_slot_values(["med:other:dose"])["status"] == "unknown"
    finally:
        gw.close()


def test_superseded_condition_is_not_a_semantic_only_seed(monkeypatch):
    gw = MemoryGateway(":memory:", embed_backend="hashed")
    args = dict(agent="c", role_name="clinician", patient_id="p", purpose="care_planning")
    old, new = day_to_iso(1), day_to_iso(2)
    try:
        for cid, body, ts in [("old-rule", "Review pending", old), ("new-rule", "Review complete", new)]:
            gw.observe(**args, csu_id=cid, kind="condition", body=body, valid_from=ts, tx_from=ts)
        gw.observe(**args, csu_id="old-plan", kind="order", body="Service follow-up",
                   valid_from=old, tx_from=old, edges_in=[("old-rule", "CONDITION_ON")])
        gw.propose_revision(**args, csu_id="new-plan", supersedes_id="old-plan", kind="order",
                            body="Service follow-up", valid_from=new, tx_from=new,
                            edges_in=[("new-rule", "CONDITION_ON")])
        monkeypatch.setattr(gw.embedder, "search", lambda *a, **kw: [("old-rule", 0.9)])
        ctx = gw.assemble(**args, t=new, x=new, query="Service follow-up")
        assert set(ctx.manifest.included_ids) == {"new-plan", "new-rule"}
        explicit = gw.assemble(**args, t=new, x=new, query="pending")
        assert "old-rule" in explicit.manifest.included_ids
        historical = gw.assemble(**args, t=old, x=old, query="Service follow-up")
        assert {"old-plan", "old-rule"} <= set(historical.manifest.included_ids)
    finally:
        gw.close()


def test_public_controls_keep_parity_rows_and_use_same_scorer():
    from carememory.eval.orig_benches import _eval_public_worker_batch

    items = [("demo", "demo", "group", [("doc", "Orchard pear harvest.")],
              [("q", "answerable", "pear harvest", {"doc"}, [], None)], [256])]
    legacy = _eval_public_worker_batch((items, {}, False))
    combined = _eval_public_worker_batch((items, {}, True))
    assert [r["method"] for r in combined] == [
        "carememory", "BM25_uncapped_matched", "B5_hybrid_matched",
    ]
    comparable = lambda r: {k: v for k, v in r.items() if k != "latency_ms"}
    assert comparable(legacy[0]) == comparable(combined[0])
    assert all(r["success"] == 1 for r in combined)


def test_extractive_reader_rejects_invented_citations_and_keeps_valid_excerpt():
    from carememory.reader import answer_from_packet

    gw = MemoryGateway(":memory:", embed_backend="hashed")
    args = dict(agent="c", role_name="clinician", patient_id="p", purpose="care_planning")
    ts = day_to_iso(1)
    try:
        gw.observe(**args, csu_id="record", kind="observation",
                   body="Maple Transit confirmed pickup. The phone number was not recorded.",
                   valid_from=ts, tx_from=ts)
        packet = gw.assemble(**args, t=ts, x=ts, query="pickup")
        response = answer_from_packet(
            packet, ["Who confirmed pickup?", "What is the driver's number?"],
            lambda _: '[{"kind":"answer","evidence_id":"record","excerpt":"Maple Transit"},'
                      '{"kind":"answer","evidence_id":"record","excerpt":"555-0100"}]',
        )
        assert response.status == "partial"
        assert response.invalid_response
        assert response.excerpts[0].excerpt == "Maple Transit"
        assert response.excerpts[1] is None
        response = answer_from_packet(
            packet, ["What is the phone number?", "Was the phone number recorded?"],
            lambda _: '[{"kind":"missing","evidence_id":"record","excerpt":"The phone number was not recorded."},'
                      '{"kind":"answer","evidence_id":"record","excerpt":"The phone number was not recorded."}]',
            classify_absence=True,
        )
        assert response.status == "partial"
        assert not response.invalid_response
        assert response.excerpts[0] is None
        assert response.absence_evidence[0] == response.excerpts[1]
    finally:
        gw.close()
