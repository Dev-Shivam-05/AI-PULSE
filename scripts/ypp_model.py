"""v3-CL.5: days until a channel crosses a YouTube Partner Program threshold, under STATED
assumptions (docs/strategy/CLONES-MONETIZATION-PLAN.md). A planning model, not a forecast:
replace SCENARIOS with the channel's own numbers once it has two weeks of data.

    py -3 scripts/ypp_model.py

The model: output ramps linearly to its steady rate over RAMP_DAYS, then stays flat. A video's
lifetime views are counted in the week it is published. Watch hours are the sum of the last
365 days (YouTube's window); subscribers are cumulative. Shorts views earn subscribers but no
watch hours.
"""
import sys

RAMP_DAYS = 90
LIMIT_DAYS = 365 * 3
SUBS_PER_1000_LONG = 5.0      # assumption
SUBS_PER_1000_SHORT = 1.0     # assumption

# per week: (explainers, views each, minutes watched per view, sleep editions, views each,
#            minutes per view, shorts, views each); live: (hours a day, average viewers)
SCENARIOS = {
    "cl-space":   {"long": (4, 250, 3.0), "sleep": (1, 300, 15.0), "short": (8, 500), "live": (11.5, 0.5)},
    "cl-history": {"long": (4, 300, 3.5), "sleep": (1, 500, 18.0), "short": (8, 500), "live": (11.5, 0.5)},
    "cl-world":   {"long": (4, 250, 3.5), "sleep": (1, 200, 12.0), "short": (8, 500), "live": (11.5, 0.3)},
}
THRESHOLDS = {  # name: (subscribers, watch hours in 365 days)
    "fan funding (500 / 3,000 h)": (500, 3000),
    "ads, rule until 31 Jan 2027 (1,000 / 4,000 h)": (1000, 4000),
    "ads, rule from 1 Feb 2027 (1,000 / 8,000 h)": (1000, 8000),
}


def steady(s: dict, views_x: float = 1.0) -> tuple:
    """(watch hours per day, subscribers per day) once ramped. views_x scales every audience."""
    n, v, m = s["long"]
    sn, sv, sm = s["sleep"]
    shn, shv = s["short"]
    live_h, ccv = s["live"]
    sub_long, sub_short = s.get("subs_per_1000", (SUBS_PER_1000_LONG, SUBS_PER_1000_SHORT))
    hours = (n * v * m + sn * sv * sm) / 60 / 7 + live_h * ccv
    subs = ((n * v + sn * sv) * sub_long + shn * shv * sub_short) / 1000 / 7
    return hours * views_x, subs * views_x


# MEASURED, not assumed: ToolDojo's own analytics, snapshot 2026-12-04. 80 long-form videos,
# mean 107 views and 0.36 minutes watched per view; Shorts mean 109 views; 26 subscribers from
# 25,652 views. The same 4 long + 8 Shorts a week, no sleep editions, no live audience.
FLOOR = {"long": (4, 107, 0.36), "sleep": (0, 0, 0.0), "short": (8, 109), "live": (0.0, 0.0),
         "subs_per_1000": (1.0, 1.0)}


def days_to(hours_per_day: float, subs_per_day: float, need_subs: int, need_hours: int):
    """First day on which both conditions hold, or None within LIMIT_DAYS."""
    window, subs = [], 0.0
    for day in range(1, LIMIT_DAYS + 1):
        r = min(1.0, day / RAMP_DAYS)
        window.append(hours_per_day * r)
        if len(window) > 365:
            window.pop(0)
        subs += subs_per_day * r
        if subs >= need_subs and sum(window) >= need_hours:
            return day
    return None


def main() -> int:
    floor = {cid: FLOOR for cid in SCENARIOS}
    for scen, x, label in ((floor, 1.0, "FLOOR (performs like AI Pulse, measured)"),
                           (SCENARIOS, 1.0, "BASE (planning assumption)"),
                           (SCENARIOS, 3.0, "BREAKOUT (3x every audience)")):
        print(f"== {label}")
        for cid, s in scen.items():
            h, subs = steady(s, x)
            cells = []
            for name, (ns, nh) in THRESHOLDS.items():
                d = days_to(h, subs, ns, nh)
                cells.append(f"{name}: {d if d else 'not within 3 years'}")
            print(f"{cid:11} {h:5.1f} h/day {subs:4.2f} subs/day | " + " | ".join(cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())
