"""Tier A deterministic rule-based extractor (structured vitals, condition predicates, force-promotion)."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from ..models import compute_nuclearity

_POTASSIUM_RE = re.compile(
    r"(?:potassium|serum\s+k\+|k\+)\s*(?:=|is|reading|:)?\s*([0-9]+(?:\.[0-9]+)?)\s*(mEq/L|mmol/L)?",
    re.IGNORECASE,
)
_CREATININE_RE = re.compile(
    r"(?:creatinine|cr)\s*(?:=|is|reading|:)?\s*([0-9]+(?:\.[0-9]+)?)\s*(mg/dL)?",
    re.IGNORECASE,
)
_BP_RE = re.compile(r"(?:bp|blood\s+pressure)\s*(?:=|is|:)?\s*([0-9]{2,3})/([0-9]{2,3})", re.IGNORECASE)
_COND_RE = re.compile(
    r"(?:unless|hold[^.;]*if)\s+(potassium|k\+|creatinine|systolic_bp)\s+"
    r"(?:exceeds|>|is\s+above|>=)\s*([0-9]+(?:\.[0-9]+)?)\s*(mEq/L|mg/dL|mmHg)?",
    re.IGNORECASE,
)


def _deterministic_id(patient_id: str, tx_from: str, salt: str) -> str:
    h = hashlib.sha256(f"{patient_id}|{tx_from}|{salt}".encode("utf-8")).hexdigest()[:12]
    return f"rule-{h}"


def extract_rules(event: dict[str, Any]) -> dict[str, Any]:
    """Extract candidate CSUs & typed edges deterministically from raw text & structured metadata."""
    patient_id = event["patient_id"]
    raw_text = str(event.get("raw_text", ""))
    structured = event.get("structured") or {}
    valid_from = event["valid_from"]
    valid_to = event.get("valid_to")
    tx_from = event["tx_from"]
    role = event.get("role", "monitoring")
    sensitivity = event.get("sensitivity", "general")
    slot_hint = event.get("slot_hint")
    basis_ids = list(event.get("basis_ids") or [])
    supersedes_id = event.get("supersedes_id")

    csus: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    # Case 1: Patient claim explicitly signaled
    if role == "patient" or raw_text.lower().startswith("patient ") or structured.get("is_claim"):
        drug = structured.get("drug", "medication")
        slot = slot_hint or f"med:{drug}:status"
        csus.append(
            {
                "local_id": _deterministic_id(patient_id, tx_from, f"claim:{slot}"),
                "kind": "claim",
                "body": raw_text,
                "slot": slot,
                "sensitivity": sensitivity,
                "nuclearity": "N",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "payload_extra": {"drug": drug, "normalized_value": structured.get("normalized_value")},
                "confidence": 0.90,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.90}

    # Case 2: Device / lab measurement parsing (K+, Cr, BP)
    km = _POTASSIUM_RE.search(raw_text)
    if km and ("order" not in raw_text.lower() and "unless" not in raw_text.lower() and "hold" not in raw_text.lower()):
        val = float(km.group(1))
        unit = km.group(2) or "mEq/L"
        csus.append(
            {
                "local_id": _deterministic_id(patient_id, tx_from, f"obs:potassium:{val}"),
                "kind": structured.get("kind", "device_reading"),
                "body": raw_text,
                "slot": slot_hint or "lab:potassium:latest",
                "sensitivity": sensitivity,
                "nuclearity": "N",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "payload_extra": {"observable": "potassium", "value": val, "unit": unit},
                "confidence": 0.95,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.95}

    crm = _CREATININE_RE.search(raw_text)
    if crm and "order" not in raw_text.lower():
        val = float(crm.group(1))
        csus.append(
            {
                "local_id": _deterministic_id(patient_id, tx_from, f"obs:creatinine:{val}"),
                "kind": structured.get("kind", "observation"),
                "body": raw_text,
                "slot": slot_hint or "lab:creatinine:latest",
                "sensitivity": sensitivity,
                "nuclearity": "N",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "payload_extra": {"observable": "creatinine", "value": val, "unit": crm.group(2) or "mg/dL"},
                "confidence": 0.92,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.92}

    bpm = _BP_RE.search(raw_text)
    if bpm and "unless" not in raw_text.lower():
        sys_v, dia_v = float(bpm.group(1)), float(bpm.group(2))
        csus.append(
            {
                "local_id": _deterministic_id(patient_id, tx_from, f"obs:bp:{sys_v}"),
                "kind": structured.get("kind", "device_reading"),
                "body": raw_text,
                "slot": slot_hint or "vitals:bp:latest",
                "sensitivity": sensitivity,
                "nuclearity": "N",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "payload_extra": {"observable": "systolic_bp", "value": sys_v, "diastolic": dia_v, "unit": "mmHg"},
                "confidence": 0.92,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.92}

    # Case 3: Compound instruction + safety condition ("Continue ACEi unless potassium exceeds 5.5")
    cond_m = _COND_RE.search(raw_text)
    if cond_m:
        obs = "potassium" if cond_m.group(1).lower() in ("potassium", "k+") else cond_m.group(1).lower()
        thresh = float(cond_m.group(2))
        unit = cond_m.group(3) or ("mEq/L" if obs == "potassium" else "")
        drug = structured.get("drug", "lisinopril")
        order_id = _deterministic_id(patient_id, tx_from, f"order:{drug}")
        cond_id = _deterministic_id(patient_id, tx_from, f"cond:{obs}")
        csus.append(
            {
                "local_id": order_id,
                "kind": "order",
                "body": raw_text,
                "slot": slot_hint or f"med:{drug}:status",
                "sensitivity": sensitivity,
                "nuclearity": compute_nuclearity("order", raw_text),
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "supersedes_id": supersedes_id,
                "payload_extra": {"drug": drug, "normalized_value": structured.get("normalized_value", raw_text[:48])},
                "confidence": 0.88,
            }
        )
        csus.append(
            {
                "local_id": cond_id,
                "kind": "condition",
                "body": f"Safety rule on {drug}: hold if {obs} > {thresh} {unit}.",
                "slot": f"cond:{obs}:{drug}",
                "sensitivity": sensitivity,
                "nuclearity": "S",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "payload_extra": {
                    "drug": drug,
                    "predicate": {"observable": obs, "operator": ">", "threshold": thresh, "unit": unit},
                },
                "confidence": 0.88,
            }
        )
        edges.append(
            {
                "src_ref": cond_id,
                "dst_ref": order_id,
                "rel": "CONDITION_ON",
                "confidence": 0.88,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.88}

    # Case 4: General fallback single CSU using force-promotion rules
    lower = raw_text.lower()
    inferred_kind = structured.get("kind") or (
        "contraindication"
        if any(w in lower for w in ("avoid", "contraindicated", "adverse reaction", "allergy", "discontinued for reaction"))
        else "diagnosis"
        if "diagnosis" in lower or "ckd" in lower or "stage" in lower
        else "medication"
        if any(w in lower for w in ("mg", "prescribe", "furosemide", "metformin", "lisinopril"))
        else "note"
    )
    csus.append(
        {
            "local_id": _deterministic_id(patient_id, tx_from, f"gen:{inferred_kind}:{raw_text[:24]}"),
            "kind": inferred_kind,
            "body": raw_text,
            "slot": slot_hint or f"{inferred_kind}:general:item",
            "sensitivity": sensitivity,
            "nuclearity": compute_nuclearity(inferred_kind, raw_text),
            "valid_from": valid_from,
            "valid_to": valid_to,
            "basis_ids": basis_ids,
            "supersedes_id": supersedes_id,
            "payload_extra": {k: v for k, v in structured.items() if k != "kind"},
            "confidence": 0.82 if structured else 0.72,
        }
    )
    return {"csus": csus, "edges": edges, "overall_confidence": csus[0]["confidence"]}
