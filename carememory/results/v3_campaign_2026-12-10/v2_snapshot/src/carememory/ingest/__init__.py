"""Two-tier ingestion pipelines (oracle, Tier A rules, Tier B constrained SLM) with validation."""

from .rules import extract_rules
from .slm import extract_slm
from .validate import (
    ExtractionResult,
    ProposedCSU,
    ProposedEdge,
    ValidationVerdict,
    ingest_event,
    validate_and_commit,
)

__all__ = [
    "ExtractionResult",
    "ProposedCSU",
    "ProposedEdge",
    "ValidationVerdict",
    "extract_rules",
    "extract_slm",
    "ingest_event",
    "validate_and_commit",
]
