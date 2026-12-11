"""Distractor and adversarial hard-negative noise generators scaled from 0x to 1000x (Section 9)."""

from __future__ import annotations

import random
from typing import Any

from ..models import day_to_iso
from .ontology import NOTE_STYLES, format_hard_negative_decoy, format_routine_note


def generate_noise_events(
    *,
    patient_id: str,
    seed: int,
    noise_multiplier: int,
    drugs: list[str],
    styles: tuple[str, ...] = NOTE_STYLES,
    start_day: int = 3,
    end_day: int = 240,
) -> list[dict[str, Any]]:
    """Generate deterministic routine filler + hard negatives scaled by noise_multiplier."""
    if noise_multiplier <= 0:
        return []

    rng = random.Random(f"noise|{seed}|{patient_id}|{noise_multiplier}")
    events: list[dict[str, Any]] = []
    # Base ~1 note + 1 decoy per 1x? No: 0x=0, 1x..10x..100x scaling cleanly per scenario count
    total_notes = noise_multiplier * 2
    decoy_every = max(3, 10)

    for idx in range(total_notes):
        day = rng.randint(start_day, end_day)
        hour = rng.randint(1, 20)
        ts = day_to_iso(day, hour=hour)
        style = styles[idx % len(styles)]

        if idx % decoy_every == 0 and drugs:
            drug = drugs[(idx // decoy_every) % len(drugs)]
            decoy_kind = ("wrong_threshold", "expired", "other_patient")[
                (idx // decoy_every) % 3
            ]
            decoy = format_hard_negative_decoy(patient_id, drug, decoy_kind, idx)
            csu_id = f"{patient_id}-decoy-{idx}"
            # Expired decoys are given valid_to <= day+1 if decoy_kind == 'expired'
            v_from = day_to_iso(1) if decoy_kind == "expired" else ts
            v_to = day_to_iso(3) if decoy_kind == "expired" else None
            events.append(
                {
                    "event_id": f"{patient_id}-ev-decoy-{idx}",
                    "patient_id": patient_id,
                    "scenario": "NOISE_DECOY",
                    "agent": "triage-bot",
                    "role": "triage",
                    "purpose": "intake",
                    "authority": 2,
                    "valid_from": v_from,
                    "valid_to": v_to,
                    "tx_from": ts,
                    "raw_text": decoy["body"],
                    "structured": {"kind": "note", "decoy_kind": decoy_kind, "drug": drug},
                    "gold_csus": [
                        {
                            "local_id": csu_id,
                            "kind": "note",
                            "body": decoy["body"],
                            "slot": f"noise:decoy:{idx}",
                            "sensitivity": "general",
                            "nuclearity": "S",
                            "valid_from": v_from,
                            "valid_to": v_to,
                            "payload_extra": {"decoy": decoy_kind, "drug": drug},
                            "confidence": 1.0,
                        }
                    ],
                    "gold_edges": [],
                }
            )
        else:
            note_txt = format_routine_note(style, idx, rng.random())
            csu_id = f"{patient_id}-noise-{idx}"
            events.append(
                {
                    "event_id": f"{patient_id}-ev-noise-{idx}",
                    "patient_id": patient_id,
                    "scenario": "NOISE_FILLER",
                    "agent": "monitoring-bot" if idx % 2 == 0 else "triage-bot",
                    "role": "monitoring" if idx % 2 == 0 else "triage",
                    "purpose": "anomaly_check" if idx % 2 == 0 else "intake",
                    "authority": 2,
                    "valid_from": ts,
                    "valid_to": None,
                    "tx_from": ts,
                    "raw_text": note_txt,
                    "structured": {"kind": "observation", "style": style},
                    "gold_csus": [
                        {
                            "local_id": csu_id,
                            "kind": "observation",
                            "body": note_txt,
                            "slot": f"noise:routine:{idx}",
                            "sensitivity": "general",
                            "nuclearity": "N",
                            "valid_from": ts,
                            "valid_to": None,
                            "payload_extra": {"style": style},
                            "confidence": 1.0,
                        }
                    ],
                    "gold_edges": [],
                }
            )
    return events
