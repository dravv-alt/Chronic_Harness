"""Offline demo. Only the embedded synthetic request is accepted."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from ..demo import demo_reader, demo_request
from ..workflow import run_workflow


def run_demo(db):
    reader = demo_reader()
    with closing(reader.gateway):
        return run_workflow(reader, db, demo_request().model_dump_json())


from ..desktop import display, show


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ui", action="store_true")
    args = parser.parse_args()
    local = Path(os.getenv("LOCALAPPDATA", Path.home())) / "ChronicPreview"
    local.mkdir(exist_ok=True)
    with closing(sqlite3.connect(local / "synthetic.sqlite")) as db:
        brief = run_demo(db)
    if args.ui:
        show(brief)
    else:
        print(json.dumps(brief, indent=2))
