"""SQLite storage engine, FTS5 tables, derived lineage index, and separate AES-GCM KeyStore."""

from __future__ import annotations

import base64
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import threading
from typing import Any, Iterator
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def canonical_json(obj: Any) -> str:
    """Serialize an object deterministically for hashing and encryption."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class KeyStore:
    """Per-CSU symmetric encryption & HMAC keys kept separate from the SQLite database."""

    def __init__(self, key_path: Path | str | None = None):
        self.path = Path(key_path) if key_path is not None else None
        self._keys: dict[str, bytes] = {}
        self.reload()

    def reload(self) -> None:
        if self.path is not None:
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                raw = {}
            self._keys = {k: base64.b64decode(v) for k, v in raw.items()}

    def _flush(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        serialized = {
            k: base64.b64encode(v).decode("ascii") for k, v in sorted(self._keys.items())
        }
        tmp = self.path.with_name(f".{self.path.name}.{uuid.uuid4().hex[:8]}.tmp")
        try:
            tmp.write_text(json.dumps(serialized, sort_keys=True), encoding="utf-8")
            tmp.replace(self.path)
        finally:
            tmp.unlink(missing_ok=True)

    def create_key(self) -> tuple[str, bytes]:
        """Provision a fresh 256-bit key and persist it outside SQLite."""
        key_id = f"key-{uuid.uuid4().hex[:16]}"
        key = os.urandom(32)
        self._keys[key_id] = key
        try:
            self._flush()
        except BaseException:
            del self._keys[key_id]
            raise
        return key_id, key

    def has_key(self, key_id: str | None) -> bool:
        if key_id and key_id not in self._keys:
            self.reload()
        return bool(key_id and key_id in self._keys)

    def encrypt_payload(
        self, key_id: str, key: bytes, csu_id: str, payload: dict[str, Any]
    ) -> tuple[bytes, str]:
        """Encrypt payload with AES-256-GCM (AAD=csu_id) and compute keyed text_hmac."""
        nonce = os.urandom(12)
        raw = canonical_json(payload).encode("utf-8")
        ct = AESGCM(key).encrypt(nonce, raw, csu_id.encode("utf-8"))
        blob = nonce + ct
        body_text = str(payload.get("body", ""))
        mac = hmac.new(key, body_text.encode("utf-8"), hashlib.sha256).hexdigest()
        return blob, mac

    def decrypt_payload(
        self, key_id: str | None, csu_id: str, blob: bytes | None
    ) -> dict[str, Any] | None:
        """Decrypt payload_enc if key intact and tag valid; fail closed on tamper or shred."""
        if not key_id or not blob or len(blob) <= 12 or not self.has_key(key_id):
            return None
        key = self._keys[key_id]
        nonce, ct = blob[:12], blob[12:]
        try:
            raw = AESGCM(key).decrypt(nonce, ct, csu_id.encode("utf-8"))
            return json.loads(raw.decode("utf-8"))
        except (InvalidTag, ValueError, json.JSONDecodeError):
            return None

    def verify_tag_and_hmac(
        self, key_id: str | None, csu_id: str, blob: bytes | None, expected_hmac: str | None
    ) -> bool:
        """Strictly verify AES-256-GCM tag and keyed text HMAC without throwing on corruption."""
        payload = self.decrypt_payload(key_id, csu_id, blob)
        if payload is None or not key_id or key_id not in self._keys:
            return False
        if expected_hmac:
            key = self._keys[key_id]
            body_text = str(payload.get("body", ""))
            mac = hmac.new(key, body_text.encode("utf-8"), hashlib.sha256).hexdigest()
            return hmac.compare_digest(mac, expected_hmac)
        return True

    def destroy_key(self, key_id: str | None) -> bool:
        """Crypto-shred a CSU by permanently destroying its encryption & HMAC key."""
        if not key_id or key_id not in self._keys:
            return False
        del self._keys[key_id]
        self._flush()
        return True

    def key_ids(self) -> set[str]:
        return set(self._keys.keys())


class MemoryStore:
    """Thread-safe/transaction-safe SQLite store paired with an external KeyStore."""

    def __init__(
        self,
        db_path: Path | str = ":memory:",
        key_path: Path | str | None = None,
    ):
        self.db_path_str = str(db_path)
        self.is_memory = self.db_path_str == ":memory:"
        self.db_path = None if self.is_memory else Path(self.db_path_str)
        if self.db_path is not None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            resolved_key_path = (
                Path(key_path)
                if key_path is not None
                else Path(f"{self.db_path}.keys.json")
            )
        else:
            resolved_key_path = Path(key_path) if key_path is not None else None

        self._lock = threading.RLock()
        self._transaction_keys: list[str] = []
        self.keystore = KeyStore(resolved_key_path)
        self.conn = sqlite3.connect(self.db_path_str, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        if self.db_path is not None:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA busy_timeout=5000")
        self.conn.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
        self._ensure_schema_migrations()
        self.reconcile_tombstoned_keys()
        if self.db_path is not None and key_path is None:
            self._reconcile_unreferenced_keys()

    def _reconcile_unreferenced_keys(self) -> None:
        """Recover the database-owned sidecar after a process exits before commit."""
        with self.transaction() as db:
            self.keystore.reload()
            referenced = {row[0] for row in db.execute("SELECT key_id FROM csu WHERE key_id IS NOT NULL")}
            for key_id in self.keystore.key_ids() - referenced:
                self.keystore.destroy_key(key_id)

    def reconcile_tombstoned_keys(self) -> int:
        """Finish destroying external keys and clearing key_id after a crash mid-erasure."""
        with self.transaction() as db:
            dangling = db.execute(
                "SELECT csu_id, key_id FROM csu WHERE state='tombstoned' AND key_id IS NOT NULL"
            ).fetchall()
            if dangling:
                self.keystore.reload()
            for r in dangling:
                self.keystore.destroy_key(r["key_id"])
                self.purge_derived_for_csu(r["csu_id"])
                db.execute("UPDATE csu SET key_id=NULL WHERE csu_id=?", (r["csu_id"],))
        return len(dangling)

    def verify_csu_integrity(self, row: sqlite3.Row) -> bool:
        """Return True iff non-tombstoned row decrypts cleanly and matches keyed text_hmac."""
        if row["state"] == "tombstoned" or row["payload_enc"] is None:
            return False
        return self.keystore.verify_tag_and_hmac(
            row["key_id"], row["csu_id"], row["payload_enc"], row["text_hmac"]
        )

    def _ensure_schema_migrations(self) -> None:
        """Upgrade pre-existing SQLite databases idempotently without losing records."""
        csu_cols = {
            r["name"] for r in self.conn.execute("PRAGMA table_info(csu)").fetchall()
        }
        for col_name, col_type in (
            ("lineage_id", "TEXT"),
            ("operation_id", "TEXT"),
            ("operation_hash", "TEXT"),
        ):
            if col_name not in csu_cols:
                self.conn.execute(f"ALTER TABLE csu ADD COLUMN {col_name} {col_type}")

        consent_cols = {
            r["name"] for r in self.conn.execute("PRAGMA table_info(consent)").fetchall()
        }
        if "role_names" not in consent_cols:
            self.conn.execute("ALTER TABLE consent ADD COLUMN role_names TEXT")

        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS csu_slice (
              slice_id TEXT PRIMARY KEY,
              csu_id TEXT NOT NULL REFERENCES csu(csu_id),
              patient_id TEXT NOT NULL,
              lineage_id TEXT NOT NULL,
              valid_from TEXT NOT NULL,
              valid_to TEXT,
              tx_from TEXT NOT NULL,
              tx_to TEXT
            );
            CREATE INDEX IF NOT EXISTS csu_slice_lookup
              ON csu_slice(patient_id, tx_from, tx_to, valid_from, valid_to, csu_id);
            CREATE INDEX IF NOT EXISTS csu_slice_csu
              ON csu_slice(csu_id, tx_to);
            """
        )

        # Backfill missing slices for pre-v2 databases cleanly inside one transaction
        missing = self.conn.execute(
            "SELECT c.csu_id, c.patient_id, COALESCE(c.lineage_id, c.csu_id) AS lid, "
            "c.valid_from, c.valid_to, c.tx_from, c.tx_to "
            "FROM csu c WHERE NOT EXISTS (SELECT 1 FROM csu_slice s WHERE s.csu_id = c.csu_id)"
        ).fetchall()
        if missing:
            with self.transaction() as db:
                for r in missing:
                    db.execute(
                        "UPDATE csu SET lineage_id=COALESCE(lineage_id, csu_id) WHERE csu_id=?",
                        (r["csu_id"],),
                    )
                    db.execute(
                        "INSERT INTO csu_slice("
                        "slice_id, csu_id, patient_id, lineage_id, valid_from, valid_to, tx_from, tx_to"
                        ") VALUES (?,?,?,?,?,?,?,?)",
                        (
                            f"slc-{uuid.uuid4().hex[:14]}",
                            r["csu_id"],
                            r["patient_id"],
                            r["lid"],
                            r["valid_from"],
                            r["valid_to"],
                            r["tx_from"],
                            r["tx_to"],
                        ),
                    )

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Serialize SQLite write transactions cleanly across threads with rollback on failure."""
        with self._lock:
            if self.conn.in_transaction:
                yield self.conn
                return
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
                self.conn.commit()
            except BaseException:
                if self.conn.in_transaction:
                    try:
                        for key_id in self._transaction_keys:
                            self.keystore.destroy_key(key_id)
                    finally:
                        self.conn.rollback()
                raise
            finally:
                self._transaction_keys.clear()

    def create_transaction_key(self) -> tuple[str, bytes]:
        if not self.conn.in_transaction:
            raise RuntimeError("CSU keys require a write transaction")
        if not self._transaction_keys:
            self.keystore.reload()
        key_id, key = self.keystore.create_key()
        self._transaction_keys.append(key_id)
        return key_id, key

    def vacuum(self) -> None:
        """Reclaim freed pages so PRAGMA secure_delete leaves no plaintext remnants."""
        with self._lock:
            if not self.conn.in_transaction:
                self.conn.execute("VACUUM")

    def decode_csu(self, row: sqlite3.Row) -> dict[str, Any]:
        """Decode an allowed CSU row into structured payload + metadata."""
        csu_id = row["csu_id"]
        if row["state"] == "tombstoned" or row["payload_enc"] is None:
            return {
                "body": f"[GOVERNANCE_REDACTED: CSU {csu_id} ({row['kind']}) tombstoned]",
                "summary": f"[TOMBSTONED:{row['kind']}:{csu_id}]",
                "tombstoned": True,
            }
        payload = self.keystore.decrypt_payload(
            row["key_id"], csu_id, row["payload_enc"]
        )
        if payload is None:
            return {
                "body": f"[GOVERNANCE_REDACTED: payload unavailable or failed integrity check for {csu_id}]",
                "summary": f"[SHREDDED:{row['kind']}:{csu_id}]",
                "tombstoned": True,
            }
        return payload

    def fts_upsert(self, csu_id: str, body: str) -> None:
        """Maintain FTS5 text index entry for an active non-tombstoned CSU."""
        self.conn.execute("DELETE FROM csu_fts WHERE csu_id=?", (csu_id,))
        if body:
            self.conn.execute(
                "INSERT INTO csu_fts(csu_id, body) VALUES (?, ?)", (csu_id, body)
            )

    def fts_delete(self, csu_id: str) -> int:
        cur = self.conn.execute("DELETE FROM csu_fts WHERE csu_id=?", (csu_id,))
        if cur.rowcount > 0:
            self.conn.execute("INSERT INTO csu_fts(csu_fts) VALUES('rebuild')")
        return cur.rowcount

    def record_summary_artifact(
        self,
        artifact_id: str,
        patient_id: str,
        derived_from: list[str],
        text: str,
        created_tx: str,
    ) -> None:
        """Register a generated summary with full source lineage."""
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        with self.transaction() as db:
            db.execute(
                "INSERT OR REPLACE INTO derived_index("
                "artifact_id, artifact_type, patient_id, derived_from, content_hash, text, vector, created_tx"
                ") VALUES (?,?,?,?,?,?,NULL,?)",
                (
                    artifact_id,
                    "summary",
                    patient_id,
                    canonical_json(sorted(set(derived_from))),
                    content_hash,
                    text,
                    created_tx,
                ),
            )

    def purge_derived_for_csu(self, csu_id: str) -> tuple[int, int, int]:
        """Remove FTS, embeddings, and derived summaries tracing back to csu_id."""
        fts_deleted = self.fts_delete(csu_id)
        emb_deleted = 0
        sum_deleted = 0
        rows = self.conn.execute(
            "SELECT artifact_id, artifact_type, derived_from FROM derived_index"
        ).fetchall()
        for r in rows:
            lineage = json.loads(r["derived_from"])
            if csu_id in lineage:
                self.conn.execute(
                    "DELETE FROM derived_index WHERE artifact_id=?",
                    (r["artifact_id"],),
                )
                if r["artifact_type"] == "embedding":
                    emb_deleted += 1
                else:
                    sum_deleted += 1
        return fts_deleted, emb_deleted, sum_deleted

    def scan_residual_text(self, needle: str) -> int:
        """Scan DB pages (when file-backed), FTS, derived artifacts, and audit for needle."""
        if not needle:
            return 0
        hits = 0
        lowered = needle.lower()

        for r in self.conn.execute("SELECT csu_id, body FROM csu_fts").fetchall():
            if lowered in (r["body"] or "").lower():
                hits += 1
        for r in self.conn.execute(
            "SELECT artifact_id, text FROM derived_index WHERE text IS NOT NULL"
        ).fetchall():
            if lowered in (r["text"] or "").lower():
                hits += 1
        for r in self.conn.execute("SELECT body FROM audit").fetchall():
            if lowered in (r["body"] or "").lower():
                hits += 1

        if self.db_path is not None and self.db_path.exists():
            raw = self.db_path.read_bytes()
            needle_b = lowered.encode("utf-8")
            hits += raw.lower().count(needle_b)
        if self.keystore.path is not None and self.keystore.path.exists():
            kraw = self.keystore.path.read_text(encoding="utf-8").lower()
            hits += kraw.count(lowered)
        return hits
