"""Print the demand table for given names (docs/spec/KESTREL-MERGE-1223.md, F2). Read only.

    py -3 scripts/demand_probe.py "gpu unlock" "freefall"
Needs the YouTube token (youtube_token.pickle), which only the CI job has.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factverse import config as fv  # noqa: E402
from factverse import demand  # noqa: E402


def main(names: list) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not names:
        print(__doc__)
        return 1
    if not (fv.BASE / "youtube_token.pickle").exists():
        print("No YouTube token here: run this in the CI job, which has one. Nothing was measured.")
        return 1
    ranked = demand.order(names)
    print("Order: " + ", ".join(names[i] for i in ranked))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
