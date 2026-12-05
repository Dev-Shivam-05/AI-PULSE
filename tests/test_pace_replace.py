"""The ToolDojo swap: the slot is never lost and nothing is scheduled twice. Fake API only."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import pace_replace_ci as pr  # noqa: E402

AT = "2026-12-06T10:30:00Z"
NOW = datetime(2026, 12, 6, 2, 0, tzinfo=timezone.utc)
ITEM = {"file": "promo/pace/a.mp4", "old_id": "OLD"}


class _Req:
    def __init__(self, fn):
        self.execute = fn


class FakeYT:
    def __init__(self, refuse=()):
        self.v = {"OLD": {"snippet": {"title": "t", "description": "d", "categoryId": "28",
                                      "defaultLanguage": "en", "channelId": "x"},
                          "status": {"privacyStatus": "private", "publishAt": AT,
                                     "license": "youtube", "uploadStatus": "processed"},
                          "localizations": {"hi": {"title": "h", "description": "h"}}}}
        self.refuse = set(refuse)          # (video id, publishAt wanted) pairs that raise
        self.uploads = []

    def videos(self):
        return self

    def list(self, part, id):
        return _Req(lambda: {"items": [dict(self.v[i], id=i) for i in id.split(",") if i in self.v]})

    def update(self, part, body):
        def run():
            if (body["id"], body["status"].get("publishAt")) in self.refuse:
                raise RuntimeError("quota")
            self.v[body["id"]]["status"] = dict(body["status"], uploadStatus="processed")
        return _Req(run)

    def upload(self, path, body, parts):
        self.uploads.append((path, body, parts))
        self.v["NEW"] = {"snippet": body["snippet"],
                         "status": dict(body["status"], uploadStatus="processed")}
        return "NEW"

    def scheduled(self):
        return sorted(k for k, v in self.v.items() if v["status"].get("publishAt"))


def _swap(yt, row=None, upload=None, now=NOW):
    row = {} if row is None else row
    return pr.swap_one(yt, ITEM, row, upload or yt.upload, lambda: None, now,
                       sleep=lambda s: None), row


def test_the_new_video_takes_the_slot_and_the_old_one_leaves_it():
    yt = FakeYT()
    state, row = _swap(yt)
    assert state == "swapped" and yt.scheduled() == ["NEW"]
    assert yt.v["NEW"]["status"]["publishAt"] == AT
    path, body, parts = yt.uploads[0]
    assert "publishAt" not in body["status"] and "channelId" not in body["snippet"]
    assert body["localizations"]["hi"]["title"] == "h" and parts.endswith("localizations")
    assert yt.v["OLD"]["status"]["license"] == "youtube"


def test_a_refused_upload_leaves_the_old_video_scheduled():
    yt = FakeYT()

    def refuse(*a):
        raise RuntimeError("uploadLimitExceeded")
    state, row = _swap(yt, upload=refuse)
    assert state == "upload_failed" and yt.scheduled() == ["OLD"]


def test_a_new_video_that_cannot_be_scheduled_changes_nothing():
    yt = FakeYT(refuse={("NEW", AT)})
    state, _ = _swap(yt)
    assert state == "not_scheduled" and yt.scheduled() == ["OLD"]


def test_an_old_video_that_cannot_be_unscheduled_keeps_the_slot_alone():
    yt = FakeYT(refuse={("OLD", None)})
    state, _ = _swap(yt)
    assert state == "old_still_scheduled" and yt.scheduled() == ["OLD"]


def test_a_second_run_never_uploads_again():
    yt = FakeYT(refuse={("NEW", AT)})
    _, row = _swap(yt)
    yt.refuse = set()
    state, _ = _swap(yt, row=row)
    assert state == "swapped" and len(yt.uploads) == 1 and yt.scheduled() == ["NEW"]
    assert _swap(yt, row=row)[0] == "swapped" and len(yt.uploads) == 1


def test_published_or_nearly_published_videos_are_left_alone():
    yt = FakeYT()
    assert _swap(yt, now=datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc))[0] == "left_alone"
    yt.v["OLD"]["status"] = {"privacyStatus": "public"}
    assert _swap(yt)[0] == "left_alone" and not yt.uploads
