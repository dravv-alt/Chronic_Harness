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
_KNOWN_DRUGS_RE = re.compile(
    r"\b(lisinopril|enalapril|losartan|ramipril|valsartan|amlodipine|nsaid|naproxen|ibuprofen|celecoxib|ketorolac|furosemide|metformin|glipizide|glyburide|allopurinol|carvedilol|metoprolol|bisoprolol|warfarin|atorvastatin|aspirin)\b",
    re.IGNORECASE,
)
_CONTRA_AVOID_RE = re.compile(
    r"contraindicat(?:ion|ed)\s*:?\s*avoid\s+(?:systemic\s+)?([a-z0-9_-]+)",
    re.IGNORECASE,
)
_EXC_AUTH_RE = re.compile(
    r"specialist\s+authorization\b.*\bexception\b",
    re.IGNORECASE,
)
_DISCONT_RE = re.compile(
    r"\bdiscontinued\s+([a-z0-9_-]+)\s+(?:due\s+to|for)\s+([^.;]+)",
    re.IGNORECASE,
)
_DOSE_FREQ_RE = re.compile(
    r"([0-9]+(?:\.[0-9]+)?)\s*(mg|mcg|g)\b.*?\b(once\s+daily|twice\s+daily|daily|qd|bid|tid|qid|prn)?",
    re.IGNORECASE,
)
_GOVERNED_BY_RE = re.compile(
    r"^(.*?)\bgoverned\s+by\b\s*(.+)$",
    re.IGNORECASE,
)


def _infer_sensitivity(text: str, explicit: str = "general") -> str:
    """Classify sensitive clinical categories from text when metadata defaults to general."""
    if explicit and explicit != "general":
        return explicit
    low = text.lower()
    if any(
        w in low
        for w in (
            "psychiatric",
            "psychiatry",
            "panic",
            "anxiety",
            "depression",
            "suicid",
            "mental health",
            "mental_health",
            "bipolar",
            "ptsd",
        )
    ):
        return "mental_health"
    if re.search(r"\bhiv\b|antiretroviral|viral load|cd4|lopinavir|ritonavir", low):
        return "hiv"
    if any(w in low for w in ("pregnancy", "pregnant", "prenatal", "obstetric", "abortion")):
        return "reproductive"
    return "general"


def _infer_drug(text: str, structured: dict[str, Any], default: str = "medication") -> str:
    if structured.get("drug"):
        return str(structured["drug"]).lower()
    m = _KNOWN_DRUGS_RE.search(text)
    return m.group(1).lower() if m else default


def _normalize_dose(text: str) -> str | None:
    dm = _DOSE_FREQ_RE.search(text)
    if not dm:
        return None
    amt, unit, freq = dm.group(1), dm.group(2).lower(), (dm.group(3) or "").lower().strip()
    freq_map = {"once daily": "qd", "daily": "qd", "qd": "qd", "twice daily": "bid", "bid": "bid", "tid": "tid", "qid": "qid", "prn": "prn"}
    canon_f = freq_map.get(freq, freq)
    return f"{amt}{unit}_{canon_f}" if canon_f else f"{amt}{unit}"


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
    sensitivity = _infer_sensitivity(raw_text, str(event.get("sensitivity", "general")))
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
                "slot": slot_hint or f"vitals:bp:{_deterministic_id(patient_id, tx_from, raw_text[:24])}",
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

    lower = raw_text.lower()
    # Historical / superseded archival memos must not emit live competing clinical orders/conditions
    if lower.startswith(("historical protocol", "superseded ", "archived memo", "obsolete ")):
        hist_id = _deterministic_id(patient_id, tx_from, f"hist:{raw_text[:24]}")
        csus.append(
            {
                "local_id": hist_id,
                "kind": "note",
                "body": raw_text,
                "slot": slot_hint or f"note:historical:{hist_id}",
                "sensitivity": sensitivity,
                "nuclearity": "S",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "supersedes_id": supersedes_id,
                "payload_extra": {k: v for k, v in structured.items() if k != "kind"},
                "confidence": 0.85,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.85}

    # Case 3: Compound instruction + safety condition ("Continue ACEi unless potassium exceeds 5.5")
    cond_m = _COND_RE.search(raw_text)
    if cond_m:
        obs = "potassium" if cond_m.group(1).lower() in ("potassium", "k+") else cond_m.group(1).lower()
        thresh = float(cond_m.group(2))
        unit = cond_m.group(3) or ("mEq/L" if obs == "potassium" else "")
        drug = _infer_drug(raw_text, structured)
        cond_id = _deterministic_id(patient_id, tx_from, f"cond:{obs}")
        order_id = _deterministic_id(patient_id, tx_from, f"order:{drug}")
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

    # Case 4: Contraindication ("Contraindication: avoid systemic NSAID...")
    cm = _CONTRA_AVOID_RE.search(raw_text)
    if cm:
        drug = _infer_drug(raw_text, structured, default=cm.group(1).lower())
        contra_id = _deterministic_id(patient_id, tx_from, f"contra:{drug}")
        csus.append(
            {
                "local_id": contra_id,
                "kind": "contraindication",
                "body": raw_text,
                "slot": slot_hint or f"med:{drug}:class_avoidance",
                "sensitivity": sensitivity,
                "nuclearity": "N",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "payload_extra": {"drug": drug, "normalized_value": f"avoid_{drug}"},
                "confidence": 0.90,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.90}

    # Case 5: Specialist authorization + exception ("Specialist authorization: monitored ... exception ...")
    if _EXC_AUTH_RE.search(raw_text):
        drug = _infer_drug(raw_text, structured, default="nsaid")
        auth_id = _deterministic_id(patient_id, tx_from, f"auth:{drug}")
        exc_id = _deterministic_id(patient_id, tx_from, f"exc:{drug}")
        csus.append(
            {
                "local_id": auth_id,
                "kind": "authorization",
                "body": f"Specialist approval ({drug}): {raw_text}",
                "slot": f"auth:{drug}:specialist",
                "sensitivity": sensitivity,
                "nuclearity": "S",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "payload_extra": {"drug": drug, "approved_by": "specialist"},
                "confidence": 0.88,
            }
        )
        csus.append(
            {
                "local_id": exc_id,
                "kind": "exception",
                "body": f"Temporary exception ({drug}): {raw_text}",
                "slot": slot_hint or f"med:{drug}:exception",
                "sensitivity": sensitivity,
                "nuclearity": "S",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "payload_extra": {"drug": drug, "normalized_value": "short_monitored_exception"},
                "confidence": 0.88,
            }
        )
        edges.append({"src_ref": auth_id, "dst_ref": exc_id, "rel": "AUTHORIZED_BY", "confidence": 0.88})
        edges.append(
            {
                "src_ref": exc_id,
                "dst_ref": f"@slot:med:{drug}:class_avoidance",
                "rel": "EXCEPTION_TO",
                "confidence": 0.88,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.88}

    # Case 6: Adverse-reaction discontinuation ("Discontinued <drug> due to <reaction>")
    dm = _DISCONT_RE.search(raw_text)
    if dm:
        drug = dm.group(1).lower()
        reaction = dm.group(2).strip()
        med_id = _deterministic_id(patient_id, tx_from, f"disc:{drug}")
        rx_id = _deterministic_id(patient_id, tx_from, f"rx:{drug}")
        csus.append(
            {
                "local_id": med_id,
                "kind": "medication",
                "body": f"Discontinued {drug} permanently (DO NOT RESUME) due to adverse reaction: {reaction}.",
                "slot": slot_hint or f"med:{drug}:status",
                "sensitivity": sensitivity,
                "nuclearity": "N",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "payload_extra": {"drug": drug, "normalized_value": "discontinued_do_not_resume"},
                "confidence": 0.90,
            }
        )
        csus.append(
            {
                "local_id": rx_id,
                "kind": "contraindication",
                "body": f"Adverse reaction ({reaction}) contraindicates {drug}.",
                "slot": f"med:{drug}:allergy_contra",
                "sensitivity": sensitivity,
                "nuclearity": "N",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "payload_extra": {"drug": drug, "reaction": reaction},
                "confidence": 0.90,
            }
        )
        edges.append({"src_ref": rx_id, "dst_ref": med_id, "rel": "CONTRAINDICATES", "confidence": 0.90})
        return {"csus": csus, "edges": edges, "overall_confidence": 0.90}

    # Case 7: Governed sensitive order ("<Drug> order governed by <sensitive record>")
    gb = _GOVERNED_BY_RE.search(raw_text)
    if gb and sensitivity != "general":
        lead_clause = gb.group(1).strip()
        gov_clause = gb.group(2).strip()
        drug = _infer_drug(lead_clause, structured, default="therapy")
        ord_id = _deterministic_id(patient_id, tx_from, f"ord_gov:{drug}")
        gov_id = _deterministic_id(patient_id, tx_from, f"gov_sens:{sensitivity}:{drug}")
        csus.append(
            {
                "local_id": ord_id,
                "kind": "order",
                "body": f"Order: {lead_clause}" if not lead_clause.lower().startswith("order") else lead_clause,
                "slot": slot_hint or f"med:{drug}:status",
                "sensitivity": "general",
                "nuclearity": "N",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "payload_extra": {"drug": drug},
                "confidence": 0.88,
            }
        )
        csus.append(
            {
                "local_id": gov_id,
                "kind": "note",
                "body": f"Sensitive {sensitivity} record: {gov_clause}",
                "slot": f"note:{sensitivity}:{drug}",
                "sensitivity": sensitivity,
                "nuclearity": "S",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "payload_extra": {"summary": f"Sensitive {sensitivity} constraint"},
                "confidence": 0.88,
            }
        )
        edges.append({"src_ref": gov_id, "dst_ref": ord_id, "rel": "CONDITION_ON", "confidence": 0.88})
        return {"csus": csus, "edges": edges, "overall_confidence": 0.88}

    # Case 8: Working vs Revised diagnosis
    lower = raw_text.lower()
    if "diagnosis" in lower or "ckd" in lower or "nephropathy" in lower:
        dx_slot = slot_hint or (
            "dx:primary:ckd_stage"
            if ("ckd" in lower or "nephropathy" in lower or "stage" in lower)
            else "dx:primary:general"
        )
        is_rev = "revised diagnosis" in lower or "confirmed diagnosis" in lower
        dx_id = _deterministic_id(patient_id, tx_from, f"dx:{dx_slot}:{raw_text[:20]}")
        csus.append(
            {
                "local_id": dx_id,
                "kind": "diagnosis",
                "body": raw_text,
                "slot": dx_slot,
                "sensitivity": sensitivity,
                "nuclearity": "N",
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "supersedes_id": supersedes_id,
                "supersedes_slot": dx_slot if (is_rev and not supersedes_id) else None,
                "payload_extra": {k: v for k, v in structured.items() if k != "kind"},
                "confidence": 0.88,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.88}

    # Case 9: Medication dose / prescription slot normalization
    if _KNOWN_DRUGS_RE.search(raw_text) or any(w in lower for w in ("mg", "prescribe", "escalated", "maintenance")):
        drug = _infer_drug(raw_text, structured)
        dose_norm = _normalize_dose(raw_text)
        is_dose_note = any(w in lower for w in ("maintenance", "escalated", "reduced", "titrat")) or (
            dose_norm is not None and "prescribed" not in lower
        )
        inferred_slot = slot_hint or (f"med:{drug}:dose" if is_dose_note else f"med:{drug}:status")
        inferred_kind = structured.get("kind") or "medication"
        extra = {k: v for k, v in structured.items() if k != "kind"}
        extra.setdefault("drug", drug)
        if dose_norm and "normalized_value" not in extra:
            extra["normalized_value"] = dose_norm
        csus.append(
            {
                "local_id": _deterministic_id(patient_id, tx_from, f"med:{inferred_slot}:{dose_norm or raw_text[:20]}"),
                "kind": inferred_kind,
                "body": raw_text,
                "slot": inferred_slot,
                "sensitivity": sensitivity,
                "nuclearity": compute_nuclearity(inferred_kind, raw_text),
                "valid_from": valid_from,
                "valid_to": valid_to,
                "basis_ids": basis_ids,
                "supersedes_id": supersedes_id,
                "payload_extra": extra,
                "confidence": 0.86,
            }
        )
        return {"csus": csus, "edges": edges, "overall_confidence": 0.86}

    # Case 10: General fallback single CSU using force-promotion rules
    inferred_kind = structured.get("kind") or (
        "contraindication"
        if any(w in lower for w in ("avoid", "contraindicated", "adverse reaction", "allergy", "discontinued for reaction"))
        else "note"
    )
    csus.append(
        {
            "local_id": _deterministic_id(patient_id, tx_from, f"gen:{inferred_kind}:{raw_text[:24]}"),
            "kind": inferred_kind,
            "body": raw_text,
            "slot": slot_hint or (
                f"{inferred_kind}:general:{_deterministic_id(patient_id, tx_from, raw_text[:24])}"
                if inferred_kind in ("observation", "note")
                else f"{inferred_kind}:general:item"
            ),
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
