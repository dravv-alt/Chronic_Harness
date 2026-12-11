"""Authored synthetic workflow probes, isolated from the public benchmarks."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from ..gateway import MemoryGateway
from ..models import day_to_iso
from ..reader import answer_from_packet
from ..search.embed import Embedder


# These notes and labels were authored for v3 outside the native generator.
# They are development/pilot evidence, not an independently authored holdout.
CASES = (
    ("transport", (
        ("jan", "January transport update: Maple Transit confirmed the outpatient pickup."),
        ("feb", "February transport update: clinic pickup moved to the south entrance."),
        ("mar", "March transport update: driver phone number is still pending."),
    ), (
        ("Which service confirmed the January pickup?", ("jan", "Maple Transit")),
        ("Where did the pickup move in February?", ("feb", "south entrance")),
        ("What is the driver's phone number?", None),
    )),
    ("handover", (
        ("a", "Home support handover: Rina handles the Tuesday check-in."),
        ("b", "Home support handover: Omar handles the weekend check-in."),
        ("c", "Home support handover: availability for overnight cover is unconfirmed."),
    ), (
        ("Who handles the Tuesday check-in?", ("a", "Rina")),
        ("Who handles the weekend check-in?", ("b", "Omar")),
        ("Who confirmed overnight cover?", None),
    )),
    ("equipment", (
        ("a", "Equipment delivery: folding ramp arrived on Thursday."),
        ("b", "Equipment delivery: the supplier took the old chair back on Friday."),
        ("c", "Equipment delivery: the replacement chair has no confirmed delivery date."),
    ), (
        ("When did the folding ramp arrive?", ("a", "Thursday")),
        ("When did the old chair go back?", ("b", "Friday")),
        ("When will the replacement chair arrive?", None),
    )),
    ("contact", (
        ("a", "Coordination contact update: Mei handles the morning calls."),
        ("b", "Coordination contact update: Inez handles evening calls."),
        ("c", "Coordination contact update: the team did not record Inez's personal number."),
    ), (
        ("Who handles the morning calls?", ("a", "Mei")),
        ("Who handles evening calls?", ("b", "Inez")),
        ("What is Inez's personal number?", None),
    )),
    ("schedule", (
        ("a", "At the early visit, the patient requested home visits after lunch."),
        ("b", "At the later visit, the volunteer call was confirmed for Wednesday."),
        ("c", "Evening visit availability was discussed but no time was agreed."),
    ), (
        ("When did the patient request home visits?", ("a", "after lunch")),
        ("What weekday was confirmed for the volunteer?", ("b", "Wednesday")),
        ("What time was agreed for evening visits?", None),
    )),
    ("access", (
        ("a", "The side entrance has a portable ramp."),
        ("b", "The appointment desk sends letters in large print."),
        ("c", "The front door was mentioned but its access code was not recorded."),
    ), (
        ("What access aid is at the side entrance?", ("a", "portable ramp")),
        ("What format does the appointment desk use?", ("b", "large print")),
        ("What is the front door access code?", None),
    )),
    ("delivery", (
        ("a", "The Thursday supply parcel is held at the community pharmacy."),
        ("b", "The previous parcel was collected by Sam."),
        ("c", "The next delivery window is unknown."),
    ), (
        ("Where is the Thursday parcel?", ("a", "community pharmacy")),
        ("Who collected the previous parcel?", ("b", "Sam")),
        ("What is the next delivery window?", None),
    )),
    ("interpreter", (
        ("a", "Interpreter support for the first visit was arranged in Bengali."),
        ("b", "For the follow-up, the coordinator arranged a video interpreter."),
        ("c", "No interpreter name was entered on the follow-up booking."),
    ), (
        ("Which language was arranged for the first visit?", ("a", "Bengali")),
        ("How will the follow-up interpreter join?", ("b", "video")),
        ("What is the follow-up interpreter's name?", None),
    )),
)


def _gateway(pid: str, notes: tuple, embedder: Embedder) -> MemoryGateway:
    gw = MemoryGateway(":memory:", embedder=embedder)
    for i, (cid, body) in enumerate(notes, 1):
        gw.observe(
            agent="author", role_name="clinician", purpose="care_planning", patient_id=pid,
            csu_id=cid, body=body, kind="observation",
            valid_from=day_to_iso(i), tx_from=day_to_iso(i),
            edges_out=[(notes[0][0], "ELABORATES")] if i == 2 else [],
        )
    return gw


def _packet(gw: MemoryGateway, pid: str, questions: tuple, budget: int, **options):
    return gw.assemble(
        agent="reader", role_name="decision_support", purpose="care_planning", patient_id=pid,
        query=" ".join(q for q, _ in questions), budget=budget,
        t=day_to_iso(8), x=day_to_iso(8), **options,
    )


def ranking_development(embedder: Embedder) -> dict:
    variants = ("linear", "none", "duplicates", "duplicates_with_coverage")
    trials = []
    for pid, notes, questions in CASES[:4]:
        gw = _gateway(pid, notes, embedder)
        try:
            target = {gold[0] for _, gold in questions if gold}
            for budget in (64, 96, 128):
                for name in variants:
                    packet = _packet(gw, pid, questions, budget, redundancy_policy=name)
                    ids = set(packet.manifest.included_ids)
                    trials.append({
                        "case": pid, "budget": budget, "policy": name,
                        "expected": sorted(target), "returned": sorted(ids),
                        "complete": target <= ids, "hits": len(target & ids),
                    })
        finally:
            gw.close()
    scores = {
        name: [sum(row[key] for row in trials if row["policy"] == name) for key in ("complete", "hits")]
        for name in variants
    }
    return {"trials": trials, "scores": scores, "winner": max(variants, key=scores.__getitem__)}


def _load_reader(model_path: Path, *, max_new_tokens: int = 120):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        model_path, local_files_only=True,
        torch_dtype=torch.float16 if device == "cuda" else torch.float32,
    ).to(device).eval()

    def generate(prompt: str) -> str:
        rendered = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True,
        )
        inputs = tokenizer(rendered, return_tensors="pt", add_special_tokens=False).to(device)
        with torch.inference_mode():
            result = model.generate(**inputs, do_sample=False, max_new_tokens=max_new_tokens,
                                    pad_token_id=tokenizer.eos_token_id)
        return tokenizer.decode(result[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True)

    return generate, device


def _hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def reader_pilot(embedder: Embedder, model_path: Path, *, classify_absence: bool = False) -> dict:
    generate, device = _load_reader(model_path, max_new_tokens=256 if classify_absence else 120)
    trials = []
    for pid, notes, questions in CASES[4:]:
        gw = _gateway(pid, notes, embedder)
        try:
            for closure in (True, False):
                packet = _packet(gw, pid, questions, 96, enable_closure=closure)
                output = answer_from_packet(
                    packet, [q for q, _ in questions], generate, classify_absence=classify_absence,
                )
                for (q, gold), answer, absence in zip(
                    questions, output.excerpts, output.absence_evidence, strict=True,
                ):
                    correct = not output.invalid_response and (
                        answer is None if gold is None else
                        answer is not None and answer.evidence_id == gold[0]
                        and gold[1].casefold() in answer.excerpt.casefold()
                    )
                    trials.append({
                        "case": pid, "closure": closure, "question": q, "expected": gold,
                        "returned_ids": packet.manifest.included_ids, "status": output.status,
                        "invalid_response": output.invalid_response,
                        "excerpt": asdict(answer) if answer else None, "correct": correct,
                        "absence_evidence": asdict(absence) if absence else None,
                    })
        finally:
            gw.close()
    return {
        "model": str(model_path), "device": device, "budget": 96, "classify_absence": classify_absence,
        "model_hashes": {p.name: _hash(p) for p in model_path.iterdir() if p.is_file()},
        "model_calls": 2 * len(CASES[4:]), "trials": trials,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--classify-absence", action="store_true")
    parser.add_argument("--embed-backend", default="auto")
    args = parser.parse_args()
    embedder = Embedder(backend=args.embed_backend)
    results = {"embed_backend": embedder.active_backend, "ranking": ranking_development(embedder)}
    if args.model:
        results["reader_pilot"] = reader_pilot(embedder, args.model, classify_absence=args.classify_absence)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(results, stream, indent=2)


if __name__ == "__main__":
    main()
