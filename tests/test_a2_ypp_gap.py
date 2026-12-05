"""A2: arithmetic of scripts/ypp_gap.py (no network, no git)."""
import datetime as _dt
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "ypp_gap", Path(__file__).resolve().parent.parent / "scripts" / "ypp_gap.py")
yg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(yg)


def _a2_snap(vod_min=2195, live_min=1511, subs_per_day=0.25, days=28):
    return {
        "collected": "2026-12-05T11:20:56",
        "north_star": {"by_type": {"videoOnDemand": {"minutes": vod_min},
                                   "liveStream": {"minutes": live_min},
                                   "shorts": {"minutes": 9999}}},
        "channel_headers": ["day", "views", "estimatedMinutesWatched", "averageViewDuration",
                            "averageViewPercentage", "subscribersGained", "likes", "comments"],
        "channel_days": [["2026-11-%02d" % (i + 1), 0, 0, 0, 0, subs_per_day, 0, 0] for i in range(days)],
    }


def test_shorts_minutes_never_count():
    r = yg.rates(_a2_snap())
    assert abs(r["hours_30d"] - (2195 + 1511) / 60 * 30 / 28) < 1e-9
    assert abs(r["live_share"] - 1511 / 3706) < 1e-9


def test_current_rate_never_reaches_fan_funding():
    r = yg.rates(_a2_snap())
    assert yg.days_to(25, 114, r["subs_30d"] / 30, r["hours_30d"] / 30, 500, 3000) is None


def test_window_drops_old_hours():
    # 3,000 h already in the window and no new hours: still eligible on day 0, not on day 200.
    assert yg.days_to(500, 3000, 0, 0, 500, 3000) == 0
    assert yg.days_to(500, 3000, 0, 0, 500, 3001) is None


def test_reaches_when_rate_is_enough():
    d = yg.days_to(25, 114, 2.0, 10.0, 500, 3000)
    assert d is not None and 290 < d < 310   # hours bind (~293 d), subs at 238 d


def test_needed_rate_for_a_year():
    assert abs(yg.needed_rate(3000, 114, 365) - 3000 / 365 * 30) < 1e-6


def test_report_has_every_tier():
    out = yg.report(_a2_snap(), 25, 114, _dt.date(2026, 12, 6))
    for name, _, _ in yg.TIERS:
        assert name in out
    assert "not within 5 years" in out
