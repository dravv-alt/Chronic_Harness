"""Offline demo. Only the embedded synthetic request is accepted."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from ..demo import demo_reader, demo_request
from ..workflow import run_workflow
from ..devices.demo import connected, SOURCES
from ..desktop import display, show


def run_demo(db):
    reader = demo_reader()
    with closing(reader.gateway):
        return run_workflow(reader, db, demo_request().model_dump_json())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ui", action="store_true")
    parser.add_argument("--connections", action="store_true")
    parser.add_argument("--day4", action="store_true", help="run the fixed local reminder simulation")
    args = parser.parse_args()
    if args.day4:
        from ..scheduler.demo import simulate
        print(json.dumps(simulate(),indent=2))
        return
    if args.connections:
        reader = demo_reader()
        with closing(reader.gateway):
            states = [connected(reader.gateway, name).status() for name in SOURCES]
        if args.ui:
            from ..desktop import connections
            connections(states)
        else:
            print(json.dumps(states, indent=2))
        return
    local = Path(os.getenv("LOCALAPPDATA", Path.home())) / "ChronicPreview"
    local.mkdir(exist_ok=True)
    with closing(sqlite3.connect(local / "synthetic.sqlite")) as db:
        brief = run_demo(db)
    if args.ui:
        show(brief)
    else:
        print(json.dumps(brief, indent=2))
