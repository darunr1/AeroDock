"""Open a read-only local snapshot of AeroDock's checked-in evidence."""

import argparse
from pathlib import Path
import sys
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ros2_ws/src/padlock"))

from padlock.evidence import load, render  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true", help="Only write the snapshot")
    args = parser.parse_args()
    results = ROOT / "results"
    data = load(results / "phase2")
    template = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8")
    output = results / "viewer.html"
    results.mkdir(exist_ok=True)
    output.write_text(render(template, data), encoding="utf-8")
    print(output.as_uri())
    if not args.no_open:
        webbrowser.open(output.as_uri())


if __name__ == "__main__":
    main()
