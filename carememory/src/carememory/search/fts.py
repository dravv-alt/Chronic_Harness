"""Policy-filtered SQLite FTS5 BM25 search over valid CSUs."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from ..policy import PolicyEngine
from ..revision import temporal_slice_exists_sql

_TERM_RE = re.compile(r"[A-Za-z0-9_]+")
_KEEP_SHORT: frozenset[str] = frozenset(
    {"k", "p", "v", "c", "g", "mg", "ml", "dl", "bp", "hr", "rr", "o2", "cr", "na", "ca", "hb", "iv", "po", "qd"}
)
_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "am",
        "do", "does", "did", "has", "have", "had",
        "what", "when", "where", "who", "whom", "which", "why", "how",
        "in", "on", "at", "to", "for", "of", "by", "from", "with", "about", "as", "into",
        "that", "this", "these", "those", "it", "its", "he", "she", "they", "we", "you", "i",
        "my", "your", "his", "her", "their", "our",
        "and", "or", "but", "if", "so", "than",
        "can", "could", "should", "would", "may", "might", "will", "shall",
        "please", "tell", "me", "up",
    }
)


def extract_content_terms(text: str) -> list[str]:
    """Extract normalized non-stopword terms while keeping negations, digits, and short clinical tokens."""
    filtered: list[str] = []
    unfiltered: list[str] = []
    seen_f: set[str] = set()
    seen_u: set[str] = set()
    for raw in _TERM_RE.findall(text):
        low = raw.lower()
        if len(low) <= 1 and not low.isdigit() and low not in _KEEP_SHORT:
            continue
        if low not in seen_u:
            seen_u.add(low)
            unfiltered.append(low)
        if low in _STOPWORDS:
            continue
        if low not in seen_f:
            seen_f.add(low)
            filtered.append(low)
    return filtered if filtered else unfiltered


def _build_fts_query(query: str) -> str:
    terms = [f'"{tok}"' for tok in extract_content_terms(query)]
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
        f"AND {temporal_slice_exists_sql('c')} "
        f"ORDER BY score DESC LIMIT ?"
    )
    rows = db.execute(
        sql, (fts_q,) + tuple(params) + (t, t, x, x, int(k))
    ).fetchall()
    return [(r["csu_id"], float(r["score"])) for r in rows]
