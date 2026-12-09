"""Policy-filtered SQLite FTS5 BM25 search over valid CSUs."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from ..policy import PolicyEngine

_TERM_RE = re.compile(r"[A-Za-z0-9_]+")
_RESERVED = frozenset({"and", "or", "not", "near"})


def _build_fts_query(query: str) -> str:
    terms: list[str] = []
    seen: set[str] = set()
    for raw in _TERM_RE.findall(query):
        low = raw.lower()
        if len(low) <= 1 and not low.isdigit():
            continue
        if low in _RESERVED or low in seen:
            continue
        seen.add(low)
        terms.append(f'"{low}"')
    return " OR ".join(terms)


def fts_search(
    db: sqlite3.Connection,
    policy: PolicyEngine,
    *,
    role_name: str,
    purpose: str,
    patient_id: str,
    query: str,
    t: str,
    x: str,
    k: int = 40,
) -> list[tuple[str, float]]:
    """Run policy-filtered BM25 search over FTS5; forbidden rows never leave SQLite."""
    fts_q = _build_fts_query(query)
    if not fts_q:
        return []

    consents = policy.active_consents(db, patient_id)
    where_sql, params = policy.compile_sql_filter(
        role_name, purpose, patient_id, consents, x, table_alias="c"
    )
    sql = (
        f"SELECT c.csu_id, (-bm25(csu_fts)) AS score "
        f"FROM csu_fts f "
        f"JOIN csu c ON c.csu_id = f.csu_id "
        f"WHERE csu_fts MATCH ? AND {where_sql} "
        f"AND c.state != 'tombstoned' "
        f"AND c.valid_from <= ? AND (c.valid_to IS NULL OR ? < c.valid_to) "
        f"AND c.tx_from <= ? AND (c.tx_to IS NULL OR ? < c.tx_to) "
        f"ORDER BY score DESC LIMIT ?"
    )
    rows = db.execute(
        sql, (fts_q,) + tuple(params) + (t, t, x, x, int(k))
    ).fetchall()
    return [(r["csu_id"], float(r["score"])) for r in rows]
