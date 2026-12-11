import argparse
import json
from pathlib import Path
from alembic import command
from alembic.config import Config
from .auth import token
from .db import database
from .scenario import generate, load
from .types import ROLES


def main():
    parser = argparse.ArgumentParser(description="Synthetic Care Ledger")
    parser.add_argument(
        "command",
        choices=[
            "init",
            "key",
            "generate",
            "evaluate",
            "campaign",
            "governance",
            "streaming",
            "vector-eval",
            "temporal-eval",
            "worker",
            "api",
            "select",
        ],
    )
    parser.add_argument("--patient", default="case-007")
    parser.add_argument("--role", choices=ROLES, default="reviewer")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--noise", type=int, default=12)
    parser.add_argument("--model", default="")
    parser.add_argument(
        "--archive", type=Path, help="Local verified Chroma MiniLM ONNX archive"
    )
    parser.add_argument("--topic", default="check-in schedule")
    parser.add_argument(
        "--manifest",
        type=Path,
        help="Load a generated stream.json into a fresh synthetic patient",
    )
    parser.add_argument(
        "--template", choices=["check-in", "handover", "transport"], default="check-in"
    )
    parser.add_argument("--output", type=Path, default=Path(".runtime/results"))
    args = parser.parse_args()
    if args.command == "init":
        ini = Path("alembic.ini")
        if not ini.exists():
            ini = Path(__file__).resolve().parents[1] / "alembic.ini"
        command.upgrade(Config(str(ini)), "head")
        if args.manifest:
            from .db import transaction
            from .memory import advance, initialize, ingest
            from .types import Event

            stream = json.loads(args.manifest.read_text(encoding="utf8"))
            with transaction(database(), args.patient) as c:
                if not initialize(c, args.patient):
                    parser.error("Manifest import requires an unused patient ID")
                for at, role, fields in stream:
                    if role not in ROLES:
                        parser.error("Manifest contains an unknown synthetic actor")
                    advance(c, args.patient, at)
                    ingest(c, args.patient, role, Event.model_validate(fields))
        else:
            load(database(), args.patient, args.seed, args.template, args.noise)
        print("Synthetic workspace ready:", args.patient)
    elif args.command == "key":
        print(token(args.patient, args.role))
    elif args.command == "generate":
        stream, truth = generate(args.seed, args.template, args.noise)
        args.output.mkdir(parents=True, exist_ok=True)
        for name, data in [
            ("stream", [(d, r, e.model_dump()) for d, r, e in stream]),
            ("oracle", truth),
        ]:
            (args.output / (name + ".json")).write_text(
                json.dumps(data, indent=2), encoding="utf8"
            )
    elif args.command == "evaluate":
        from .evaluate import evaluate

        evaluate(args.output)
        print("Paired results:", args.output)
    elif args.command == "temporal-eval":
        from .evaluate import evaluate

        destination = args.output / "temporal"
        evaluate(destination, temporal_control=True)
        print("Paired temporal experiment:", destination)
    elif args.command == "vector-eval":
        from .evaluate import evaluate
        from .vector import VectorRanker

        destination = args.output / "vector"
        evaluate(destination, ranker=VectorRanker(args.archive))
        print("Paired vector experiment:", destination)
    elif args.command == "campaign":
        from .campaign import run_campaign

        print(json.dumps(run_campaign(args.output), indent=2))
    elif args.command == "governance":
        from .governance_eval import evaluate_governance

        print(json.dumps(evaluate_governance(args.output), indent=2))
    elif args.command == "streaming":
        from .streaming_eval import evaluate_stream

        print("Streaming checks passed:", evaluate_stream(args.output))
    elif args.command == "select":
        import httpx
        from .adapter import select_evidence

        if not args.model:
            parser.error("select requires --model with an installed local model name")
        response = httpx.post(
            f"http://127.0.0.1:8000/api/patients/{args.patient}/context",
            headers={"Authorization": "Bearer " + token(args.patient, args.role)},
            json={"text": args.topic},
        )
        response.raise_for_status()
        print(
            json.dumps(
                select_evidence(response.json(), args.topic, args.model), indent=2
            )
        )
    elif args.command == "worker":
        from .worker import serve

        serve()
    else:
        import uvicorn

        uvicorn.run("harness.api:app", host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
