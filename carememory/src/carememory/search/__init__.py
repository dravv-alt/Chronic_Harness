"""Policy-filtered hybrid lexical (FTS5) and dense vector search for carememory."""

from .embed import Embedder
from .fts import fts_search

__all__ = ["Embedder", "fts_search"]
