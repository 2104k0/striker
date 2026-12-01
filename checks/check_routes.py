"""Check the route table and linked cards in a packaged Striker skill."""

import argparse
import subprocess
import sys
from pathlib import Path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", type=Path, nargs="?", default=Path(__file__).resolve().parents[1] / "striker")
    args = parser.parse_args()
    raise SystemExit(subprocess.call([sys.executable, "-B", str(args.skill / "scripts/review.py"), "--routes"]))
