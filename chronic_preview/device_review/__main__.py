import argparse
import json
from pathlib import Path
from ..devices import METRICS
from . import review


def main():
    parser = argparse.ArgumentParser(description="Review one local synthetic native JSON batch")
    parser.add_argument("platform", choices=("android","ios"))
    parser.add_argument("origin",help="Exact package or bundle identifier")
    parser.add_argument("metric",choices=sorted(METRICS))
    parser.add_argument("file",type=Path)
    args = parser.parse_args()
    if input("Is this an isolated synthetic test export? Type SYNTHETIC ") != "SYNTHETIC":
        return
    try:
        with args.file.open("rb") as stream:
            data = stream.read(524289)
        if len(data)>524260:
            raise ValueError()
        result = review(data,args.platform,args.origin,args.metric,input,print)
    except (OSError, ValueError, PermissionError, OverflowError):
        parser.exit(2,"Import unavailable. Check source, units, time, scope and file size.\n")
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
