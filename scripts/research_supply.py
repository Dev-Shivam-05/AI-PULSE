"""Read-only printout of tomorrow's tool supply (docs/spec/KESTREL-MERGE-1223.md, F1).

Prints how many eligible, unused tool candidates the old list holds and how many the wider
supply adds. Writes nothing, calls no model. Usage from the repo root:
    py -3 scripts/research_supply.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factverse import ai_pipeline as ap  # noqa: E402
from factverse import gates  # noqa: E402
from factverse.intelligence import signal_engine  # noqa: E402


def usable(ranked: list) -> list:
    """The candidates the tool lane could try: its own screens, without the network probe."""
    return [c for c in ranked if c.get("kind") == "tool"
            and not gates.tool_unsuitable(c["title"])[0]
            and ap.tool_source_eligible(c.get("url", ""))]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ranked = [i for i in signal_engine.rank(limit=20) if not ap.too_many_failures(i["title"])]
    wide = ap.add_tools(ranked, signal_engine.tool_pool())
    old, new = usable(ranked), usable(wide)
    print(f"\nRanked list: {len(ranked)} items, {sum(c.get('kind') == 'tool' for c in ranked)} tool signals")
    print(f"Usable tool candidates: old {len(old)}, new {len(new)}")
    seen = {id(c) for c in old}
    for c in new:
        mark = "old" if id(c) in seen else "new"
        print(f"  {mark}  {c['fit_score']:5.1f}  {c['source']:<20} {c['score']:>7.0f}  {c['title'][:110]}")
    if len(new) < 2 * len(old):
        print("The wider supply is below 2x the old count.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
