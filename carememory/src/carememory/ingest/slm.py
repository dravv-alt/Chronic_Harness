"""Tier B SLM schema-constrained extractor supporting local HF/llama.cpp or heuristic perturbation."""

from __future__ import annotations

import json
import random
from typing import Any

from .rules import extract_rules


class _LocalHfExtractor:
    """Optional offline HuggingFace local instruct extractor (used when explicitly enabled)."""

    def __init__(self, model_id_or_path: str):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(model_id_or_path, local_files_only=True)
        dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id_or_path,
            local_files_only=True,
            torch_dtype=dtype,
            device_map="auto" if torch.cuda.is_available() else None,
        )

    def extract(self, event: dict[str, Any]) -> dict[str, Any]:
        prompt = (
            "Extract a strict JSON object with keys csus (list) and edges (list) from this clinical note.\n"
            f"Patient: {event['patient_id']} | Date: {event['valid_from']}\n"
            f"Note: {event.get('raw_text', '')}\nJSON:"
        )
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)
        out = self.model.generate(**inputs, max_new_tokens=256, do_sample=False)
        decoded = self.tokenizer.decode(out[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True)
        start, end = decoded.find("{"), decoded.rfind("}")
        if start == -1 or end <= start:
            return {"csus": [], "edges": [], "overall_confidence": 0.2}
        try:
            proposal = json.loads(decoded[start : end + 1])
        except json.JSONDecodeError:
            proposal = None
        if not isinstance(proposal, dict):
            return {"csus": [], "edges": [], "overall_confidence": 0.2}
        return proposal


def extract_slm(
    event: dict[str, Any],
    *,
    slm_backend: Any = None,
    seed: int = 42,
) -> dict[str, Any]:
    """Run Tier B SLM extraction; accepts callable/llama_cpp/HF backend or realistic edge-recall simulation."""
    if slm_backend is not None:
        if callable(slm_backend):
            return slm_backend(event)
        if hasattr(slm_backend, "extract"):
            return slm_backend.extract(event)

    # Deterministic Phase-2 SLM baseline modeling Hinglish / terse degradation vs Tier-A rules
    base = extract_rules(event)
    raw = str(event.get("raw_text", "")).lower()
    rng = random.Random(f"{seed}|{event.get('patient_id')}|{raw}")
    if any(tok in raw for tok in ("hai", "aur", "band", "mat", "kal", "khao")) and base["edges"]:
        # Hinglish compound condition may extract lower confidence and route to review_queue
        for e in base["edges"]:
            e["confidence"] = 0.68
        base["overall_confidence"] = 0.68
    elif rng.random() < 0.05 and base["edges"]:
        base["edges"][0]["confidence"] = 0.72
    return base
