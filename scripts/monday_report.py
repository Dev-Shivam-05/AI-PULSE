"""A1-1206b: the Monday report (docs/strategy/MONETIZATION-1206.md sections 5, 6 and 8).

    py -3 scripts/monday_report.py                 # git fetch, read origin/main, write the report
    py -3 scripts/monday_report.py --no-fetch      # use what was last fetched
    py -3 scripts/monday_report.py --jsonl state/analytics.jsonl --runs state/runs.jsonl

Reads ONLY data that already exists: the Analytics collector's snapshots and the run ledger,
which CI commits to main every day. No login, no API call, no LLM. `git fetch` of the public
repo needs no credentials; when it fails the report says so and uses the last fetched copy.

Writes output/reports/monday-<date>.md and .html (gitignored: channel numbers are never
committed) and prints the markdown. Registered as a weekly BelowNormal task by
scripts/monday_report.ps1.

Every number is read from a snapshot or computed from one; anything the data does not hold is
printed as "not collected", never estimated silently.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import html
import importlib.util
import json
import statistics
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from factverse import demand  # noqa: E402  (pure module: no config side effects needed)

IST = _dt.timezone(_dt.timedelta(hours=5, minutes=30))
# Plan section 5 (weekly targets), ToolDojo rows. (checkpoint, qualified h/week, net subs/week,
# median 7-day views per new tutorial). "Now" is the 5 Dec baseline the plan was written from.
TARGETS = (
    ("now (5 Dec)", None, 15.4, 1.75, 88),
    ("week 2", _dt.date(2026, 12, 21), 20, 3, 50),
    ("week 4", _dt.date(2027, 1, 2), 35, 5, 100),
    ("week 8", _dt.date(2027, 1, 30), 60, 10, 150),
)
READINESS_END = _dt.date(2027, 12, 31)        # plan section 5: "best value before 31 Dec 2027"
NEW_VIDEO_DAYS = 35                           # "new video": published in the last 5 weeks


# ------------------------------------------------------------------ inputs
def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(BASE), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=180)


def read_text(git_ref: str | None, rel: str, local: Path | None) -> str:
    if local is not None:
        return local.read_text(encoding="utf-8")
    p = _git("show", f"{git_ref}:{rel}")
    if p.returncode != 0:
        raise RuntimeError(f"git show {git_ref}:{rel} failed: {p.stderr.strip()[:200]}")
    return p.stdout


def jsonl(text: str) -> list[dict]:
    out = []
    for ln in text.splitlines():
        try:
            d = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out


def _ypp_gap():
    spec = importlib.util.spec_from_file_location("ypp_gap", BASE / "scripts" / "ypp_gap.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ numbers
def _num(v) -> float:
    return demand._num(v)


def _col(snap: dict, name: str, default: int) -> int:
    hdr = snap.get("channel_headers") or []
    return hdr.index(name) if name in hdr else default


def channel_numbers(snap: dict) -> dict:
    """The newest snapshot's 28-day window, split into the plan's three weekly numbers."""
    ns = (snap.get("north_star") or {}).get("by_type") or {}
    vod = _num((ns.get("videoOnDemand") or {}).get("minutes"))
    live = _num((ns.get("liveStream") or {}).get("minutes"))
    shorts = _num((ns.get("shorts") or {}).get("minutes"))
    days = [r for r in snap.get("channel_days") or [] if isinstance(r, list)]
    i_min, i_subs, i_views = (_col(snap, "estimatedMinutesWatched", 2),
                              _col(snap, "subscribersGained", 5), _col(snap, "views", 1))
    last7, last14 = days[-7:], days[-14:]

    def total(rows, i):
        return sum(_num(r[i]) for r in rows if len(r) > i)
    all_min = total(days, i_min)
    qual_share = (vod + live) / all_min if all_min else 0.0
    views28 = total(days, i_views)
    subs28 = total(days, i_subs)
    return {
        "window": [(snap.get("north_star") or {}).get("start"), (snap.get("north_star") or {}).get("end")],
        "days_from": days[0][0] if days else None, "days_to": days[-1][0] if days else None,
        "qual_h_28d": (vod + live) / 60, "live_h_28d": live / 60, "shorts_h_28d": shorts / 60,
        "qual_h_week": (vod + live) / 60 / 4,
        "subs_7d": total(last7, i_subs), "subs_28d": subs28, "views_28d": views28,
        "subs_per_1000_views": (subs28 / views28 * 1000) if views28 else None,
        # 14-day rate for the readiness score: channel minutes x the window's qualified share
        "qual_h_per_day_14d": (total(last14, i_min) * qual_share / 60 / len(last14)) if last14 else 0.0,
        "subs_per_day_14d": (total(last14, i_subs) / len(last14)) if last14 else 0.0,
    }


def _vid(url) -> str:
    return demand._vid(url)


def new_video_table(snaps: list[dict], rows: list[dict], today: _dt.date) -> dict:
    """Per format: median first-7-day watch HOURS and VIEWS of long-forms published in the
    last NEW_VIDEO_DAYS days whose 7-day record is complete (age_bands, v3-M.1)."""
    ages: dict[str, dict] = {}
    for s in snaps:
        for vid, rec in (s.get("age_bands") or {}).items() if isinstance(s.get("age_bands"), dict) else []:
            if isinstance(rec, dict):
                ages[vid] = rec
    fmt = {_vid(r.get("youtube_url")): str(r.get("format") or "?") for r in rows
           if isinstance(r, dict) and r.get("status") == "PUBLISHED" and _vid(r.get("youtube_url"))}
    acc: dict[str, list[tuple[float, float]]] = {}
    pending = 0
    for vid, rec in ages.items():
        try:
            pub = _dt.date.fromisoformat(str(rec.get("published"))[:10])
        except ValueError:
            continue
        if (today - pub).days > NEW_VIDEO_DAYS or vid not in fmt:
            continue
        p7 = ((rec.get("perf") or {}).get("7d") or {})
        if not p7.get("complete"):
            pending += 1
            continue
        acc.setdefault(fmt[vid], []).append((_num(p7.get("minutes")) / 60, _num(p7.get("views"))))
    out = {f: {"n": len(v), "median_h": statistics.median(x[0] for x in v),
               "median_views": statistics.median(x[1] for x in v)} for f, v in acc.items()}
    return {"by_format": out, "pending": pending}


def lane_mix(rows: list[dict], today: _dt.date, days: int = 7) -> dict:
    """Published long-forms of the last `days` days by format (the tool_first KPI)."""
    out: dict[str, int] = {}
    for r in rows:
        if not (isinstance(r, dict) and r.get("status") == "PUBLISHED"):
            continue
        try:
            d = _dt.date.fromisoformat(str(r.get("publish_at") or r.get("timestamp"))[:10])
        except ValueError:
            continue
        if 0 <= (today - d).days < days:
            f = str(r.get("format") or "?")
            out[f] = out.get(f, 0) + 1
    return out


def readiness(subs_now: float, hours365_now: float, subs_per_day: float, hours_per_day: float,
              today: _dt.date, end: _dt.date = READINESS_END) -> tuple[float, _dt.date]:
    """Plan section 5: best 100 x min(subs/500, hours/3000) before `end` at the 14-day rate
    (old hours leave the window evenly, as in ypp_gap)."""
    best, best_day = 0.0, today
    for d in range(0, (end - today).days + 1):
        window = hours365_now * max(0.0, 1 - d / 365) + hours_per_day * min(d, 365)
        v = 100 * min((subs_now + subs_per_day * d) / 500, window / 3000, 1.0)
        if v > best:
            best, best_day = v, today + _dt.timedelta(days=d)
    return best, best_day


def next_checkpoint(today: _dt.date):
    for row in TARGETS[1:]:
        if row[1] >= today:
            return row
    return TARGETS[-1]


# ------------------------------------------------------------------ report
def _f(v, nd=1, none="not collected") -> str:
    if v is None:
        return none
    return f"{v:,.{nd}f}"


def build(snaps: list[dict], rows: list[dict], today: _dt.date, subs_now: float,
          hours365_now: float, notes: list[str]) -> str:
    snap = next((s for s in reversed(snaps) if s.get("north_star")), snaps[-1] if snaps else {})
    ch = channel_numbers(snap)
    nv = new_video_table(snaps, rows, today)
    mix = lane_mix(rows, today)
    cp = next_checkpoint(today)
    tool_med = (nv["by_format"].get("tool") or {}).get("median_views")
    score, score_day = readiness(subs_now, hours365_now, ch["subs_per_day_14d"],
                                 ch["qual_h_per_day_14d"], today)
    L = [f"# Monday report - ToolDojo - {today.isoformat()}", "",
         f"Data: Analytics collector snapshot `{snap.get('collected', '?')}`, window "
         f"{ch['window'][0]} to {ch['window'][1]} (the API lags 1-2 days).", ""]
    L += [f"- {n}" for n in notes] + ([""] if notes else [])
    L += ["## The three numbers (plan section 5)", "",
          f"| Number | Now | Target at {cp[0]} ({cp[1].isoformat()}) |", "|---|---|---|",
          f"| Qualified hours / week (28-day average: long-form + live, no Shorts) | "
          f"{ch['qual_h_week']:.1f} | {cp[2]} |",
          f"| Subscribers gained, last 7 days ({ch['days_to']}) | {ch['subs_7d']:.0f} | {cp[3]} |",
          f"| Median 7-day views per new tool video | {_f(tool_med, 0, 'no complete 7-day record yet')} "
          f"| {cp[4]} |", "",
          f"28-day window: {ch['qual_h_28d']:.1f} qualified h (live {ch['live_h_28d']:.1f} h); Shorts "
          f"{ch['shorts_h_28d']:.1f} h (never counts). Subs per 1,000 views: "
          f"{_f(ch['subs_per_1000_views'], 2)}. Returning viewers: not collected.", "",
          "### Median first-7-day result per new long-form, by format", "",
          f"Long-forms published in the last {NEW_VIDEO_DAYS} days with a complete 7-day record "
          f"({nv['pending']} more still inside their first week).", "",
          "| Format | Videos | Median 7-day watch hours | Median 7-day views |", "|---|---|---|---|"]
    for f, v in sorted(nv["by_format"].items(), key=lambda kv: -kv[1]["median_h"]):
        L.append(f"| {f} | {v['n']} | {v['median_h']:.2f} | {v['median_views']:.0f} |")
    if not nv["by_format"]:
        L.append("| (none) | 0 | - | - |")
    tool_days = mix.get("tool", 0)
    L += ["", "## Lanes published in the last 7 days (`tool_first` KPI)", "",
          ", ".join(f"{k}: {v}" for k, v in sorted(mix.items())) or "nothing published",
          f"Tool share: {tool_days}/{sum(mix.values()) or 0}. A day with no tool candidate falls "
          "back to the old mix; a no-publication day beats filler.", ""]
    try:
        L += ["## Distance to each tier (scripts/ypp_gap.py)", "",
              _ypp_gap().report(snap, subs_now, hours365_now, today).split("\n", 2)[-1], "",
              f"Subscribers and 365-day hours are Studio's numbers ({subs_now:.0f} subs, "
              f"{hours365_now:.0f} h); pass --subs / --hours365 when Studio shows newer ones.", ""]
    except Exception as e:  # noqa: BLE001 - one section must not cost the report
        L += [f"(ypp_gap failed: {type(e).__name__}: {e})", ""]
    L += ["## 2027 readiness score (plan section 5)", "",
          f"**{score:.0f}%** - best value before {READINESS_END.isoformat()} at the last 14 days' rate "
          f"({ch['qual_h_per_day_14d'] * 7:.1f} qualified h and {ch['subs_per_day_14d'] * 7:.1f} subs a "
          f"week), reached on {score_day.isoformat()}. Below 100% at week 4 (2 Jan 2027) means: not on "
          "pace for 2027, revise the content (not the volume).", ""]
    terms = []
    for s in reversed(snaps):
        if isinstance(s.get("search_terms"), dict):
            terms = demand.term_views(s["search_terms"])
            break
    L += ["## S12 - what viewers typed to find us (28 days)", "",
          "| Search phrase | Views |", "|---|---|"]
    L += [f"| {t} | {n} |" for t, n in terms[:12]] or ["| (no search terms collected) | - |"]
    L += ["", "The tool lane tries a feed candidate first when every distinctive word of one of "
          "these phrases is in its name (`demand_rank`; it ranks, it never blocks).", ""]
    pk = demand.packaging_candidates(rows, snaps)
    L += ["## S13 - packaging: videos worth a title/thumbnail test first", "",
          ("CTR: from the Reporting API reach rows." if pk["ctr_available"] else
           "CTR: **not available** - no snapshot carries Reporting API reach rows yet, so this "
           "ranks by search views only. Studio > Analytics > Advanced mode shows CTR per video."), "",
          "| Video | Format | Search views 28 d | Top phrase | Title has it | Title now | Ledger alternate |",
          "|---|---|---|---|---|---|---|"]
    for v in pk["videos"]:
        top = v["top_queries"][0] if v["top_queries"] else ["-", 0]
        L.append(f"| {v['video']} | {v['format']} | {v['search_views_28d']} | {top[0]} ({top[1]}) | "
                 f"{'no' if v['title_misses_query'] else 'yes'} | {v['title']} | {v['title_alt'] or '-'} |")
    if not pk["videos"]:
        L.append("| (none) | | | | | | |")
    L += ["", "## Clone channels", "",
          "No numbers: their Analytics API answers 403 until it is enabled in each clone's Cloud "
          "project (owner step in the plan, section 9 #4).", ""]
    return "\n".join(L)


def to_html(md: str, title: str) -> str:
    """Phone-readable: the markdown itself, escaped, in a wrapped monospace block."""
    return ("<!doctype html><meta charset='utf-8'><meta name='viewport' "
            "content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><pre style='white-space:pre-wrap;"
            "font:13px/1.45 ui-monospace,Consolas,monospace;margin:12px'>"
            f"{html.escape(md)}</pre>\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--git", default="origin/main")
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--jsonl", type=Path)
    ap.add_argument("--runs", type=Path)
    ap.add_argument("--subs", type=float, default=25)
    ap.add_argument("--hours365", type=float, default=114)
    ap.add_argument("--out", type=Path, default=BASE / "output" / "reports")
    ap.add_argument("--today")
    a = ap.parse_args(argv)
    today = (_dt.date.fromisoformat(a.today) if a.today else _dt.datetime.now(IST).date())
    notes = []
    if not a.no_fetch and not (a.jsonl and a.runs):
        p = _git("fetch", "--quiet", "origin", "main")
        if p.returncode != 0:
            notes.append(f"git fetch failed ({p.stderr.strip()[:120]}); using the last fetched "
                         f"{a.git}.")
    snaps = jsonl(read_text(a.git, "state/analytics.jsonl", a.jsonl))
    rows = jsonl(read_text(a.git, "state/runs.jsonl", a.runs))
    if not snaps:
        print("No analytics snapshots - nothing to report.")
        return 1
    md = build(snaps, rows, today, a.subs, a.hours365, notes)
    a.out.mkdir(parents=True, exist_ok=True)
    stem = a.out / f"monday-{today.isoformat()}"
    stem.with_suffix(".md").write_text(md + "\n", encoding="utf-8")
    stem.with_suffix(".html").write_text(to_html(md, f"Monday report {today}"), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(md)
    print(f"\nWritten: {stem.with_suffix('.md')} and .html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
