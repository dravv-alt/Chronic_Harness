"""Team-generated patient fixtures for retrieval tasks inspired by three healthcare benchmarks."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

_REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_REPO_ROOT / "careledger"), str(_REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from harness import memory as m
from harness.db import database, meta, transaction
from harness.scenario import load
from harness.types import Event, Query


def main():
    results = []
    with TemporaryDirectory() as tmp:
        engine = database("sqlite:///" + (Path(tmp) / "fixture.db").as_posix())
        try:
            meta.create_all(engine)
            for seed in range(8):
                patient = f"local-{seed}"
                truth = load(engine, patient, seed, noise=12 + seed)
                with transaction(engine, patient) as c:
                    for day, identifier, body in [
                        (91, "device", "Diary device replaced at collection."),
                        (92, "first", f"Diary collection count {10+seed}."),
                        (94, "second", f"Diary collection count {18+seed}."),
                        (
                            95,
                            "comment",
                            "Clinic documented a diary collection count change after the device replacement.",
                        ),
                    ]:
                        m.advance(c, patient, day)
                        m.ingest(
                            c,
                            patient,
                            "monitoring",
                            Event(
                                id=identifier,
                                kind="observation",
                                category="observation",
                                body=body,
                                effective=day,
                            ),
                        )
                    cases = [
                        (
                            "MedMemoryBench",
                            "updated instruction",
                            "coordination",
                            "check-in schedule",
                            95,
                            95,
                            {"amended", "review"},
                        ),
                        (
                            "MedMemoryBench",
                            "temporal localization",
                            "coordination",
                            "check-in schedule",
                            truth["change"],
                            truth["posted"] - 1,
                            {"initial", "review"},
                        ),
                        (
                            "ESL-Bench",
                            "lookup before second measurement",
                            "monitoring",
                            "diary collection count",
                            92,
                            92,
                            {"first"},
                        ),
                        (
                            "ESL-Bench",
                            "trend input pair",
                            "monitoring",
                            "diary collection count",
                            95,
                            95,
                            {"first", "second"},
                        ),
                        (
                            "ESL-Bench",
                            "explanation input pair",
                            "monitoring",
                            "why did diary collection change",
                            95,
                            95,
                            {"device", "comment"},
                        ),
                        (
                            "LongMedBench",
                            "cross-visit documented instruction",
                            "coordination",
                            "check-in schedule",
                            95,
                            95,
                            {"amended", "review"},
                        ),
                        (
                            "LongMedBench",
                            "cross-visit instruction and visit observation",
                            "reviewer",
                            "clinic check-in and diary collection",
                            95,
                            95,
                            {"amended", "review", "second"},
                        ),
                    ]
                    for benchmark, task, role, topic, effective, known, gold in cases:
                        packet = m.assemble(
                            c,
                            patient,
                            role,
                            Query(
                                text=topic, effective=effective, known=known, budget=256
                            ),
                        )
                        ids = {r["id"].split("/")[-1] for r in packet["items"]}
                        results.append(
                            dict(
                                reference=benchmark,
                                task=task,
                                seed=seed,
                                expected=sorted(gold),
                                observed=sorted(ids),
                                all_required=gold <= ids,
                                tokens=packet["tokens"],
                            )
                        )
        finally:
            engine.dispose()
    out = Path("careledger/evidence/public-memory")
    out.mkdir(parents=True, exist_ok=True)
    summary = {
        b: {
            "complete": sum(x["all_required"] for x in results if x["reference"] == b),
            "queries": sum(x["reference"] == b for x in results),
        }
        for b in sorted({x["reference"] for x in results})
    }
    (out / "health-analogues.json").write_text(
        json.dumps(
            dict(
                protocol="locally authored evidence coverage only",
                budget=256,
                summary=summary,
                trials=results,
            ),
            indent=2,
        ),
        encoding="utf8",
    )
    print(summary)


if __name__ == "__main__":
    main()
