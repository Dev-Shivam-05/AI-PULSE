"""F4 of docs/spec/KESTREL-MERGE-1223.md: neighbours of a tool video that is winning.

When one of our own tool videos does about three times the tool median, the repos closest to
it (ports, forks, alternatives with the same name) are what the same viewers search for next.
Reads the ledger and the nightly analytics snapshot that already exist; stores nothing.
Kill switch: `winner_followups`.
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from factverse import config as fv
from factverse import learn
from factverse.intelligence import signal_engine, sources

WINNER_MAX_AGE_DAYS = 21
WINNER_MIN_VIEWS = 300          # about 3x the tool median of 115
RELATED_MIN_STARS = 50
RELATED_MAX = 5
SOURCE = "winner/related"
_REPO = re.compile(r"https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$")


def newest_winner(rows: list[dict], metrics: dict, today: dt.date) -> dict | None:
    """The most recently published tool video that is young enough and has the views and a
    GitHub source: {"id", "views", "published", "title", "url"}."""
    by_id = {learn.video_id(r.get("youtube_url")): r for r in rows if isinstance(r, dict)}
    best = None
    for v in learn.ledger_videos(rows):
        age = (today - v["published"]).days
        views = (metrics.get(v["id"]) or {}).get("views", 0)
        row = by_id.get(v["id"]) or {}
        url = str(row.get("source_url") or "")
        if (v["format"] != "tool" or not 0 <= age <= WINNER_MAX_AGE_DAYS
                or views < WINNER_MIN_VIEWS or not _REPO.match(url)):
            continue
        if best is None or v["published"] >= best["published"]:
            best = {"id": v["id"], "views": int(views), "published": v["published"],
                    "title": str(row.get("title") or ""), "url": url}
    return best


def query_words(url: str) -> str:
    """'https://github.com/o/gpu-unlock' -> 'gpu unlock'."""
    m = _REPO.match(str(url or ""))
    return " ".join(w for w in re.split(r"[-_.]+", m.group(2)) if w) if m else ""


def related(winner: dict) -> list[dict]:
    """At most RELATED_MAX repos that share the winner's name, most stars first, after the
    ranker's own filters (AI keyword, covered topics, covered URLs)."""
    words = query_words(winner["url"])
    if not words:
        return []
    found = sources.github_search(f"{words} in:name,description stars:>{RELATED_MIN_STARS}", SOURCE, 20)
    mine = signal_engine.url_key(winner["url"])
    found = [c for c in signal_engine.score(found) if signal_engine.url_key(c["url"]) != mine]
    found.sort(key=lambda c: c["score"], reverse=True)
    return found[:RELATED_MAX]


def items(today: dt.date | None = None, runs_path: Path | None = None,
          analytics_path: Path | None = None) -> list[dict]:
    """build_script's seam: the newest winner's neighbours, else []. Never raises."""
    try:
        if not fv.flag("winner_followups", False):
            return []
        win = newest_winner(learn.read_runs(runs_path), learn.latest_metrics(analytics_path),
                            today or dt.datetime.now(dt.timezone.utc).date())
        if not win:
            print("  🏆 No winning tool video in the last 21 days.")
            return []
        out = related(win)
        print(f"  🏆 Winner {win['id']} ({win['views']} views, {win['published']}): "
              f"{win['title'][:60]!r} -> {len(out)} related repo(s)")
        for c in out:
            print(f"      {c['score']:>6.0f} stars  {c['title'][:100]}")
        return out
    except Exception as e:  # noqa: BLE001 - a bonus candidate must never cost the day
        print(f"  ⚠️ winner neighbours skipped: {type(e).__name__}: {e}")
        return []


if __name__ == "__main__":
    items()
