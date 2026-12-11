"""Compare the local reader on retrieved and complete synthetic evidence."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from carememory.eval.workflow_v3 import CASES, _gateway, _hash, _load_reader, _packet
from carememory.reader import answer_from_packet
from carememory.search.embed import Embedder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--single-question", action="store_true")
    args = parser.parse_args()
    generate, device = _load_reader(args.model)
    embedder = Embedder()

    with args.output.open("x", encoding="utf-8") as stream:
        metadata = {
            "device": device,
            "embedding_backend": embedder.active_backend,
            "max_new_tokens": 120,
            "single_question": args.single_question,
            "model": str(args.model),
            "model_files": {p.name: _hash(p) for p in args.model.iterdir() if p.is_file()},
        }
        stream.write(json.dumps({"metadata": metadata}) + "\n")
        for case, notes, questions in CASES[4:]:
            gw = _gateway(case, notes, embedder)
            try:
                packets = {
                    "actual": _packet(gw, case, questions, 96),
                    "oracle": _packet(gw, case, [(body, None) for _, body in notes], 512),
                }
                if set(packets["oracle"].manifest.included_ids) != {cid for cid, _ in notes}:
                    raise RuntimeError(f"Oracle evidence incomplete for {case}")
                for arm, packet in packets.items():
                    groups = [(q,) for q in questions] if args.single_question else [questions]
                    for group in groups:
                        calls = []

                        def capture(prompt):
                            response = generate(prompt)
                            calls.append({"prompt": prompt, "response": response})
                            return response

                        answer = answer_from_packet(packet, [q for q, _ in group], capture)
                        row = {
                            "case": case, "arm": arm, "questions": group,
                            "returned_ids": packet.manifest.included_ids, "calls": calls,
                            "answer": asdict(answer),
                        }
                        stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                        stream.flush()
            finally:
                gw.close()


if __name__ == "__main__":
    main()
