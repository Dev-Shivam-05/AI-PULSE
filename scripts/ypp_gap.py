"""A2: how far ToolDojo is from each YouTube Partner Program tier, at the CURRENT measured rate.

    py -3 scripts/ypp_gap.py                       # reads state/analytics.jsonl
    py -3 scripts/ypp_gap.py --git origin/main     # reads the collector's newest copy
    py -3 scripts/ypp_gap.py --subs 25 --hours365 114   # Studio's eligibility numbers

Studio's YPP page is the only source of "qualified watch hours in 365 days"; the Analytics
collector only keeps 28 days. So --subs / --hours365 are the Studio numbers (defaults: the
2026-11-30 read in docs/strategy/MONETIZATION-1206.md) and the RATE comes from the collector:
long-form + live minutes of the last 28 days (Shorts-feed hours never count).

The projection assumes the hours already in the window drop out evenly over the next 365
days while new hours arrive at the current rate. It is arithmetic on today's rate, not a
forecast. Tiers: docs/strategy/MONETIZATION-1206.md section 1 (read on YouTube's pages 2026-12-05).
"""
import argparse
import datetime as _dt
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TIERS = (  # (name, subscribers, qualified watch hours / 365 d)
    ("fan funding", 500, 3000),
    ("ads, rule before 1 Feb 2027", 1000, 4000),
    ("ads, rule from 1 Feb 2027", 1000, 8000),
)
HORIZON_DAYS = 365 * 5


def load_snapshot(path: Path | None, git_ref: str | None) -> dict:
    """Newest line of the Analytics collector's jsonl."""
    if git_ref:
        text = subprocess.run(["git", "-C", str(BASE), "show", f"{git_ref}:state/analytics.jsonl"],
                              capture_output=True, text=True, encoding="utf-8", check=True).stdout
    else:
        text = (path or BASE / "state" / "analytics.jsonl").read_text(encoding="utf-8")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return json.loads(lines[-1])


def rates(snap: dict) -> dict:
    """Qualified hours and subscribers per 30 days from the collector's 28-day window."""
    ns = (snap.get("north_star") or {}).get("by_type") or {}
    qual_min = sum(float((ns.get(k) or {}).get("minutes") or 0) for k in ("videoOnDemand", "liveStream"))
    live_min = float((ns.get("liveStream") or {}).get("minutes") or 0)
    days = snap.get("channel_days") or []
    hdr = snap.get("channel_headers") or []
    i_subs = hdr.index("subscribersGained") if "subscribersGained" in hdr else 5
    subs = sum(float(r[i_subs] or 0) for r in days)
    n = max(len(days), 1)
    return {
        "days": n,
        "hours_30d": qual_min / 60 * 30 / 28,
        "live_share": (live_min / qual_min) if qual_min else 0.0,
        "subs_30d": subs * 30 / n,
    }


def days_to(subs_now: float, hours365_now: float, subs_per_day: float, hours_per_day: float,
            need_subs: int, need_hours: int, horizon: int = HORIZON_DAYS):
    """First day both conditions hold, or None. Old hours leave the window evenly."""
    for d in range(0, horizon + 1):
        window = hours365_now * max(0.0, 1 - d / 365) + hours_per_day * min(d, 365)
        if subs_now + subs_per_day * d >= need_subs and window >= need_hours:
            return d
    return None


def needed_rate(need_hours: int, hours365_now: float, by_days: int) -> float:
    """Hours per 30 days needed from today to hold need_hours in the window on day by_days."""
    keep = hours365_now * max(0.0, 1 - by_days / 365)
    span = min(by_days, 365)
    return max(0.0, (need_hours - keep) / span * 30)


def report(snap: dict, subs_now: float, hours365_now: float, today: _dt.date) -> str:
    r = rates(snap)
    out = [f"# YPP gap - ToolDojo - {today.isoformat()} (collector {snap.get('collected', '?')})", "",
           f"Rate (last {r['days']} days): {r['hours_30d']:.1f} qualified h / 30 d "
           f"(live {r['live_share']:.0%} of it), {r['subs_30d']:.1f} subs / 30 d.", "",
           "| Tier | Subs now/need | Hours now/need | Date at today's rate | h/30 d needed for 12 months |",
           "|---|---|---|---|---|"]
    for name, ns, nh in TIERS:
        d = days_to(subs_now, hours365_now, r["subs_30d"] / 30, r["hours_30d"] / 30, ns, nh)
        when = (today + _dt.timedelta(days=d)).isoformat() if d is not None else "not within 5 years"
        out.append(f"| {name} | {subs_now:.0f}/{ns} | {hours365_now:.0f}/{nh} | {when} | "
                   f"{needed_rate(nh, hours365_now, 365):.0f} |")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", type=Path)
    ap.add_argument("--git")
    ap.add_argument("--subs", type=float, default=25)
    ap.add_argument("--hours365", type=float, default=114)
    a = ap.parse_args(argv)
    snap = load_snapshot(a.jsonl, a.git)
    print(report(snap, a.subs, a.hours365, _dt.date.today()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
