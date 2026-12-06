"""A3 clone explainer uploader: the pure guards that decide whether a render may be scheduled."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "growth"))
import explainer_upload as up  # noqa: E402


def test_slot_for_uses_channel_slot():
    assert up.slot_for("2026-12-06", "16:00") == "2026-12-06T16:00:00Z"
    assert up.slot_for("2026-12-09", "14") == "2026-12-09T14:00:00Z"


def test_held_dates_uses_latest_row_per_video():
    rows = [
        {"kind": "long", "video_id": "AAAAAAAAAAA", "action": "scheduled", "publish_at": "2026-12-06T16:00:00Z"},
        {"kind": "long", "video_id": "BBBBBBBBBBB", "action": "scheduled", "publish_at": "2026-12-09T16:00:00Z"},
        {"kind": "long", "video_id": "BBBBBBBBBBB", "action": "cancelled", "publish_at": "2026-12-09T16:00:00Z"},
        {"kind": "short", "video_id": "CCCCCCCCCCC", "action": "scheduled", "publish_at": "2026-12-11T16:00:00Z"},
    ]
    assert up.held_dates(rows) == {"2026-12-06": "AAAAAAAAAAA"}


def _qa(**over):
    base = {"integrated_lufs": "-15.1", "duration_min": 9.94, "black_segments_over_1s": []}
    return {**base, **over}


def test_qa_passes_a_clean_render():
    assert up.qa_problems(_qa(), long_ok=False) == []


def test_qa_accepts_card_length_black_but_not_a_hole():
    cards = [("46.87", "50.1"), ("591.17", "596.13")]       # chapter card 3.2 s, end card 5 s
    assert up.qa_problems(_qa(black_segments_over_1s=cards), long_ok=False) == []
    hole = [("100.0", "112.0")]
    assert any("black" in p for p in up.qa_problems(_qa(black_segments_over_1s=hole), long_ok=False))


def test_qa_refuses_loudness_length_and_missing_video():
    assert any("loudness" in p for p in up.qa_problems(_qa(integrated_lufs="-24"), long_ok=False))
    assert any("15 minutes" in p for p in up.qa_problems(_qa(duration_min=16), long_ok=False))
    assert up.qa_problems(_qa(duration_min=16), long_ok=True) == []
    assert any("no video" in p for p in up.qa_problems(_qa(duration_min=0.5), long_ok=False))
    assert any("loudness" in p for p in up.qa_problems(_qa(integrated_lufs=None), long_ok=False))


def test_upload_body_is_private_scheduled():
    meta = {"title": "T" * 120, "description": "d", "tags": [str(i) for i in range(20)], "category": "28"}
    body = up.upload_body(meta, "2026-12-06T14:00:00Z")
    assert body["status"]["privacyStatus"] == "private"
    assert body["status"]["publishAt"] == "2026-12-06T14:00:00Z"
    assert len(body["snippet"]["title"]) == 100 and len(body["snippet"]["tags"]) == 15
    assert body["snippet"]["categoryId"] == "28"


def test_unschedule_body_keeps_private_and_drops_publish_at():
    st = {"privacyStatus": "private", "publishAt": "2026-12-16T15:00:00Z", "uploadStatus": "processed",
          "embeddable": True, "license": "youtube", "publicStatsViewable": True,
          "selfDeclaredMadeForKids": False, "madeForKids": False}
    body = up.unschedule_body("V4c7GA1M224", st)
    assert body["id"] == "V4c7GA1M224"
    assert body["status"]["privacyStatus"] == "private"
    assert "publishAt" not in body["status"]
    # read-only fields are not sent back; writable ones are carried so the update keeps them
    assert "uploadStatus" not in body["status"] and "madeForKids" not in body["status"]
    assert body["status"]["selfDeclaredMadeForKids"] is False and body["status"]["license"] == "youtube"


def test_superseded_row_frees_the_slot_in_held_dates():
    sched = {"kind": "long", "video_id": "V4c7GA1M224", "action": "scheduled",
             "publish_at": "2026-12-16T15:00:00Z"}
    new = {"kind": "long", "video_id": "NEWNEWNEW01", "action": "scheduled",
           "publish_at": "2026-12-16T15:00:00Z"}
    gone = up.superseded_row("V4c7GA1M224", "NEWNEWNEW01", "2026-12-06T08:00:00Z", "2026-12-16T15:00:00Z")
    assert gone["action"] == "kept_private" and "NEWNEWNEW01" in gone["reasons"][0]
    assert up.held_dates([sched]) == {"2026-12-16": "V4c7GA1M224"}
    assert up.held_dates([sched, new, gone]) == {"2026-12-16": "NEWNEWNEW01"}
