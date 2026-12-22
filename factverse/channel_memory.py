"""One memory per channel plus one shared file (order 1223-YTGATE; idea: one memory per page and a
controller that signs off each video. No code or text was copied).

`state/memory_<channel>.jsonl` holds, one JSON line each:
  worked / failed  a group of our own videos that did clearly better or worse than comparable ones
  verdict          one line per finished video: the verdict and its reasons
`state/memory_shared.jsonl` holds the fixed rules every channel keeps, with the number of times
each was broken, and any lesson two channels have both learnt.

Every line carries its number, how many videos are behind it, a date and a video id. Code writes
the files after the nightly analytics snapshot; no model is asked. A lesson with fewer than
MIN_VIDEOS videos, or where even the better side has under learn.MIN_VIEWS (100) views in all, is
marked weak and never used. Reading and writing share one switch,
`channel_memory`; every function here fails soft.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import statistics
import sys
from pathlib import Path

from factverse import config as fv
from factverse import learn

MAX_LINES = 40
READ_LINES = 8
MIN_VIDEOS = 5                  # fewer = weak, never used
KEEP_VIDEOS = 3                 # fewer = coincidence, not even written down
RATIO = 2.0                     # median at least 2x (or at most half) of comparable videos ...
BEATS = 0.65                    # ... and wins (or loses) at least 65% of the single comparisons
SHARED = "state/memory_shared.jsonl"
CHANNEL = "state/memory_tooldojo.jsonl"     # the channel whose analytics this repo collects
FILES = (CHANNEL, SHARED)       # state_merge.FILES and publish.yml's stash list name both
_ORDER = {"rule": 0, "worked": 1, "failed": 2, "verdict": 3}


def channel_file(handle: str | None = None) -> str:
    slug = re.sub(r"[^a-z0-9]+", "", str(handle or fv.CHANNEL_HANDLE).lower()) or "channel"
    return f"state/memory_{slug}.jsonl"


# ============================================================ files
def _sound(d) -> bool:
    """A line every reader and the nightly rebuild can use. One wrong type in a hand-edited or merged
    file used to stop every later rebuild (1223-RVYT S8); such a line counts as absent."""
    def num(k):
        v = d.get(k)
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    if not isinstance(d, dict) or not isinstance(d.get("kind"), str) or d["kind"] not in _ORDER:
        return False
    text = ["key", "text", "date"] + {"rule": ["unit"], "verdict": ["unit", "why", "video"]}.get(d["kind"], [])
    scope = d.get("scope", [])
    return (all(isinstance(d.get(k), str) and d[k] for k in text) and num("number") and num("n")
            and (d["kind"] in ("rule", "verdict") or num("against"))
            and isinstance(scope, list) and all(isinstance(s, str) for s in scope)
            and all(isinstance(d.get(k, ""), str) for k in ("video", "updated")))


def parse(text: str | None) -> list[dict]:
    out = []
    for line in (text or "").splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if _sound(d):
            out.append(d)
    return out


def load(rel: str) -> list[dict]:
    try:
        raw = (fv.BASE / rel).read_bytes()
    except OSError:
        return []
    return parse(_text(raw))


def _text(raw: bytes) -> str:
    """The lines that are UTF-8: a bad byte costs its own line, not the file."""
    good = []
    for line in raw.split(b"\n"):
        try:
            good.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            continue
    return "\n".join(good)


def dump(lines: list[dict]) -> str:
    return "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)


def prune(lines: list[dict], cap: int = MAX_LINES) -> list[dict]:
    """At most `cap` lines, rules first. Weak lines go before strong ones, older before newer;
    a rule never goes."""
    lines = sorted(lines, key=lambda x: (x["kind"] != "rule", bool(x.get("weak")), _neg(x.get("date"))))[:cap]
    return sorted(lines, key=lambda x: (_ORDER[x["kind"]], bool(x.get("weak")), _neg(x.get("date")), x["key"]))


def _neg(day) -> int:
    """Newest first as an ascending key; a missing date is the oldest."""
    d = learn._date(day)
    return -d.toordinal() if d else 0


def merge(theirs: str | None, ours: str | None) -> str:
    """state_merge: the files are derived, so the side measured later wins whole."""
    a, b = parse(theirs), parse(ours)
    newest = lambda side: max((str(x.get("updated") or "") for x in side), default="")  # noqa: E731
    return dump(prune(b if newest(b) >= newest(a) else a))


# ============================================================ what the videos say
def videos(rows: list[dict], metrics: dict, today: dt.date) -> list[dict]:
    """Mature long videos with a measured view count, oldest first."""
    by_id = {learn.video_id(r.get("youtube_url")): r for r in rows
             if isinstance(r, dict) and r.get("status") == "PUBLISHED"}
    return [{**v, "row": by_id[v["id"]], "title": str(by_id[v["id"]].get("title") or ""),
             "views": metrics[v["id"]]["views"]}
            for v in learn.ledger_videos(rows)
            if v["id"] in metrics and v["id"] in by_id and (today - v["published"]).days >= learn.MATURE_DAYS]


def _groups(vids: list[dict]) -> dict[str, tuple[str, list[dict], list[dict]]]:
    """key -> (what it is, the group, comparable videos). A title trait is compared inside the
    formats it occurs in, or it would only repeat what the format already says."""
    from factverse.ai_pipeline import subject_terms
    out: dict[str, tuple] = {}
    for f in sorted({v["format"] for v in vids}):
        out[f"format:{f}"] = (f"{f} videos", [v for v in vids if v["format"] == f],
                              [v for v in vids if v["format"] != f])
    traits: dict[str, tuple] = {
        "title:number": ("a number in the title", lambda v: bool(re.search(r"\d", v["title"]))),
        "title:question": ("a question as the title", lambda v: "?" in v["title"]),
        "title:versus": ("an X vs Y title", lambda v: bool(re.search(r"\bvs\b", v["title"], re.I))),
        "title:short": ("a title of 6 words or fewer", lambda v: len(v["title"].split()) <= 6)}
    # tools are found by their own name, so a subject word is only a trait of the other formats
    talk = [v for v in vids if v["format"] != "tool"]
    for term in sorted({t for v in talk for t in subject_terms(v["title"])}):
        traits[f"subject:{term}"] = (f"the subject {term!r}", lambda v, t=term: v["format"] != "tool"
                                     and t in subject_terms(v["title"]))
    for key, (what, has) in traits.items():
        group = [v for v in vids if has(v)]
        formats = {v["format"] for v in group}
        out[key] = (what, group, [v for v in vids if v["format"] in formats and not has(v)])
    return out


def _wins(a: list[float], b: list[float]) -> float:
    """How often a video of `a` beats a video of `b` (a tie is half)."""
    return sum((x > y) + 0.5 * (x == y) for x in a for y in b) / (len(a) * len(b))


def lessons(vids: list[dict]) -> tuple[list[dict], set[str]]:
    """(the lines, every key that was measured). A measured key without a line is no longer true."""
    out, measured = [], set()
    for key, (what, group, rest) in _groups(vids).items():
        if len(group) < KEEP_VIDEOS or len(rest) < MIN_VIDEOS:
            continue
        measured.add(key)
        a, b = [v["views"] for v in group], [v["views"] for v in rest]
        med, other, wins = statistics.median(a), statistics.median(b), _wins(a, b)
        if med >= RATIO * max(other, 1) and wins >= BEATS:
            kind, better, shown = "worked", a, max(group, key=lambda v: v["views"])
        elif other >= RATIO * max(med, 1) and wins <= 1 - BEATS:
            kind, better, shown = "failed", b, min(group, key=lambda v: (v["views"], v["published"]))
        else:
            continue
        out.append({"key": key, "kind": kind, "text": what, "number": round(med, 1), "against": round(other, 1),
                    "unit": "median views", "n": len(group),
                    "weak": len(group) < MIN_VIDEOS or sum(better) < learn.MIN_VIEWS,
                    "date": max(v["published"] for v in group).isoformat(), "video": shown["id"],
                    "scope": sorted({v["format"] for v in group})})
    return out, measured


# ============================================================ rules and verdicts
# The rule is fixed; its number is how often the ledger shows it broken, counted anew each night.
RULES = (
    ("rule:limit", "Say one requirement or limit from the tool's own README in the opening (scene 1 or 2).",
     "scripts stopped for it", ("tool",),
     lambda r: r.get("status") == "OPENING_BLOCKED" and "limitation_missing" in ((r.get("opening") or {}).get("failures") or []),
     lambda r: isinstance(r.get("opening"), dict)),
    ("rule:facts", "State only numbers and claims that stand in the source; leave the rest out.",
     "scripts stopped for it", (), lambda r: r.get("status") == "FACTCHECK_BLOCKED",
     lambda r: r.get("status") in ("FACTCHECK_BLOCKED", "PUBLISHED")),
    ("rule:advice", "Report, never advise, on money, health, law or politics.",
     "scripts stopped for it", (), lambda r: r.get("status") == "ADVICE_BLOCKED",
     lambda r: r.get("status") in ("ADVICE_BLOCKED", "PUBLISHED")),
)


def rules(rows: list[dict]) -> list[dict]:
    out = []
    for key, text, unit, scope, broken, judged in RULES:
        hit, seen = [r for r in rows if broken(r)], [r for r in rows if judged(r)]
        passed = [learn.video_id(r.get("youtube_url")) for r in seen if r.get("status") == "PUBLISHED"]
        if hit:
            out.append({"key": key, "kind": "rule", "text": text, "number": len(hit), "unit": unit,
                        "n": len(seen), "weak": len(seen) < MIN_VIDEOS, "date": str(hit[-1].get("timestamp"))[:10],
                        "video": next((v for v in reversed(passed) if v), ""), "scope": list(scope)})
    return out


def verdict(row: dict, metrics: dict, medians: dict[str, float], today: dt.date) -> dict | None:
    """The sign-off line of one finished video: a word, then why."""
    vid, day = learn.video_id(row.get("youtube_url")), learn._date(row.get("publish_at") or row.get("timestamp"))
    if not vid or not day:
        return None
    fmt, why = str(row.get("format") or "-"), []
    op = row.get("opening") if isinstance(row.get("opening"), dict) else None
    if op:
        why.append("opening passed" + (f" on try {op['attempts']}" if learn._num(op.get("attempts")) > 1 else "")
                   if op.get("passed") else "opening check failed")
    parts = ((row.get("confidence") or {}).get("components") or {}) if isinstance(row.get("confidence"), dict) else {}
    low = [f"{k} {v:.2f}" for k, v in parts.items() if isinstance(v, (int, float)) and v < 0.6]
    why.append("low marks: " + ", ".join(low) if low else "all checks at 0.60 or more" if parts else "no marks recorded")
    if row.get("claims_fixed"):
        why.append(f"{len(row['claims_fixed'])} claim(s) corrected")
    word, views, age = "new", (metrics.get(vid) or {}).get("views"), (today - day).days
    base = medians.get(fmt)
    if views is not None and age >= learn.MATURE_DAYS and base:
        # twice a tiny median is still nobody watching: good also needs learn.MIN_VIEWS
        word = ("good" if views >= max(RATIO * base, learn.MIN_VIEWS)
                else "weak" if views * RATIO <= base else "usual")
        why.insert(0, f"{views / base:.1f}x the {fmt} median of {base:g}")
    # until a video has been measured its number is the confidence score it was published with
    score = learn._num((row.get("confidence") or {}).get("score")) if isinstance(row.get("confidence"), dict) else 0.0
    number, unit = (int(views), "views") if views is not None else (round(score, 2), "confidence, views not measured yet")
    return {"key": f"verdict:{vid}", "kind": "verdict", "text": f"{word}: {str(row.get('title') or '')[:70]}",
            "why": "; ".join(why), "number": number, "unit": unit, "n": 1, "weak": True,
            "date": day.isoformat(), "video": vid, "scope": [fmt]}


# ============================================================ the nightly update
def build(rows: list[dict], metrics: dict, today: dt.date, old: list[dict]) -> list[dict]:
    """The channel file: fresh lessons and verdicts, plus old lessons the data can no longer
    measure (they keep their own date). An old lesson that WAS measured and failed is dropped."""
    vids = videos(rows, metrics, today)
    fresh, measured = lessons(vids)
    medians = {f: statistics.median(v["views"] for v in vids if v["format"] == f) for f in {v["format"] for v in vids}}
    signed = [verdict(r, metrics, medians, today) for r in rows if isinstance(r, dict) and r.get("status") == "PUBLISHED"]
    new = [dict(x, updated=today.isoformat()) for x in fresh + [v for v in signed if v]]
    keys = {x["key"] for x in new} | measured
    return prune(new + [x for x in old if x["key"] not in keys and x["kind"] in ("worked", "failed")])


def build_shared(rows: list[dict], today: dt.date, old: list[dict], channels: list[list[dict]]) -> list[dict]:
    """The shared file: the rules, plus every strong lesson at least two channels hold."""
    new = [dict(x, updated=today.isoformat()) for x in rules(rows)]
    held: dict[tuple, list[dict]] = {}
    for lines in channels:
        for x in lines:
            if x["kind"] in ("worked", "failed") and not x.get("weak"):
                held.setdefault((x["key"], x["kind"]), []).append(x)
    for same in held.values():
        if len(same) >= 2:
            new.append(dict(max(same, key=lambda x: x["n"]), n=sum(x["n"] for x in same), channels=len(same)))
    keys = {x["key"] for x in new}
    return prune(new + [x for x in old if x["key"] not in keys])


def update(today: dt.date | None = None, runs_path: Path | None = None, analytics_path: Path | None = None) -> dict:
    """Write both files from the present records. {file: lines}."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    rows, metrics = learn.read_runs(runs_path), learn.latest_metrics(analytics_path)
    mine = channel_file()
    out = {mine: build(rows, metrics, today, load(mine))}
    others = [load(f"state/{p.name}") for p in sorted((fv.BASE / "state").glob("memory_*.jsonl"))
              if f"state/{p.name}" not in (mine, SHARED)]
    out[SHARED] = build_shared(rows, today, load(SHARED), [out[mine]] + others)
    for rel, lines in out.items():
        path = fv.BASE / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dump(lines), encoding="utf-8", newline="\n")
    return out


# ============================================================ reading
def say(x: dict, ids: bool = True) -> str:
    """One line as a person reads it; the writer gets it without the video id. The number and the
    count behind it are always there."""
    if x["kind"] == "rule":
        return (f"RULE: {x['text']} ({x['number']} of {x['n']} {x['unit']}, last {x['date']}"
                + (f", passed by {x['video']}" if ids and x.get("video") else "") + ")")
    if x["kind"] == "verdict":
        return f"VERDICT {x['text']} ({x['number']} {x['unit']}, 1 video, {x['date']}, {x['video']}) - {x['why']}"
    return (f"{x['kind'].upper()}{' (weak, not used)' if x.get('weak') else ''}: {x['text']} - median {x['number']:g} views "
            f"against {x['against']:g} ({x['n']} videos, to {x['date']}" + (f", e.g. {x['video']}" if ids else "") + ")")


def _strong(fmt: str, choosing: bool = False) -> list[dict]:
    """The usable lines for one format, rules first: strong ones whose scope holds it. How whole
    formats did only matters while a topic is being chosen (`choosing`), not to a script."""
    try:
        if not fv.flag("channel_memory", False):
            return []
        lines = [x for rel in (SHARED, channel_file()) for x in load(rel)]
        return [x for x in lines if x["kind"] != "verdict" and not x.get("weak") and learn._num(x.get("n")) >= MIN_VIDEOS
                and (choosing if x["key"].startswith("format:") else not x.get("scope") or fmt in x["scope"])]
    except Exception as e:  # noqa: BLE001 - memory must never cost the day
        print(f"  ⚠️ channel memory not read: {type(e).__name__}")
        return []


def prompt_block(fmt: str, choosing: bool = False) -> str:
    """At most READ_LINES lines for a prompt, or "" (switch off, no file, nothing strong)."""
    try:
        said = [say(x, ids=False) for x in _strong(fmt, choosing)[:READ_LINES]]
    except Exception as e:  # noqa: BLE001 - a hand-edited line must not cost the day
        print(f"  ⚠️ channel memory not read: {type(e).__name__}")
        return ""
    if not said:
        return ""
    print(f"  🧠 Channel memory: {len(said)} line(s) for the {fmt} lane")
    return ("\nCHANNEL MEMORY (measured on our own videos. Use it to choose and shape; never quote these "
            "numbers):\n- " + "\n- ".join(said) + "\n")


def avoid_last(ideas: list, fmt: str, terms) -> list:
    """Topic proposals with a subject that failed here moved behind the others; `terms` gives the
    subject words of a title. Never removes one, never raises."""
    try:
        failed = {x["key"].split(":", 1)[1] for x in _strong(fmt)
                  if x["kind"] == "failed" and x["key"].startswith("subject:")}
        return sorted(ideas, key=lambda t: bool(failed & terms(t.get("title_idea", ""))) if isinstance(t, dict) else False)
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ channel memory not used: {type(e).__name__}")
        return ideas


def main() -> int:
    """`python -m factverse.channel_memory`: update and print. Always 0."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if fv.flag("channel_memory", False):
            for rel, lines in update().items():
                print(f"  🧠 {rel}: {len(lines)} line(s)")
                for x in lines:
                    print("     " + say(x))
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ channel memory not updated: {type(e).__name__}: {e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
