"""External retrieval-track adapter. Run from the repo root with python -m scripts.public_memory_eval."""

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_REPO_ROOT / "careledger"), str(_REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from harness.db import database, events, meta, transaction
from harness.memory import assemble, initialize
from harness.types import Query

FILES = {
    "longmemeval_s_cleaned.json": (
        "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/98d7416c24c778c2fee6e6f3006e7a073259d48f/longmemeval_s_cleaned.json",
        "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442",
    ),
    "locomo10.json": (
        "https://raw.githubusercontent.com/snap-research/locomo/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json",
        "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4",
    ),
    "accurate.parquet": (
        "https://huggingface.co/datasets/ai-hyz/MemoryAgentBench/resolve/7ea066982b140a19337e17e60d45d4076e042faf/data/Accurate_Retrieval-00000-of-00001.parquet",
        "56c3cd80fb6731a3e53cd1a6be3148f54df60ff2d290ee50e28f8acebf9655c1",
    ),
}


def inputs(cache, fetch):
    import shutil
    from urllib.request import urlopen

    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in FILES.items():
        path = cache / name
        if fetch and not path.exists():
            temp = cache / (name + ".partial")
            with urlopen(url, timeout=90) as source, temp.open("wb") as dest:
                shutil.copyfileobj(source, dest)
            with temp.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError("Download checksum mismatch: " + name)
            temp.replace(path)
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("Input checksum mismatch: " + name)


def load_snapshot(records):
    """Released dialogue is observation text. No gold or guessed clinical edges enter memory."""
    engine = database("sqlite://")
    meta.create_all(engine)
    source = {}
    with transaction(engine, "fixture") as c:
        initialize(c, "fixture")
        data = []
        for label, body in records:
            for offset in range(0, len(body), 3500):
                identity = f"fixture/e{len(data)}"
                source[identity] = label
                data.append(
                    dict(
                        id=identity,
                        patient="fixture",
                        kind="observation",
                        category="observation",
                        actor="monitoring",
                        effective=0,
                        recorded=0,
                        body=body[offset : offset + 3500],
                        target="",
                        guard="",
                        visibility="available",
                        fingerprint="",
                        blocking=False,
                        expires=-1,
                    )
                )
        if data:
            c.execute(events.insert(), data)
    return engine, source


def evaluate_queries(dataset, group, records, queries, results):
    engine, source = load_snapshot(records)
    try:
        with transaction(engine, "fixture") as c:
            for ident, category, question, gold, answers in queries:
                packet = assemble(
                    c, "fixture", "monitoring", Query(text=question[:200], budget=512)
                )
                labels = {source[r["id"]] for r in packet["items"]}
                text = " ".join(r["body"] for r in packet["items"]).casefold()
                result = {
                    "dataset": dataset,
                    "group": group,
                    "id": ident,
                    "category": category,
                    "question_truncated": len(question) > 200,
                    "tokens": packet["tokens"],
                    "returned": len(labels),
                    "gold": len(gold),
                    "hits": len(labels & gold),
                    "metric": "all_gold_evidence",
                    "success": int(bool(gold) and gold <= labels),
                }
                if answers:
                    result.update(
                        metric="gold_string_in_evidence",
                        success=int(
                            any(
                                re.search(
                                    r"(?<!\w)" + re.escape(a.casefold()) + r"(?!\w)",
                                    text,
                                )
                                for a in answers
                                if a
                            )
                        ),
                    )
                if category == "unanswerable":
                    result.update(
                        metric="empty_packet_on_unanswerable", success=int(not labels)
                    )
                results.append(result)
    finally:
        engine.dispose()


def run(cache, out):
    import pyarrow.parquet as pq

    rows = []
    with (cache / "longmemeval_s_cleaned.json").open(encoding="utf8") as f:
        lme = json.load(f)
    for record in lme:
        category = record["question_type"]
        if record["question_id"].endswith("_abs"):
            category = "unanswerable"
        records = [
            (sid, turn["role"] + " " + turn["content"])
            for sid, session in zip(
                record["haystack_session_ids"], record["haystack_sessions"]
            )
            for turn in session
        ]
        evaluate_queries(
            "LongMemEval-S",
            record["question_id"],
            records,
            [
                (
                    record["question_id"],
                    category,
                    record["question"],
                    set(record["answer_session_ids"]),
                    [],
                )
            ],
            rows,
        )
    del lme
    for convo in json.loads((cache / "locomo10.json").read_text(encoding="utf8")):
        history = convo["conversation"]
        records = [
            (t["dia_id"], t["speaker"] + " " + t["text"])
            for k, s in history.items()
            if re.fullmatch(r"session_\d+", k)
            for t in s
        ]
        ids = {i for i, _ in records}
        qs = []
        for i, q in enumerate(convo["qa"]):
            cat = q["category"]
            if cat == 5:
                continue
            gold = set(re.findall(r"D\d+:\d+", " ".join(q.get("evidence", []))))
            if not gold or not gold <= ids:
                continue
            qs.append((i, str(cat), q["question"], gold, []))
        evaluate_queries("LoCoMo", convo["sample_id"], records, qs, rows)
    for batch in pq.ParquetFile(cache / "accurate.parquet").iter_batches(batch_size=1):
        record = batch.to_pylist()[0]
        if record["metadata"]["source"] != "ruler_qa1_197K":
            continue
        # Keep document boundaries; store only corpus text. The QA pairs stay with the scorer.
        docs = re.split(r"(?m)^Document \d+:\s*", record["context"])
        qs = [
            (i, "qa1", question, set(), record["answers"][i])
            for i, question in enumerate(record["questions"])
        ]
        evaluate_queries(
            "MemoryAgentBench",
            "ruler_qa1_197K",
            [(str(i), d) for i, d in enumerate(docs) if d],
            qs,
            rows,
        )
        break
    out.mkdir(parents=True, exist_ok=True)
    with (out / "trials.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    summary = defaultdict(lambda: {"success": 0, "queries": 0})
    for r in rows:
        key = r["dataset"] + "/" + r["metric"]
        summary[key]["success"] += r["success"]
        summary[key]["queries"] += 1
    hashes = {}
    for name in ("longmemeval_s_cleaned.json", "locomo10.json", "accurate.parquet"):
        with (cache / name).open("rb") as f:
            hashes[name] = hashlib.file_digest(f, "sha256").hexdigest()
    report = {
        "protocol": "adapted retrieval only",
        "budget": 512,
        "sha256": hashes,
        "scores": summary,
    }
    (out / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=Path(".runtime/public-memory"))
    parser.add_argument(
        "--output", type=Path, default=Path("careledger/evidence/public-memory")
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Fetch missing pinned public inputs before evaluation",
    )
    args = parser.parse_args()
    inputs(args.cache, args.fetch)
    run(args.cache, args.output)
