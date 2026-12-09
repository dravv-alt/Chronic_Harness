"""Pluggable dense embedder (fastembed -> local ONNX CUDA/CPU -> offline hashed numpy) with lineage tracking."""

from __future__ import annotations

import hashlib
from pathlib import Path
import re
import sqlite3
import tarfile
from typing import Any

import numpy as np

from ..policy import PolicyEngine
from ..store import canonical_json

_CHROMA_ARCHIVE = (
    Path.home() / ".cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx.tar.gz"
)
_CHROMA_SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
_WORD_RE = re.compile(r"[a-z0-9_]+")


class Embedder:
    """Offline-capable embedder that records derived_from lineage on every stored vector."""

    def __init__(self, backend: str = "auto", dim: int = 256):
        self.requested_backend = backend
        self.dim = dim
        self.active_backend = "hashed"
        self._fastembed = None
        self._ort_session = None
        self._tokenizer = None
        self._cache: dict[str, np.ndarray] = {}

        if backend in ("auto", "fastembed"):
            try:
                from fastembed import TextEmbedding  # type: ignore

                self._fastembed = TextEmbedding(
                    model_name="BAAI/bge-small-en-v1.5", local_files_only=True
                )
                self.active_backend = "fastembed"
            except Exception:
                self._fastembed = None

        if self._fastembed is None and backend in ("auto", "onnx"):
            if _CHROMA_ARCHIVE.exists():
                try:
                    import onnxruntime as ort
                    from tokenizers import Tokenizer

                    with _CHROMA_ARCHIVE.open("rb") as fh:
                        if hashlib.file_digest(fh, "sha256").hexdigest() != _CHROMA_SHA256:
                            raise ValueError("Chroma MiniLM checksum mismatch")
                        fh.seek(0)
                        with tarfile.open(fileobj=fh, mode="r:gz") as tar:
                            tok_raw = tar.extractfile("onnx/tokenizer.json").read().decode()
                            model_raw = tar.extractfile("onnx/model.onnx").read()
                    tok = Tokenizer.from_str(tok_raw)
                    tok.enable_truncation(max_length=128)
                    tok.enable_padding(pad_id=0, pad_token="[PAD]")
                    opts = ort.SessionOptions()
                    opts.intra_op_num_threads = 2
                    providers = (
                        ["CUDAExecutionProvider", "CPUExecutionProvider"]
                        if "CUDAExecutionProvider" in ort.get_available_providers()
                        else ["CPUExecutionProvider"]
                    )
                    self._ort_session = ort.InferenceSession(
                        model_raw, sess_options=opts, providers=providers
                    )
                    self._tokenizer = tok
                    self.active_backend = f"onnx:{providers[0]}"
                except Exception:
                    self._ort_session = None
                    self._tokenizer = None

    def encode_texts(self, texts: list[str]) -> np.ndarray:
        """Encode texts into float32 L2-normalized vectors with caching."""
        missing = [t for t in texts if t not in self._cache]
        if missing:
            if self._fastembed is not None:
                vecs = list(self._fastembed.embed(missing))
                for txt, v in zip(missing, vecs):
                    arr = np.asarray(v, dtype=np.float32)
                    norm = float(np.linalg.norm(arr)) or 1.0
                    self._cache[txt] = arr / norm
            elif self._ort_session is not None and self._tokenizer is not None:
                for start in range(0, len(missing), 64):
                    batch = missing[start : start + 64]
                    encs = self._tokenizer.encode_batch(batch)
                    ids = np.array([e.ids for e in encs], dtype=np.int64)
                    mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
                    ttype = np.zeros_like(ids, dtype=np.int64)
                    out = self._ort_session.run(
                        None,
                        {
                            "input_ids": ids,
                            "attention_mask": mask,
                            "token_type_ids": ttype,
                        },
                    )[0]
                    expanded = np.broadcast_to(mask[..., None], out.shape).astype(np.float32)
                    pooled = (out * expanded).sum(axis=1) / np.clip(
                        expanded.sum(axis=1), a_min=1e-9, a_max=None
                    )
                    norms = np.linalg.norm(pooled, axis=1, keepdims=True)
                    normed = pooled / np.clip(norms, a_min=1e-12, a_max=None)
                    for txt, v in zip(batch, normed):
                        self._cache[txt] = v.astype(np.float32)
            else:
                for txt in missing:
                    self._cache[txt] = self._hashed_embed(txt)
        return np.stack([self._cache[t] for t in texts], axis=0)

    def _hashed_embed(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        words = _WORD_RE.findall(text.lower())
        for w in words:
            idx = int.from_bytes(hashlib.blake2b(w.encode("utf-8"), digest_size=4).digest(), "little") % self.dim
            vec[idx] += 1.0
            for i in range(max(0, len(w) - 2)):
                tri = w[i : i + 3]
                tidx = int.from_bytes(hashlib.blake2b(tri.encode("utf-8"), digest_size=4).digest(), "little") % self.dim
                vec[tidx] += 0.35
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec

    def index_csu(
        self,
        db: sqlite3.Connection,
        patient_id: str,
        csu_id: str,
        text: str,
        tx_now: str,
    ) -> None:
        """Compute embedding for a CSU and record derived_from lineage in derived_index."""
        if not text:
            return
        vec = self.encode_texts([text])[0]
        content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        db.execute(
            "INSERT OR REPLACE INTO derived_index("
            "artifact_id, artifact_type, patient_id, derived_from, content_hash, text, vector, created_tx"
            ") VALUES (?,?,?,?,?,?,?,?)",
            (
                f"emb:{csu_id}",
                "embedding",
                patient_id,
                canonical_json([csu_id]),
                content_hash,
                None,  # Keep raw plaintext out of derived vector table so deletion scan stays strict
                vec.tobytes(),
                tx_now,
            ),
        )

    def search(
        self,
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
        """Policy-filtered dense vector similarity search over valid entitled CSUs."""
        consents = policy.active_consents(db, patient_id)
        where_sql, params = policy.compile_sql_filter(
            role_name, purpose, patient_id, consents, x, table_alias="c"
        )
        rows = db.execute(
            f"SELECT c.csu_id, d.vector FROM derived_index d "
            f"JOIN csu c ON ('emb:' || c.csu_id) = d.artifact_id "
            f"WHERE d.artifact_type='embedding' AND d.vector IS NOT NULL AND {where_sql} "
            f"AND c.state != 'tombstoned' "
            f"AND c.valid_from <= ? AND (c.valid_to IS NULL OR ? < c.valid_to) "
            f"AND c.tx_from <= ? AND (c.tx_to IS NULL OR ? < c.tx_to)",
            tuple(params) + (t, t, x, x),
        ).fetchall()
        if not rows:
            return []

        qvec = self.encode_texts([query])[0]
        dim = qvec.shape[0]
        cids: list[str] = []
        vecs: list[np.ndarray] = []
        for r in rows:
            arr = np.frombuffer(r["vector"], dtype=np.float32)
            if arr.shape != (dim,):
                continue
            cids.append(r["csu_id"])
            vecs.append(arr)
        if not cids:
            return []
        mat = np.stack(vecs, axis=0)
        sims = mat @ qvec
        top_k = min(int(k), len(cids))
        if top_k < len(cids):
            cand_idx = np.argpartition(-sims, top_k - 1)[:top_k]
            cand_idx = cand_idx[np.argsort(-sims[cand_idx])]
        else:
            cand_idx = np.argsort(-sims)
        return [(cids[int(i)], float(sims[int(i)])) for i in cand_idx]
