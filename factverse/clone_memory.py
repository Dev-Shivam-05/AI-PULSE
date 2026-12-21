"""One memory per clone channel (order 1223-YTCLONES).

`state/<id>/memory.jsonl`, one JSON line each, at most 40:
  worked / failed  a subject whose videos did clearly better or worse than the channel's others
  video            one line per finished long video: what became of it and why

A channel only ever opens the file inside its own state folder (config.STATE), so two channels cannot
share one. Code writes it after each run; no model is asked. Lessons need measured views
(`state/<id>/analytics.jsonl`, which nothing collects for the clones yet): without them the file is the
video list and no more. A lesson with under 5 videos, or under 100 views on its better side, is weak
and never used. Switch: `topic_supply`, the same one as clone_topics. Every function fails soft.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import statistics
import sys
from pathlib import Path

from factverse import clone_topics
from factverse import config as fv
from factverse import learn

MAX_LINES = 40
READ_LINES = 8
MIN_VIDEOS = 5                  # fewer = weak, never used
KEEP_VIDEOS = 3                 # fewer = not written down
RATIO = 2.0                     # a median at least twice, or at most half, that of the other videos
KINDS = ("worked", "failed", "video")


def path() -> Path:
    if not fv.CHANNEL_ID:
        raise RuntimeError("clone_memory is for a clone channel (FV_CHANNEL)")
    return fv.STATE / "memory.jsonl"


def _sound(d) -> bool:
    """A line every reader can use; one with a wrong type counts as absent (1223-YTFIX S8)."""
    def num(k):
        v = d.get(k)
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    return (isinstance(d, dict) and isinstance(d.get("kind"), str) and d["kind"] in KINDS
            and all(isinstance(d.get(k), str) and d[k] for k in ("key", "text", "date")) and num("n")
            and (num("number") or (d["kind"] == "video" and d.get("number") is None))
            and (num("against") if d["kind"] != "video" else True))


def load() -> list[dict]:
    """The channel's lines; [] when the file is missing or locked. A bad line costs only itself."""
    try:
        raw = path().read_bytes()
    except (OSError, RuntimeError):
        return []
    out = []
    for line in raw.split(b"\n"):
        try:
            d = json.loads(line.decode("utf-8"))
        except ValueError:              # not UTF-8 or not JSON
            continue
        if _sound(d):
            out.append(d)
    return out


def prune(lines: list[dict]) -> list[dict]:
    """At most MAX_LINES: usable lessons stay longest, then the newest lines."""
    newest = sorted(lines, key=lambda x: (str(x.get("date") or ""), str(x["key"])), reverse=True)
    keep = sorted(newest, key=lambda x: x["kind"] == "video" or bool(x.get("weak")))[:MAX_LINES]
    return sorted(keep, key=lambda x: KINDS.index(x["kind"]))


# ============================================================ lessons
def lessons(rows: list[dict], metrics: dict, today: dt.date, terms) -> list[dict]:
    """Subjects of mature, measured videos against the channel's other ones. `terms` gives the
    subject words of a title."""
    vids = []
    for r in rows:
        vid, day = learn.video_id(r.get("youtube_url")), learn._date(r.get("publish_at") or r.get("timestamp"))
        if (r.get("status") == "PUBLISHED" and vid in metrics and day
                and (today - day).days >= learn.MATURE_DAYS):
            vids.append({"id": vid, "day": day, "views": metrics[vid]["views"], "terms": terms(str(r.get("title") or ""))})
    out = []
    for term in sorted({t for v in vids for t in v["terms"]}):
        a, b = [v for v in vids if term in v["terms"]], [v for v in vids if term not in v["terms"]]
        if len(a) < KEEP_VIDEOS or len(b) < MIN_VIDEOS:
            continue
        med, other = (statistics.median(v["views"] for v in g) for g in (a, b))
        if med >= RATIO * max(other, 1):
            kind, better = "worked", a
        elif other >= RATIO * max(med, 1):
            kind, better = "failed", b
        else:
            continue
        out.append({"key": f"subject:{term}", "kind": kind, "text": f"the subject {term!r}", "number": med,
                    "against": other, "n": len(a), "date": max(v["day"] for v in a).isoformat(),
                    "video": max(a, key=lambda v: v["views"])["id"],
                    "weak": len(a) < MIN_VIDEOS or sum(v["views"] for v in better) < learn.MIN_VIEWS})
    return out


# ============================================================ the video list
def videos(rows: list[dict], metrics: dict, releases: list[dict], made: list[dict]) -> list[dict]:
    """One line per finished long video: from the ledger, with the release gate's last word on it, and
    from `made_topics`. `number` is measured views, or None: never a guess."""
    last = {r["video_id"]: r for r in releases if isinstance(r, dict) and r.get("video_id")}
    out: dict[str, dict] = {}
    for r in rows:
        vid = learn.video_id(r.get("youtube_url"))
        if r.get("status") != "PUBLISHED" or not vid:
            continue
        gate = last.get(vid) or {}
        why = "; ".join(str(w) for w in gate.get("reasons") or []) or str(gate.get("detail") or "no release record")
        out[vid] = {"text": str(r.get("title") or "")[:80], "state": str(gate.get("action") or "unknown").replace("_", " "),
                    "why": why[:160], "date": str(r.get("timestamp") or "")[:10]}
    for m in made:
        if m.get("video"):
            out.setdefault(str(m["video"]), {
                "text": str(m.get("title") or "")[:80], "state": "scheduled",
                "why": "made outside this pipeline", "date": str(m.get("date") or "")[:10]})
    return [{"key": f"video:{vid}", "kind": "video", **x, "video": vid, "n": 1, "weak": True,
             "number": int(metrics[vid]["views"]) if vid in metrics else None} for vid, x in out.items()]


# ============================================================ writing
def _soft(read, empty):
    try:
        return read()
    except (OSError, ValueError):       # a new channel has neither file
        return empty


def update(today: dt.date | None = None) -> list[dict]:
    from factverse import clone_release
    from factverse.ai_pipeline import subject_terms
    today = today or dt.datetime.now(dt.timezone.utc).date()
    rows = _soft(lambda: learn.read_runs(fv.STATE / "runs.jsonl"), [])
    metrics = _soft(lambda: learn.latest_metrics(fv.STATE / "analytics.jsonl"), {})
    log = _soft(lambda: clone_release.read_log(fv.STATE / "release.jsonl"), [])
    lines = prune(lessons(rows, metrics, today, subject_terms) + videos(rows, metrics, log, clone_topics.made_rows()))
    tmp = path().with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8", newline="\n")
    tmp.replace(path())                 # a power cut leaves the old file, not half a new one
    return lines


# ============================================================ reading
def say(x: dict, ids: bool = True) -> str:
    if x["kind"] == "video":
        seen = "views not measured" if x.get("number") is None else f"{x['number']} views"
        return f"VIDEO {x['text']} ({seen}, {x['date']}, {x['video']}) - {x.get('state')}: {x.get('why')}"
    return (f"{x['kind'].upper()}{' (weak, not used)' if x.get('weak') else ''}: {x['text']} - median {x['number']:g} views "
            f"against {x['against']:g} ({x['n']} videos, to {x['date']}" + (f", e.g. {x['video']}" if ids else "") + ")")


def _strong() -> list[dict]:
    if not clone_topics.enabled():
        return []
    return [x for x in load() if x["kind"] != "video" and not x.get("weak") and learn._num(x.get("n")) >= MIN_VIDEOS]


def prompt_block() -> str:
    """At most READ_LINES usable lessons for a prompt, or ""."""
    try:
        said = [say(x, ids=False) for x in _strong()[:READ_LINES]]
    except Exception as e:  # noqa: BLE001 - a hand-edited line must not cost the day
        print(f"  ⚠️ channel memory not read: {type(e).__name__}")
        return ""
    if not said:
        return ""
    return ("\nCHANNEL MEMORY (measured on our own videos. Use it to choose and shape; never quote these "
            "numbers):\n- " + "\n- ".join(said) + "\n")


def failed_last(topics: list, terms) -> list:
    """Proposals on a subject that failed here moved behind the others. Never removes one."""
    try:
        failed = {x["key"].split(":", 1)[1] for x in _strong() if x["kind"] == "failed"}
        return sorted(topics, key=lambda t: bool(failed & terms(str(t.get("title_idea") or ""))))
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ channel memory not used: {type(e).__name__}")
        return topics


def main() -> int:
    """`FV_CHANNEL=<id> python -m factverse.clone_memory`: rewrite and print. Always 0."""
    try:
        if clone_topics.enabled():
            lines = update()
            print(f"  🧠 memory of {fv.CHANNEL_ID}: {len(lines)} line(s)")
            for x in lines:
                print("     " + say(x))
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ channel memory not updated: {type(e).__name__}: {e}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
