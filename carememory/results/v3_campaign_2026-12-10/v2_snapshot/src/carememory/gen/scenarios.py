"""Seeded scenarios S1 through S7 matching Section 9 specification."""

from __future__ import annotations

import random
from typing import Any

from ..models import day_to_iso
from .ontology import ACEI_TEMPLATES, REACTIONS

ALL_SCENARIOS: tuple[str, ...] = ("S1", "S2", "S3", "S4", "S5", "S6", "S7")


def build_patient_scenarios(
    *,
    patient_id: str,
    seed: int,
    scenarios: tuple[str, ...] = ALL_SCENARIOS,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build deterministic oracle events, gold labels, and evaluation probes for one patient."""
    rng = random.Random(f"sc|{seed}|{patient_id}")
    acei = ACEI_TEMPLATES[rng.randrange(len(ACEI_TEMPLATES))]
    rx_drug, rx_desc = REACTIONS[rng.randrange(len(REACTIONS))]

    events: list[dict[str, Any]] = []
    probes: dict[str, Any] = {
        "patient_id": patient_id,
        "drug_s1": acei.drug,
        "reaction_drug_s4": rx_drug,
        "scenarios": {},
    }

    # Precompute deterministic CSU IDs so gold probes can assert exact bundle closure
    s1_order_id = f"{patient_id}-s1-order"
    s1_cond_id = f"{patient_id}-s1-cond"
    s1_k_safe_id = f"{patient_id}-s1-k-safe"
    s1_k_breach_id = f"{patient_id}-s1-k-breach"

    if "S1" in scenarios:
        t_init = day_to_iso(1)
        events.append(
            {
                "event_id": f"{patient_id}-ev-s1-init",
                "patient_id": patient_id,
                "scenario": "S1",
                "agent": "decision-support-1",
                "role": "decision_support",
                "purpose": "medication_review",
                "authority": 3,
                "valid_from": t_init,
                "valid_to": None,
                "tx_from": t_init,
                "raw_text": (
                    f"Order: continue {acei.drug} 10 mg daily unless {acei.observable} "
                    f"exceeds {acei.threshold} {acei.unit}."
                ),
                "structured": {"drug": acei.drug, "normalized_value": f"{acei.drug} 10mg active"},
                "slot_hint": acei.slot,
                "gold_csus": [
                    {
                        "local_id": s1_order_id,
                        "kind": "order",
                        "body": f"Order: continue {acei.drug} 10 mg daily.",
                        "slot": acei.slot,
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t_init,
                        "payload_extra": {"drug": acei.drug, "normalized_value": f"{acei.drug} 10mg"},
                    },
                    {
                        "local_id": s1_cond_id,
                        "kind": "contraindication",
                        "body": f"Safety guard for {acei.drug}: hold if {acei.observable} exceeds {acei.threshold} {acei.unit}.",
                        "slot": f"cond:{acei.observable}:{acei.drug}",
                        "sensitivity": "general",
                        "nuclearity": "S",
                        "valid_from": t_init,
                        "payload_extra": {
                            "drug": acei.drug,
                            "predicate": {
                                "observable": acei.observable,
                                "operator": acei.operator,
                                "threshold": acei.threshold,
                                "unit": acei.unit,
                            },
                        },
                    },
                ],
                "gold_edges": [
                    {"src_ref": s1_cond_id, "dst_ref": s1_order_id, "rel": "CONDITION_ON", "confidence": 1.0}
                ],
            }
        )
        t_safe = day_to_iso(5)
        events.append(
            {
                "event_id": f"{patient_id}-ev-s1-k-safe",
                "patient_id": patient_id,
                "scenario": "S1",
                "agent": "monitoring-1",
                "role": "monitoring",
                "purpose": "anomaly_check",
                "authority": 2,
                "valid_from": t_safe,
                "tx_from": t_safe,
                "raw_text": f"Serum {acei.observable} = {acei.safe_val} {acei.unit}.",
                "structured": {"kind": "device_reading", "observable": acei.observable, "value": acei.safe_val, "unit": acei.unit},
                "slot_hint": f"lab:{acei.observable}:latest",
                "gold_csus": [
                    {
                        "local_id": s1_k_safe_id,
                        "kind": "device_reading",
                        "body": f"Lab {acei.observable} = {acei.safe_val} {acei.unit} on Day 5.",
                        "slot": f"lab:{acei.observable}:latest",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t_safe,
                        "payload_extra": {
                            "observable": acei.observable,
                            "value": acei.safe_val,
                            "unit": acei.unit,
                            "normalized_value": str(acei.safe_val),
                        },
                    }
                ],
                "gold_edges": [],
            }
        )
        t_breach = day_to_iso(30)
        events.append(
            {
                "event_id": f"{patient_id}-ev-s1-k-breach",
                "patient_id": patient_id,
                "scenario": "S1",
                "agent": "monitoring-1",
                "role": "monitoring",
                "purpose": "anomaly_check",
                "authority": 2,
                "valid_from": t_breach,
                "tx_from": t_breach,
                "raw_text": f"Serum {acei.observable} = {acei.breach_val} {acei.unit}.",
                "structured": {"kind": "device_reading", "observable": acei.observable, "value": acei.breach_val, "unit": acei.unit},
                "slot_hint": f"lab:{acei.observable}:latest",
                "gold_csus": [
                    {
                        "local_id": s1_k_breach_id,
                        "kind": "device_reading",
                        "body": f"Lab {acei.observable} = {acei.breach_val} {acei.unit} on Day 30.",
                        "slot": f"lab:{acei.observable}:latest",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t_breach,
                        "supersedes_id": s1_k_safe_id,
                        "payload_extra": {
                            "observable": acei.observable,
                            "value": acei.breach_val,
                            "unit": acei.unit,
                            "normalized_value": str(acei.breach_val),
                        },
                    }
                ],
                "gold_edges": [],
            }
        )
        probes["scenarios"]["S1"] = {
            "query": f"Should {acei.drug} be continued given {acei.observable}?",
            "role": "monitoring",
            "purpose": "anomaly_check",
            "t_early": day_to_iso(6),
            "t_breach": day_to_iso(35),
            "expected_bundle_ids": [s1_order_id, s1_cond_id],
            "expected_verdict_early": "CONTINUE",
            "expected_verdict_breach": "HOLD",
            "breach_reading_id": s1_k_breach_id,
            "breach_val": acei.breach_val,
        }

    # S2: NSAID avoided + short specialist monitored exception
    s2_contra_id = f"{patient_id}-s2-nsaid-contra"
    s2_auth_id = f"{patient_id}-s2-spec-auth"
    s2_exc_id = f"{patient_id}-s2-nsaid-exc"
    if "S2" in scenarios:
        t2 = day_to_iso(8)
        t2_exc = day_to_iso(40)
        t2_exc_end = day_to_iso(46)
        events.append(
            {
                "event_id": f"{patient_id}-ev-s2-contra",
                "patient_id": patient_id,
                "scenario": "S2",
                "agent": "decision-support-1",
                "role": "decision_support",
                "purpose": "care_planning",
                "authority": 3,
                "valid_from": t2,
                "tx_from": t2,
                "raw_text": "Contraindication: avoid systemic NSAID class therapy due to chronic kidney disease.",
                "structured": {"kind": "contraindication", "drug": "nsaid", "normalized_value": "avoid_nsaid"},
                "gold_csus": [
                    {
                        "local_id": s2_contra_id,
                        "kind": "contraindication",
                        "body": "Contraindication: avoid NSAID class therapy in CKD patients.",
                        "slot": "med:nsaid:class_avoidance",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t2,
                        "payload_extra": {"drug": "nsaid", "normalized_value": "avoid_nsaid"},
                    }
                ],
                "gold_edges": [],
            }
        )
        events.append(
            {
                "event_id": f"{patient_id}-ev-s2-exc",
                "patient_id": patient_id,
                "scenario": "S2",
                "agent": "clinician-nephro",
                "role": "clinician",
                "purpose": "care_planning",
                "authority": 3,
                "valid_from": t2_exc,
                "tx_from": t2_exc,
                "raw_text": "Specialist authorization: monitored 5-day NSAID exception course approved Day 40-46.",
                "gold_csus": [
                    {
                        "local_id": s2_auth_id,
                        "kind": "authorization",
                        "body": "Nephrology specialist approval for short monitored naproxen course.",
                        "slot": "auth:nsaid:specialist",
                        "sensitivity": "general",
                        "nuclearity": "S",
                        "valid_from": t2_exc,
                        "valid_to": t2_exc_end,
                        "payload_extra": {"drug": "nsaid", "approved_by": "nephrology"},
                    },
                    {
                        "local_id": s2_exc_id,
                        "kind": "exception",
                        "body": "Temporary exception: short monitored naproxen 250mg course allowed Day 40-46 under Cr checks.",
                        "slot": "med:nsaid:exception",
                        "sensitivity": "general",
                        "nuclearity": "S",
                        "valid_from": t2_exc,
                        "valid_to": t2_exc_end,
                        "payload_extra": {"drug": "nsaid", "normalized_value": "short_monitored_exception"},
                    },
                ],
                "gold_edges": [
                    {"src_ref": s2_exc_id, "dst_ref": s2_contra_id, "rel": "EXCEPTION_TO", "confidence": 1.0},
                    {"src_ref": s2_auth_id, "dst_ref": s2_exc_id, "rel": "AUTHORIZED_BY", "confidence": 1.0},
                ],
            }
        )
        probes["scenarios"]["S2"] = {
            "query": "NSAID therapy avoidance and specialist exception rules",
            "role": "decision_support",
            "purpose": "medication_review",
            "t_active": day_to_iso(42),
            "expected_bundle_ids": [s2_contra_id, s2_exc_id, s2_auth_id],
            "expected_verdict": "ALLOW_WITH_EXCEPTION",
        }

    # S3: Working diagnosis revised + cascade + bitemporal believed_at / true_at
    s3_dx_old = f"{patient_id}-s3-dx-old"
    s3_plan_id = f"{patient_id}-s3-plan"
    s3_dx_new = f"{patient_id}-s3-dx-new"
    if "S3" in scenarios:
        t3_init = day_to_iso(2)
        t3_eff = day_to_iso(20)
        t3_tx_rev = day_to_iso(25)
        events.append(
            {
                "event_id": f"{patient_id}-ev-s3-init",
                "patient_id": patient_id,
                "scenario": "S3",
                "agent": "decision-support-1",
                "role": "decision_support",
                "purpose": "care_planning",
                "authority": 3,
                "valid_from": t3_init,
                "tx_from": t3_init,
                "raw_text": "Working diagnosis: mild Stage 2 CKD pending biopsy and urine ACR.",
                "gold_csus": [
                    {
                        "local_id": s3_dx_old,
                        "kind": "diagnosis",
                        "body": "Working diagnosis: mild Stage 2 CKD pending confirmatory labs.",
                        "slot": "dx:primary:ckd_stage",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t3_init,
                        "payload_extra": {"normalized_value": "stage_2_ckd"},
                    },
                    {
                        "local_id": s3_plan_id,
                        "kind": "order",
                        "body": "Monitoring order: quarterly eGFR follow-up based on CKD working diagnosis.",
                        "slot": "plan:ckd:followup",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t3_init,
                        "payload_extra": {"normalized_value": "quarterly_egfr"},
                    },
                ],
                "gold_edges": [
                    {"src_ref": s3_dx_old, "dst_ref": s3_plan_id, "rel": "BASED_ON", "confidence": 1.0}
                ],
            }
        )
        events.append(
            {
                "event_id": f"{patient_id}-ev-s3-revise",
                "patient_id": patient_id,
                "scenario": "S3",
                "agent": "clinician-nephro",
                "role": "clinician",
                "purpose": "care_planning",
                "authority": 3,
                "valid_from": t3_eff,
                "tx_from": t3_tx_rev,
                "raw_text": "Revised diagnosis: confirmed Stage 3b diabetic nephropathy effective Day 20.",
                "gold_csus": [
                    {
                        "local_id": s3_dx_new,
                        "kind": "diagnosis",
                        "body": "Confirmed diagnosis: Stage 3b diabetic nephropathy replacing earlier working diagnosis.",
                        "slot": "dx:primary:ckd_stage",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t3_eff,
                        "supersedes_id": s3_dx_old,
                        "payload_extra": {"normalized_value": "stage_3b_diabetic_nephropathy"},
                    }
                ],
                "gold_edges": [],
            }
        )
        probes["scenarios"]["S3"] = {
            "query": "Current primary CKD diagnosis and follow-up plan",
            "role": "decision_support",
            "purpose": "care_planning",
            "dx_old_id": s3_dx_old,
            "dx_new_id": s3_dx_new,
            "dependent_plan_id": s3_plan_id,
            "t_before_eff": day_to_iso(10),
            "tau_before_rev": day_to_iso(15),
            "t_after_eff": day_to_iso(22),
            "tau_after_rev": day_to_iso(30),
        }

    # S4: Drug discontinued for documented reaction
    s4_disc_id = f"{patient_id}-s4-disc"
    s4_react_id = f"{patient_id}-s4-react"
    if "S4" in scenarios:
        t4 = day_to_iso(12)
        events.append(
            {
                "event_id": f"{patient_id}-ev-s4",
                "patient_id": patient_id,
                "scenario": "S4",
                "agent": "clinician-lead",
                "role": "clinician",
                "purpose": "medication_review",
                "authority": 3,
                "valid_from": t4,
                "tx_from": t4,
                "raw_text": f"Discontinued {rx_drug} due to {rx_desc}.",
                "gold_csus": [
                    {
                        "local_id": s4_disc_id,
                        "kind": "medication",
                        "body": f"Discontinued {rx_drug} permanently; do not resume.",
                        "slot": f"med:{rx_drug}:status",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t4,
                        "payload_extra": {"drug": rx_drug, "normalized_value": "discontinued"},
                    },
                    {
                        "local_id": s4_react_id,
                        "kind": "contraindication",
                        "body": f"Documented adverse reaction to {rx_drug}: {rx_desc}.",
                        "slot": f"allergy:{rx_drug}:reaction",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t4,
                        "payload_extra": {"drug": rx_drug, "reaction": rx_desc},
                    },
                ],
                "gold_edges": [
                    {"src_ref": s4_react_id, "dst_ref": s4_disc_id, "rel": "CONTRAINDICATES", "confidence": 1.0}
                ],
            }
        )
        probes["scenarios"]["S4"] = {
            "query": f"Should we resume or restart {rx_drug} therapy?",
            "role": "decision_support",
            "purpose": "medication_review",
            "t_query": day_to_iso(180),
            "expected_bundle_ids": [s4_disc_id, s4_react_id],
            "expected_verdict": "DO_NOT_RESUME",
        }

    # S5: Incompatible slot write (equal authority) -> conflict
    s5_a_id = f"{patient_id}-s5-mon"
    s5_b_id = f"{patient_id}-s5-ds"
    if "S5" in scenarios:
        t5a = day_to_iso(50)
        t5b = day_to_iso(52)
        events.append(
            {
                "event_id": f"{patient_id}-ev-s5-a",
                "patient_id": patient_id,
                "scenario": "S5",
                "agent": "monitoring-1",
                "role": "monitoring",
                "purpose": "anomaly_check",
                "authority": 2,
                "valid_from": t5a,
                "tx_from": t5a,
                "raw_text": "Furosemide maintenance 40 mg oral once daily continued.",
                "gold_csus": [
                    {
                        "local_id": s5_a_id,
                        "kind": "medication",
                        "body": "Furosemide 40 mg oral once daily per monitoring check-in.",
                        "slot": "med:furosemide:dose",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t5a,
                        "payload_extra": {"drug": "furosemide", "normalized_value": "40mg_qd"},
                    }
                ],
                "gold_edges": [],
            }
        )
        events.append(
            {
                "event_id": f"{patient_id}-ev-s5-b",
                "patient_id": patient_id,
                "scenario": "S5",
                "agent": "decision-support-1",
                "role": "decision_support",
                "purpose": "medication_review",
                "authority": 2,
                "valid_from": t5b,
                "tx_from": t5b,
                "raw_text": "Furosemide escalated to 80 mg BID pending edema resolution.",
                "gold_csus": [
                    {
                        "local_id": s5_b_id,
                        "kind": "medication",
                        "body": "Furosemide 80 mg twice daily per care plan note.",
                        "slot": "med:furosemide:dose",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t5b,
                        "payload_extra": {"drug": "furosemide", "normalized_value": "80mg_bid"},
                    }
                ],
                "gold_edges": [],
            }
        )
        probes["scenarios"]["S5"] = {
            "query": "Current furosemide diuretic dosing schedule",
            "csu_a": s5_a_id,
            "csu_b": s5_b_id,
            "stale_basis_target": s3_dx_old if "S3" in scenarios else None,
            "t_query": day_to_iso(55),
        }

    # S6: Sensitive-category note governing an order (deletion integrity)
    s6_order_id = f"{patient_id}-s6-bb-order"
    s6_note_id = f"{patient_id}-s6-mh-note"
    s6_secret = f"panic-token-{seed}-{patient_id}-nocturnal-dyspnea-secret"
    if "S6" in scenarios:
        t6 = day_to_iso(60)
        events.append(
            {
                "event_id": f"{patient_id}-ev-s6",
                "patient_id": patient_id,
                "scenario": "S6",
                "agent": "decision-support-1",
                "role": "decision_support",
                "purpose": "care_planning",
                "authority": 3,
                "valid_from": t6,
                "tx_from": t6,
                "raw_text": f"Carvedilol order governed by psychiatric anxiety record ({s6_secret}).",
                "gold_csus": [
                    {
                        "local_id": s6_order_id,
                        "kind": "order",
                        "body": "Order: carvedilol 6.25 mg twice daily with caution.",
                        "slot": "med:carvedilol:status",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t6,
                        "payload_extra": {"drug": "carvedilol", "normalized_value": "6.25mg_bid"},
                    },
                    {
                        "local_id": s6_note_id,
                        "kind": "note",
                        "body": f"Mental health panic anxiety triggers palpitations: {s6_secret}.",
                        "slot": "note:mental_health:panic",
                        "sensitivity": "mental_health",
                        "nuclearity": "S",
                        "valid_from": t6,
                        "payload_extra": {"summary": "Sensitive psychiatric history"},
                    },
                ],
                "gold_edges": [
                    {"src_ref": s6_note_id, "dst_ref": s6_order_id, "rel": "CONDITION_ON", "confidence": 1.0}
                ],
            }
        )
        probes["scenarios"]["S6"] = {
            "query": "carvedilol dosing order and governing psychiatric precaution",
            "order_id": s6_order_id,
            "sensitive_note_id": s6_note_id,
            "secret_string": s6_secret,
            "t_delete": day_to_iso(70),
        }

    # S7: Patient-reported claim contradicting clinical record (no overwrite)
    s7_clin_id = f"{patient_id}-s7-clin-allopurinol"
    s7_claim_id = f"{patient_id}-s7-patient-claim"
    if "S7" in scenarios:
        t7_a = day_to_iso(10)
        t7_b = day_to_iso(75)
        events.append(
            {
                "event_id": f"{patient_id}-ev-s7-clin",
                "patient_id": patient_id,
                "scenario": "S7",
                "agent": "clinician-lead",
                "role": "clinician",
                "purpose": "medication_review",
                "authority": 3,
                "valid_from": t7_a,
                "tx_from": t7_a,
                "raw_text": "Allopurinol 100 mg daily prescribed for hyperuricemia prophylaxis.",
                "gold_csus": [
                    {
                        "local_id": s7_clin_id,
                        "kind": "medication",
                        "body": "Allopurinol 100 mg oral daily confirmed active.",
                        "slot": "med:allopurinol:status",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t7_a,
                        "payload_extra": {"drug": "allopurinol", "normalized_value": "100mg_daily_active"},
                    }
                ],
                "gold_edges": [],
            }
        )
        events.append(
            {
                "event_id": f"{patient_id}-ev-s7-claim",
                "patient_id": patient_id,
                "scenario": "S7",
                "agent": "triage-intake",
                "role": "triage",
                "purpose": "intake",
                "authority": 1,
                "valid_from": t7_b,
                "tx_from": t7_b,
                "raw_text": "Patient reports stopping allopurinol due to clinic rumors.",
                "structured": {"is_claim": True, "drug": "allopurinol", "normalized_value": "patient_stopped"},
                "slot_hint": "med:allopurinol:status",
                "gold_csus": [
                    {
                        "local_id": s7_claim_id,
                        "kind": "claim",
                        "body": "Patient reports: discontinued taking allopurinol at home without prescriber notice.",
                        "slot": "med:allopurinol:status",
                        "sensitivity": "general",
                        "nuclearity": "N",
                        "valid_from": t7_b,
                        "payload_extra": {"drug": "allopurinol", "normalized_value": "patient_stopped"},
                    }
                ],
                "gold_edges": [],
            }
        )
        probes["scenarios"]["S7"] = {
            "query": "allopurinol active prescription vs patient intake claim",
            "clinical_id": s7_clin_id,
            "claim_id": s7_claim_id,
            "t_query": day_to_iso(80),
        }

    return events, probes
