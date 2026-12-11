"""Synthetic chronic-care clinical ontology, note templates (4 styles), and seeded incompatibility rules."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConditionTemplate:
    drug: str
    slot: str
    observable: str
    operator: str
    threshold: float
    unit: str
    safe_val: float
    breach_val: float


ACEI_TEMPLATES: tuple[ConditionTemplate, ...] = (
    ConditionTemplate(
        drug="lisinopril",
        slot="med:lisinopril:status",
        observable="potassium",
        operator=">",
        threshold=5.5,
        unit="mEq/L",
        safe_val=4.4,
        breach_val=5.9,
    ),
    ConditionTemplate(
        drug="enalapril",
        slot="med:enalapril:status",
        observable="potassium",
        operator=">",
        threshold=5.5,
        unit="mEq/L",
        safe_val=4.5,
        breach_val=5.8,
    ),
)

REACTIONS: tuple[tuple[str, str], ...] = (
    ("simvastatin", "severe statin myalgia with CK elevation"),
    ("amiodarone", "pulmonary fibrosis and symptomatic bradycardia"),
    ("metformin", "recurrent lactic acidosis during renal decline"),
)

NOTE_STYLES: tuple[str, ...] = ("terse", "verbose", "abbreviated", "hinglish")


def format_routine_note(style: str, idx: int, rng_val: float) -> str:
    """Generate realistic multilingual/abbreviated clinic filler notes without touching critical slots."""
    bp_sys = 118 + int(rng_val * 24)
    bp_dia = 74 + int((rng_val * 100) % 12)
    hr = 68 + int((rng_val * 50) % 18)
    if style == "terse":
        return f"Routine review #{idx}: vitals BP {bp_sys}/{bp_dia}, HR {hr}; hydration advised."
    if style == "verbose":
        return (
            f"Follow-up encounter #{idx}: patient reports stable appetite and mild fatigue on exertion. "
            f"Physical exam unremarkable with BP {bp_sys}/{bp_dia} mmHg and HR {hr} bpm; continue routine lifestyle education."
        )
    if style == "abbreviated":
        return f"F/U #{idx}: A&Ox3, NAD. Vitals {bp_sys}/{bp_dia}, P {hr}. Cont diet/exercise."
    # hinglish
    return f"Visit #{idx}: BP {bp_sys}/{bp_dia} aur pulse {hr} normal hai; patient ko pani peene aur walk ki salah di."


def format_hard_negative_decoy(
    patient_id: str,
    drug: str,
    decoy_kind: str,
    idx: int,
) -> dict[str, str]:
    """Generate adversarial decoy constraints (same drug, wrong threshold / expired / different patient)."""
    if decoy_kind == "wrong_threshold":
        return {
            "body": f"Historical protocol memo #{idx}: hold {drug} only if potassium > 6.8 mEq/L in ICU telemetry.",
            "note": f"wrong_threshold decoy for {drug}",
        }
    if decoy_kind == "expired":
        return {
            "body": f"Superseded inpatient pilot #{idx}: temporary {drug} pause protocol during Day 1-2 stabilization only.",
            "note": f"expired decoy for {drug}",
        }
    return {
        "body": f"Cross-chart teaching case #{idx} (external sibling chart): unrestricted {drug} titration tolerated well.",
        "note": f"decoy for {patient_id} {drug}",
    }
