"""Optional evaluation-only exact cosine search using a pinned local MiniLM export."""

import hashlib
from importlib.metadata import version
from pathlib import Path
import tarfile

ARCHIVE_SHA256 = "913d7300ceae3b2dbc2c50d1de4baacab4be7b9380491c27fab7418616a16ec3"
DEFAULT_ARCHIVE = Path.home() / ".cache/chroma/onnx_models/all-MiniLM-L6-v2/onnx.tar.gz"


class VectorRanker:
    def __init__(self, archive=None):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        path = Path(archive or DEFAULT_ARCHIVE)
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != ARCHIVE_SHA256:
                raise ValueError("Unexpected MiniLM archive checksum")
            source.seek(0)
            with tarfile.open(fileobj=source, mode="r:gz") as bundle:
                self.tokenizer = Tokenizer.from_str(
                    bundle.extractfile("onnx/tokenizer.json").read().decode()
                )
                model = bundle.extractfile("onnx/model.onnx").read()
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            model, sess_options=options, providers=["CPUExecutionProvider"]
        )
        self.vectors = {}
        self.calls = 0

    def encode(self, texts):
        import numpy as np

        missing = list(dict.fromkeys(t for t in texts if t not in self.vectors))
        for start in range(0, len(missing), 32):
            batch = missing[start : start + 32]
            encoded = self.tokenizer.encode_batch(batch)
            inputs = {
                name: np.asarray([getattr(e, attr) for e in encoded], dtype=np.int64)
                for name, attr in (
                    ("input_ids", "ids"),
                    ("attention_mask", "attention_mask"),
                    ("token_type_ids", "type_ids"),
                )
            }
            hidden = self.session.run(None, inputs)[0]
            mask = inputs["attention_mask"][:, :, None]
            pooled = (hidden * mask).sum(axis=1) / mask.sum(axis=1).clip(min=1)
            normalized = pooled / np.linalg.norm(pooled, axis=1, keepdims=True).clip(
                min=1e-12
            )
            self.vectors.update(zip(batch, normalized))
            self.calls += 1

    def rank(self, records, query):
        self.encode([query, *[r["body"] for r in records]])
        vector = self.vectors[query]
        return sorted(
            records,
            key=lambda r: (
                float(self.vectors[r["body"]] @ vector),
                r["recorded"],
                r["id"],
            ),
            reverse=True,
        )

    def metadata(self):
        return {
            "model": "all-MiniLM-L6-v2",
            "archive_sha256": ARCHIVE_SHA256,
            "provider": "CPUExecutionProvider",
            "index": "exact cosine over role-visible assertion text",
            "pooling": "attention-mask mean with L2 normalization",
            "max_input_tokens": 256,
            "unique_texts_encoded": len(self.vectors),
            "embedding_batches": self.calls,
            "versions": {p: version(p) for p in ["onnxruntime", "numpy", "tokenizers"]},
        }
