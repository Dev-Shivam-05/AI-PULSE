"""Shows how a clone channel would choose its next topic. Makes no video, uploads nothing, stores nothing.

    py -3 -X utf8 scripts/clone_topics_check.py cl-space
    py -3 -X utf8 scripts/clone_topics_check.py cl-space --records E:/House/E/YOUTUBE/AI-PULSE-clones
    py -3 -X utf8 scripts/clone_topics_check.py cl-space --offline

Two model calls: the choice with the switch off (today's), then the scored list with it on, whatever
the channel file says. The channel's records and keys are read from --records (default: this checkout)
and worked on as a copy in a temp folder. --offline asks Wikimedia nothing: no scores, and every
proposal counts as having an article. Without it: about 10 requests, stopping at the first refusal.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

COPIED = {"state": ("runs.jsonl", "release.jsonl", "failed_topics.json", "analytics.jsonl"),
          "channels": ("used_topics.json", "used_urls.json")}


def copy_records(cid: str, records: Path, to: Path) -> None:
    for part, names in COPIED.items():
        (to / part).mkdir(parents=True, exist_ok=True)
        for n in names:
            if (records / part / cid / n).exists():
                shutil.copyfile(records / part / cid / n, to / part / n)


def check(cid: str, records: Path, work: Path, offline: bool) -> dict:
    from scripts import clone_run
    env = clone_run.channel_env(cid, dict(os.environ), clone_run.own_keys(cid, records))
    os.environ.update(env)
    from factverse import config as fv      # after FV_CHANNEL: the config is built at import
    if fv.CHANNEL_ID != cid:
        raise RuntimeError("the config was loaded for another channel; run this script on its own")
    copy_records(cid, records, work)
    fv.STATE, fv.DATA = work / "state", work / "channels"
    from factverse import ai_pipeline as ap, clone_memory, clone_topics
    if offline:
        def down(*a, **k):
            raise clone_topics.SourceDown("offline run")
        clone_topics._get = down
        ap.sources.wiki_extract = lambda t: ("(offline)", f"https://en.wikipedia.org/wiki/{t.replace(' ', '_')}")
    os.environ["TOPIC_SUPPLY"] = "0"
    today = ap.pick_evergreen_topic([])
    os.environ["TOPIC_SUPPLY"] = "1"
    memory, listed, order = clone_memory.update(), [], clone_topics.order

    def seen(topics, used_urls=None):
        listed.extend(order(topics, used_urls))
        return list(listed)
    clone_topics.order = seen
    try:
        new = ap.pick_evergreen_topic([])
    finally:
        clone_topics.order = order
    return {"today": today, "new": new, "list": listed, "memory": [clone_memory.say(x) for x in memory]}


def show(cid: str, r: dict) -> None:
    title = lambda t: t["title_idea"] if t else "none"  # noqa: E731
    print(f"\n== {cid}\nswitch off (today's code): {title(r['today'])}\nswitch on:                 {title(r['new'])}\n")
    for i, t in enumerate(r["list"][:10], 1):
        d = t.get("_demand")
        print(f"{i:>2}. " + (f"{d['score']:.2f} ({d['readers']:.0f} a day, {d['article']})" if d else "no score")
              + f"  {t['title_idea']}")
    print(f"\nmemory, {len(r['memory'])} line(s):")
    for x in r["memory"]:
        print("  " + x)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="show a clone channel's topic choice, scored")
    p.add_argument("channel", choices=("cl-history", "cl-space", "cl-world"))
    p.add_argument("--records", type=Path, default=ROOT)
    p.add_argument("--offline", action="store_true")
    a = p.parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        show(a.channel, check(a.channel, a.records, Path(tmp), a.offline))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
