"""Compare free and constrained evidence selection using saved synthetic packets."""

import argparse
import json
from collections import Counter
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from carememory.eval.workflow_v3 import _hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    saved = [json.loads(line) for line in args.source.read_text(encoding="utf-8").splitlines()][1:]
    legacy_failures = Counter()
    for row in saved:
        raw = row["calls"][0]["response"].strip()
        if raw.startswith("```json\n") and raw.endswith("\n```"):
            raw = raw[8:-4]
        try:
            payload = json.loads(raw)
        except ValueError:
            legacy_failures["json_parse"] += 1
        else:
            legacy_failures["wrong_answer_count" if isinstance(payload, list) else "wrong_type"] += 1
            legacy_failures["invalid_ids_inside_rejected_responses"] += sum(
                isinstance(item, dict) and item.get("evidence_id") not in row["returned_ids"]
                for item in payload
            ) if isinstance(payload, list) else 0

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, local_files_only=True,
        torch_dtype=torch.float16 if device == "cuda" else torch.float32,
    ).to(device).eval()
    with args.output.open("x", encoding="utf-8") as output:
        print(json.dumps({"metadata": {"device": device, "source_sha256": _hash(args.source),
              "model_hashes": {p.name: _hash(p) for p in args.model.iterdir() if p.is_file()},
              "legacy_failures": legacy_failures}}), file=output, flush=True)
        for row in saved:
            (question, expected), = row["questions"]
            packet = json.loads(row["calls"][0]["prompt"].rsplit("\n", 1)[1])["evidence"]
            ids = [None, *packet]
            choices = [str(i) for i in range(len(ids))]
            token_ids = [tokenizer.encode(choice, add_special_tokens=False) for choice in choices]
            if any(len(ids) != 1 for ids in token_ids):
                raise ValueError("This experiment requires single-token numeric choices")
            candidates = {str(i): packet[cid] for i, cid in enumerate(ids) if cid is not None}
            prompt = (
                "Answer one question using the supplied records. Return exactly one digit. "
                "Return 0 when the records do not give the requested fact. "
                "Otherwise return the number of the record that gives that fact. "
                "A record saying the fact is unknown does not give it.\n"
                + json.dumps({"question": question, "records": candidates}, ensure_ascii=False)
            )
            rendered = tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True,
            )
            inputs = tokenizer(rendered, return_tensors="pt", add_special_tokens=False).to(device)
            for constrained in (False, True):
                options = {}
                if constrained:
                    options["prefix_allowed_tokens_fn"] = lambda _batch, _seq: [t[0] for t in token_ids]
                with torch.inference_mode():
                    generated = model.generate(
                        **inputs, do_sample=False, max_new_tokens=1 if constrained else 12,
                        pad_token_id=tokenizer.eos_token_id, **options,
                    )
                raw = tokenizer.decode(generated[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True)
                choice = raw.strip()
                valid = choice in choices
                selected = ids[int(choice)] if valid else None
                supported = bool(expected and selected == expected[0]
                                 and expected[1].casefold() in packet[selected].casefold())
                print(json.dumps({
                    "case": row["case"], "arm": row["arm"], "question": question,
                    "expected": expected, "constrained": constrained, "prompt": prompt,
                    "response": raw, "valid": valid, "evidence_id": selected,
                    "correct": valid and (supported if expected else selected is None),
                }, ensure_ascii=False), file=output, flush=True)


if __name__ == "__main__":
    main()
