"""growth C8: the CI Shorts uploader's pure parts (no network, no token)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import c8_shorts_upload as up  # noqa: E402

SLOTS = ["2026-12-05T10:30:00Z", "2026-12-05T13:30:00Z", "2026-12-06T10:30:00Z"]


def _now(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def test_an_on_time_push_keeps_every_slot():
    assert up.shift_days(SLOTS, _now("2026-12-05T09:00:00Z")) == 0
    assert up.slot(SLOTS[0], 0) == SLOTS[0]


def test_a_late_push_moves_the_whole_plan_so_no_two_shorts_share_a_time():
    days = up.shift_days(SLOTS, _now("2026-12-05T11:00:00Z"))
    assert days == 1
    moved = [up.slot(s, days) for s in SLOTS]
    assert moved == ["2026-12-06T10:30:00Z", "2026-12-06T13:30:00Z", "2026-12-07T10:30:00Z"]
    assert len(set(moved)) == len(moved)
    # within LEAD_MIN of the first slot also counts as late
    assert up.shift_days(SLOTS, _now("2026-12-05T10:10:00Z")) == 1


def test_body_is_private_with_publish_at_and_survives_a_translation_failure(monkeypatch):
    from factverse import localize

    def boom(*a, **k):
        raise RuntimeError("no key")
    monkeypatch.setattr(localize, "localizations", boom)
    b, parts = up.body({"title": "T" * 150, "description": "d", "tags": ["a"]},
                       "2026-12-06T10:30:00Z")
    assert b["status"] == {"privacyStatus": "private", "publishAt": "2026-12-06T10:30:00Z",
                           "selfDeclaredMadeForKids": False}
    assert len(b["snippet"]["title"]) == 100 and parts == "snippet,status"
    monkeypatch.setattr(localize, "localizations",
                        lambda t, d: {"en": {"title": t, "description": d},
                                      "hi": {"title": "x", "description": "y"}})
    b, parts = up.body({"title": "T", "description": "d"}, "2026-12-06T10:30:00Z")
    assert parts == "snippet,status,localizations" and set(b["localizations"]) == {"en", "hi"}
