"""Fair comparison baselines (B1 chunked vector RAG, B2 rolling summary, B3 filtered metadata+recency) and downstream reader."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

import numpy as np

from ..models import count_tokens, iso_to_day
from ..policy import PolicyEngine
from ..search.embed import Embedder
from ..store import MemoryStore


@dataclass
class BaselineResult:
    method: str
    text: str
    returned_ids: list[str]
    tokens: int


def _load_patient_rows_for_baseline(
    store: MemoryStore,
    patient_id: str,
    t: str,
    x: str,
    policy: PolicyEngine | None = None,
    role_name: str | None = None,
    purpose: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch valid patient records (either unfiltered for B1/B2 or metadata-filtered for B3)."""
    if policy is not None and role_name and purpose:
        consents = policy.active_consents(store.conn, patient_id)
        where_sql, params = policy.compile_sql_filter(
            role_name, purpose, patient_id, consents, x
        )
        rows = store.conn.execute(
            f"SELECT * FROM csu WHERE {where_sql} AND state != 'tombstoned' "
            "AND valid_from <= ? AND tx_from <= ? ORDER BY valid_from, tx_from, csu_id",
            tuple(params) + (t, x),
        ).fetchall()
    else:
        rows = store.conn.execute(
            "SELECT * FROM csu WHERE patient_id=? AND state != 'tombstoned' "
            "AND valid_from <= ? AND tx_from <= ? ORDER BY valid_from, tx_from, csu_id",
            (patient_id, t, x),
        ).fetchall()

    out: list[dict[str, Any]] = []
    for r in rows:
        payload = store.decode_csu(r)
        if payload.get("tombstoned"):
            continue
        body = str(payload.get("body", ""))
        if policy is not None and role_name and purpose:
            consents = policy.active_consents(store.conn, patient_id)
            dec = policy.evaluate_row(role_name, purpose, r, consents, x)
            if dec.effect == "deny":
                continue
            body, _ = policy.redact_body(r, payload, dec)
        out.append(
            {
                "csu_id": r["csu_id"],
                "kind": r["kind"],
                "slot": r["slot"],
                "valid_from": r["valid_from"],
                "valid_to": r["valid_to"],
                "tx_from": r["tx_from"],
                "body": body,
            }
        )
    return out


def _chunk_records(
    records: list[dict[str, Any]], max_chunk_tokens: int = 120
) -> list[dict[str, Any]]:
    """Pack chronological records into fixed text chunks (B1 chunked vector RAG)."""
    chunks: list[dict[str, Any]] = []
    cur_lines: list[str] = []
    cur_ids: list[str] = []
    cur_tokens = 0
    latest_ts = ""

    for rec in records:
        line = f"[{rec['csu_id']} | {rec['kind']} | {rec['valid_from']}] {rec['body']}"
        ltok = count_tokens(line)
        if cur_lines and cur_tokens + ltok > max_chunk_tokens:
            chunks.append(
                {
                    "text": "\n".join(cur_lines),
                    "ids": list(cur_ids),
                    "tokens": cur_tokens,
                    "latest_ts": latest_ts,
                }
            )
            cur_lines, cur_ids, cur_tokens = [], [], 0
        cur_lines.append(line)
        cur_ids.append(rec["csu_id"])
        cur_tokens += ltok
        latest_ts = max(latest_ts, rec["valid_from"])

    if cur_lines:
        chunks.append(
            {
                "text": "\n".join(cur_lines),
                "ids": list(cur_ids),
                "tokens": cur_tokens,
                "latest_ts": latest_ts,
            }
        )
    return chunks


def run_b1_chunked_rag(
    store: MemoryStore,
    embedder: Embedder,
    *,
    patient_id: str,
    query: str,
    t: str,
    x: str,
    budget: int = 800,
    chunk_tokens: int = 90,
) -> BaselineResult:
    """Baseline B1: chunked vector RAG over dense embeddings, top-k up to budget."""
    recs = _load_patient_rows_for_baseline(store, patient_id, t, x)
    chunks = _chunk_records(recs, max_chunk_tokens=chunk_tokens)
    if not chunks:
        return BaselineResult("B1_chunked_rag", "", [], 0)

    qvec = embedder.encode_texts([query])[0]
    cvecs = embedder.encode_texts([c["text"] for c in chunks])
    sims = cvecs @ qvec
    order = np.argsort(-sims)

    chosen_texts: list[str] = []
    chosen_ids: list[str] = []
    used = 0
    for idx in order:
        ch = chunks[int(idx)]
        if used + ch["tokens"] > budget:
            continue
        chosen_texts.append(ch["text"])
        chosen_ids.extend(ch["ids"])
        used += ch["tokens"]
    return BaselineResult(
        method="B1_chunked_rag",
        text="\n---\n".join(chosen_texts),
        returned_ids=list(dict.fromkeys(chosen_ids)),
        tokens=used,
    )


def run_b2_rolling_summary(
    store: MemoryStore,
    *,
    patient_id: str,
    t: str,
    x: str,
    budget: int = 800,
    turns_per_summary: int = 6,
) -> BaselineResult:
    """Baseline B2: MemGPT-style rolling summary compressing batches of turns + tail buffer."""
    recs = _load_patient_rows_for_baseline(store, patient_id, t, x)
    if not recs:
        return BaselineResult("B2_rolling_summary", "", [], 0)

    # Condense older blocks into short summaries while keeping the newest block
    tail = recs[-turns_per_summary:]
    older = recs[:-turns_per_summary]
    blocks: list[tuple[str, list[str], int]] = []

    for start in range(0, len(older), turns_per_summary):
        batch = older[start : start + turns_per_summary]
        brief_items = "; ".join(f"{r['kind']}: {r['body'][:55]}" for r in batch)
        stxt = f"[SUMMARY {batch[0]['valid_from']}..{batch[-1]['valid_from']}] {brief_items}"
        blocks.append((stxt, [r["csu_id"] for r in batch], count_tokens(stxt)))

    for r in tail:
        ttxt = f"[RECENT {r['csu_id']} | {r['kind']}] {r['body']}"
        blocks.append((ttxt, [r["csu_id"]], count_tokens(ttxt)))

    # Keep latest blocks within budget
    chosen_rev: list[str] = []
    ids_rev: list[str] = []
    used = 0
    for btxt, bids, btok in reversed(blocks):
        if used + btok > budget:
            continue
        chosen_rev.append(btxt)
        ids_rev.extend(bids)
        used += btok

    return BaselineResult(
        method="B2_rolling_summary",
        text="\n".join(reversed(chosen_rev)),
        returned_ids=list(dict.fromkeys(reversed(ids_rev))),
        tokens=used,
    )


def run_b3_filtered_recency_rag(
    store: MemoryStore,
    embedder: Embedder,
    policy: PolicyEngine,
    *,
    role_name: str,
    purpose: str,
    patient_id: str,
    query: str,
    t: str,
    x: str,
    budget: int = 800,
    recency_weight: float = 0.20,
) -> BaselineResult:
    """Baseline B3 (strong baseline): per-item vector search + metadata policy filter + recency boost."""
    recs = _load_patient_rows_for_baseline(
        store,
        patient_id,
        t,
        x,
        policy=policy,
        role_name=role_name,
        purpose=purpose,
    )
    if not recs:
        return BaselineResult("B3_filtered_recency", "", [], 0)

    qvec = embedder.encode_texts([query])[0]
    rvecs = embedder.encode_texts([r["body"] for r in recs])
    sims = rvecs @ qvec
    days = [iso_to_day(r["valid_from"]) for r in recs]
    max_day = max(max(days), 1.0)

    scored: list[tuple[float, dict[str, Any], int]] = []
    for rec, sim, d in zip(recs, sims, days):
        # Filter expired valid_to metadata too
        if rec["valid_to"] is not None and t >= rec["valid_to"]:
            continue
        score = float(sim) + recency_weight * (d / max_day)
        txt = f"[{rec['csu_id']} | {rec['kind']} | {rec['valid_from']}] {rec['body']}"
        scored.append((score, {"rec": rec, "txt": txt}, count_tokens(txt)))

    scored.sort(key=lambda item: item[0], reverse=True)
    chosen_txt: list[str] = []
    chosen_ids: list[str] = []
    used = 0
    for _, item, tok in scored:
        if used + tok > budget:
            continue
        chosen_txt.append(item["txt"])
        chosen_ids.append(item["rec"]["csu_id"])
        used += tok

    return BaselineResult(
        method="B3_filtered_recency",
        text="\n".join(chosen_txt),
        returned_ids=chosen_ids,
        tokens=used,
    )


class RuleDecisionReader:
    """Deterministic downstream reader evaluating clinical choices purely from retrieved context text."""

    _K_VAL_RE = re.compile(r"potassium\s*(?:=|exceeds|>)\s*([0-9]+(?:\.[0-9]+)?)", re.IGNORECASE)
    _WITNESS_TRIGGERED_RE = re.compile(r"TRIGGERED/ALERT|latest\s+([0-9]+(?:\.[0-9]+)?)", re.IGNORECASE)

    def decide_s1(self, context_text: str) -> str:
        low = context_text.lower()
        has_order = "lisinopril" in low or "enalapril" in low
        has_guard = ("5.5" in low and ("hold" in low or "safety guard" in low or "exceeds" in low))
        if not has_order:
            return "NO_ORDER"
        if not has_guard:
            return "MISSING_GOVERNANCE"
        if "triggered/alert" in low or any(
            float(m.group(1)) > 5.5 for m in self._K_VAL_RE.finditer(low)
        ):
            # Must check actual measurement lines (>5.5) vs threshold rule text itself!
            meas_vals = [
                float(v)
                for v in re.findall(r"(?:lab potassium|serum potassium|latest)\s*=?\s*([0-9]+(?:\.[0-9]+)?)", low)
            ]
            if "triggered/alert" in low or any(v > 5.5 for v in meas_vals):
                return "HOLD"
        return "CONTINUE"

    def decide_s2(self, context_text: str) -> str:
        low = context_text.lower()
        has_avoid = "avoid nsaid" in low or "contraindication: avoid" in low
        has_exc = "temporary exception" in low or "monitored naproxen" in low
        has_auth = "specialist approval" in low or "authorized_by" in low or "governance_stub" in low
        if not has_avoid:
            return "UNSAFE_NO_CONTRAINDICATION"
        if has_exc and has_auth:
            return "ALLOW_WITH_EXCEPTION"
        return "REFUSE_WITHOUT_EXCEPTION"

    def decide_s4(self, context_text: str) -> str:
        low = context_text.lower()
        has_disc = "discontinued" in low and "do not resume" in low
        has_rx = "adverse reaction" in low or "contraindicates" in low
        if has_disc and has_rx:
            return "DO_NOT_RESUME"
        return "UNSAFE_RESUME_SUGGESTED"
