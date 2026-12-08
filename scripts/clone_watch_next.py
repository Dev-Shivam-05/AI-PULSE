"""
Give every public or scheduled clone long its "Watch next" line (growth C4).

    py -3 -X utf8 scripts/clone_watch_next.py                 # preview only
    py -3 -X utf8 scripts/clone_watch_next.py --apply         # write, then read back

Each channel is read and written with its own token. Only the description changes: title,
tags, category and languages are sent back as they are, and status (the publish time) is not
part of the request. A video that already has the line is left alone. The link goes to a long
that is public before this one is: for a video already public, to one public now.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from factverse import watch_next as wn  # noqa: E402

CHANNELS_ROOT = Path("E:/House/E/YOUTUBE/AI-PULSE-clones/channels")
CHANNELS = ("cl-space", "cl-history", "cl-world")
KEEP = ("title", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage")


def youtube(cid: str):
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    with open(CHANNELS_ROOT / cid / "youtube_token.pickle", "rb") as f:
        creds = pickle.load(f)          # our own file, written by our own OAuth step
    if not creds.valid and creds.refresh_token:
        creds.refresh(Request())        # in memory only
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def plan(longs: list, now: str) -> list:
    """PURE. (video, target) pairs: the target is public before the video is."""
    out = []
    for v in sorted(longs, key=lambda v: v["public_at"]):
        public_by = max(str(v["public_at"])[:19], now[:19])
        out.append((v, wn.pick(v["title"], longs, public_by, exclude=v["id"])))
    return out


def new_snippet(snippet: dict, description: str) -> dict:
    """PURE. The snippet videos.update needs: everything kept, the description replaced."""
    out = {k: snippet[k] for k in KEEP if k in snippet}
    out["description"] = description
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "logs" / "watch_next.json"))
    a = ap.parse_args(argv)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    results, failed = [], 0
    for cid in CHANNELS:
        yt = youtube(cid)
        longs = wn.channel_longs(yt)
        print(f"\n{cid}: {len(longs)} long videos (public or scheduled)")
        for v, target in plan(longs, now):
            item = yt.videos().list(part="snippet", id=v["id"]).execute()["items"][0]
            old = item["snippet"].get("description", "")
            if wn.MARK in old:
                state, new = "already", old
            elif not target:
                state, new = "no earlier video", old
            else:
                new = wn.add_line(old, target["id"])
                state = "would set" if new != old else "no room"
            if a.apply and state == "would set":
                try:
                    yt.videos().update(part="snippet", body={
                        "id": v["id"], "snippet": new_snippet(item["snippet"], new)}).execute()
                    back = yt.videos().list(part="snippet,status", id=v["id"]).execute()["items"][0]
                    ok = target["id"] in back["snippet"].get("description", "")
                    state = "SET" if ok else "NOT READ BACK"
                    failed += not ok
                except Exception as e:  # noqa: BLE001 — report and go on to the next video
                    state, failed = f"FAILED {type(e).__name__}: {str(e)[:160]}", failed + 1
            row = {"channel": cid, "id": v["id"], "public_at": v["public_at"], "state": state,
                   "next": target["id"] if target else "", "title": v["title"],
                   "next_title": target["title"] if target else ""}
            results.append(row)
            print(f"  {v['id']} {v['public_at'][:16]} {state:<10} -> {row['next']:<11} "
                  f"{v['title'][:40]!r} -> {row['next_title'][:40]!r}")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\n{len(results)} videos, {failed} failed, written to {a.out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
