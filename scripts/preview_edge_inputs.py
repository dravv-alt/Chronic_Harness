"""Print frozen synthetic prompts only. No inference, scores or network calls."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRACE = "carememory/results/v3_1/local_integrity/reader-single-question.jsonl"


def inputs():
    manifest = json.loads((ROOT / "docs/preview/baseline.json").read_text())
    raw = (ROOT / TRACE).read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["sha256"][TRACE]:
        raise ValueError("control changed")
    meta, *rows = map(json.loads, raw.splitlines())
    if len(rows) != 24 or not meta["metadata"]["single_question"]:
        raise ValueError("unexpected design")
    arms = {"actual": set(), "oracle": set()}
    result = []
    for i, row in enumerate(rows):
        call, = row["calls"]
        question, = row["questions"]
        arms[row["arm"]].add(question[0])
        result.append({"trial": i, "prompt": call["prompt"]})
    if len(arms["actual"]) != 12 or arms["actual"] != arms["oracle"]:
        raise ValueError("unmatched questions")
    return result


if __name__ == "__main__":
    for item in inputs():
        print(json.dumps(item))
