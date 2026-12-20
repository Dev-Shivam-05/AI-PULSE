"""Pins the weekly lane share the 2026-12-20 status report asked for: with a tool signal on the
board, tool videos take at least 4 of 7 days and evergreen at most 1. The live ledger shows the
share is lost to supply (gates, blocked openings), not to this schedule - see docs/STATUS-1220.md."""
import datetime as dt
import json
from pathlib import Path

from test_b5_daily import _b5_lane, _b5_sig, ap

ROOT = Path(__file__).resolve().parent.parent
WEEK = [dt.date(2026, 11, 2) + dt.timedelta(days=i) for i in range(7)]


def test_tool_share_at_least_4_of_7_evergreen_at_most_1(monkeypatch):
    _b5_lane(monkeypatch, viral=None, seats=0)          # no debate seats: Wednesday falls to tool
    got = [ap.decide_format(None, [_b5_sig("tool")], today=d)[0] for d in WEEK]
    assert got.count("tool") >= 4
    assert got.count("evergreen") <= 1


def test_lane_switches_are_on_in_config():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    assert cfg["lane_mix_v2"] is True and cfg["tool_format"] is True
