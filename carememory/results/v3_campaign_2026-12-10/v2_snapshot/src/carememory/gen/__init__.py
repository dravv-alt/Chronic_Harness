"""Deterministic seeded synthetic chronic-care trajectory generator (S1-S7, 0x-1000x noise)."""

from .build import build_dataset, generate_patient_bundle
from .scenarios import ALL_SCENARIOS

__all__ = ["ALL_SCENARIOS", "build_dataset", "generate_patient_bundle"]
