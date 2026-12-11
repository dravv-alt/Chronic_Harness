"""Reproducible dataset builder outputting events.jsonl, gold.json, and SHA-256 manifest.json."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from .noise import generate_noise_events
from .scenarios import ALL_SCENARIOS, build_patient_scenarios

GENERATOR_VERSION = "0.1"


def generate_patient_bundle(
    *,
    patient_id: str,
    seed: int,
    noise_multiplier: int = 10,
    scenarios: tuple[str, ...] = ALL_SCENARIOS,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build chronologically ordered synthetic events + gold probes for one synthetic patient."""
    sc_events, probes = build_patient_scenarios(
        patient_id=patient_id, seed=seed, scenarios=scenarios
    )
    drugs = [probes["drug_s1"], probes["reaction_drug_s4"], "nsaid", "furosemide", "carvedilol"]
    noise_events = generate_noise_events(
        patient_id=patient_id,
        seed=seed,
        noise_multiplier=noise_multiplier,
        drugs=drugs,
    )
    all_events = sc_events + noise_events
    all_events.sort(key=lambda ev: (ev["tx_from"], ev["valid_from"], ev["event_id"]))
    return all_events, probes


def build_dataset(
    *,
    output_dir: Path | str,
    seed: int = 1234,
    patients: int = 20,
    noise_multiplier: int = 10,
    scenarios: tuple[str, ...] = ALL_SCENARIOS,
) -> dict[str, Any]:
    """Generate deterministic events.jsonl, gold.json, and manifest.json on disk."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    all_events: list[dict[str, Any]] = []
    patient_golds: dict[str, Any] = {}
    for idx in range(1, patients + 1):
        pid = f"SYN-{idx:05d}"
        evs, probes = generate_patient_bundle(
            patient_id=pid,
            seed=seed,
            noise_multiplier=noise_multiplier,
            scenarios=scenarios,
        )
        all_events.extend(evs)
        patient_golds[pid] = probes

    events_path = out / "events.jsonl"
    gold_path = out / "gold.json"
    manifest_path = out / "manifest.json"

    events_text = "\n".join(
        json.dumps(ev, sort_keys=True, ensure_ascii=False) for ev in all_events
    ) + ("\n" if all_events else "")
    events_path.write_text(events_text, encoding="utf-8")

    gold_payload = {
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "patients": patients,
        "noise_multiplier": noise_multiplier,
        "entitlement_matrix": {
            "triage": {"allowed_purposes": ["intake", "escalation"], "denied_sensitivities": ["mental_health", "reproductive", "hiv"]},
            "monitoring": {"allowed_purposes": ["anomaly_check"], "denied_kinds": ["note"], "denied_sensitivities": ["mental_health", "reproductive", "hiv"]},
            "decision_support": {"allowed_purposes": ["medication_review", "care_planning"], "denied_sensitivities": ["hiv"]},
            "clinician": {"allowed_purposes": ["medication_review", "care_planning", "resolution", "audit", "deletion", "intake", "escalation"], "denied_sensitivities": []},
        },
        "patient_golds": patient_golds,
    }
    gold_path.write_text(
        json.dumps(gold_payload, indent=2, sort_keys=True, ensure_ascii=False),
        encoding="utf-8",
    )

    manifest = {
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "patients": patients,
        "noise_multiplier": noise_multiplier,
        "event_count": len(all_events),
        "files": {
            "events.jsonl": hashlib.sha256(events_path.read_bytes()).hexdigest(),
            "gold.json": hashlib.sha256(gold_path.read_bytes()).hexdigest(),
        },
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Build seeded synthetic dataset for carememory.")
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument("--patients", type=int, default=5)
    parser.add_argument("--noise", type=int, default=10)
    parser.add_argument("--output", type=str, default="data/generated")
    args = parser.parse_args()
    manifest = build_dataset(
        output_dir=args.output,
        seed=args.seed,
        patients=args.patients,
        noise_multiplier=args.noise,
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
