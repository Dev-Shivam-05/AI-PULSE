"""Report which videos of other channels broke out (docs/spec/KESTREL-MERGE-1223.md, F3).

Report only: writes nothing, publishes nothing. From the repo root:
    py -3 scripts/outlier_scan.py                      the channels in config.json
    py -3 scripts/outlier_scan.py --channels UC... UC...
    py -3 scripts/outlier_scan.py --queries "ancient rome documentary"
--queries finds channels with search.list and needs the YouTube token (CI has it, this PC not).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factverse import outliers  # noqa: E402


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--channels", nargs="+", default=[], help="channel IDs (UC...)")
    p.add_argument("--queries", nargs="+", default=[], help="find channels by search first")
    a = p.parse_args()
    ids = a.channels or ([] if a.queries else outliers.configured_channels())
    if a.queries:
        try:
            ids = outliers.search_channels(a.queries) + ids
        except Exception as e:  # noqa: BLE001
            print(f"Search is not available here: {type(e).__name__}: {e}")
            return 1
    if not ids:
        print("No channels to read.")
        return 1
    res = outliers.scan(ids)
    print(outliers.report(res))
    items = outliers.candidates(res["outliers"])
    print(f"\nTool candidates from the outliers: {len(items)}")
    for c in items:
        print(f"  {c['score']:5.1f}x  {c['title'][:110]}  {c['url']}")
    return 0 if res["read"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
