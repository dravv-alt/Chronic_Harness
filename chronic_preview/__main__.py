"""Offline demo. Only the embedded synthetic request is accepted."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from .demo import demo_reader, demo_request
from .workflow import run_workflow


def run_demo(db):
    reader = demo_reader()
    with closing(reader.gateway):
        return run_workflow(reader, db, demo_request().model_dump_json())


def display(brief):
    return "\n\n".join(["Synthetic visit preview — " + brief["status"]] + [
        label + "\n" + "\n".join(brief[key] or ["No verified entries"])
        for key, label in [("patient_reports", "Patient-reported concerns"),
                           ("documented", "Documented readings"),
                           ("questions", "Questions and gaps")] if key in brief])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ui", action="store_true")
    args = parser.parse_args()
    local = Path(os.getenv("LOCALAPPDATA", Path.home())) / "ChronicPreview"
    local.mkdir(exist_ok=True)
    with closing(sqlite3.connect(local / "synthetic.sqlite")) as db:
        brief = run_demo(db)
    if args.ui:
        import tkinter as tk
        root = tk.Tk()
        root.title("Chronic_Mem_Harness")
        tk.Label(root, text=display(brief), justify="left", padx=32, pady=32,
                 font=("Segoe UI", 12)).pack()
        root.mainloop()
    else:
        print(json.dumps(brief, indent=2))


if __name__ == "__main__":
    main()
