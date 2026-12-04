"""v3-CL.6: the release gate. A fake YouTube client; no network, no ffmpeg."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from factverse import clone_gate, clone_release  # noqa: E402
from factverse import config as fv               # noqa: E402

NOW = dt.datetime(2026, 12, 5, 0, 30, tzinfo=dt.timezone.utc)
LONG, S1, S2 = "longvideo01", "shortvideo1", "shortvideo2"


class _Req:
    def __init__(self, value):
        self.value = value

    def execute(self):
        return self.value


class _YouTube:
    def __init__(self, keep_publish_at=True, privacy="private"):
        self.status = {}
        self.sent = []
        self.keep = keep_publish_at
        self.privacy = privacy

    def videos(self):
        return self

    def list(self, part, id):                      # noqa: A002 — the API's own name
        st = self.status.get(id, {"privacyStatus": self.privacy, "license": "youtube",
                                  "uploadStatus": "processed"})
        return _Req({"items": [{"status": st}]})

    def update(self, part, body):
        self.sent.append(body)
        st = dict(body["status"], uploadStatus="processed")
        if not self.keep:
            st.pop("publishAt", None)
        self.status[body["id"]] = st
        return _Req({})


@pytest.fixture(autouse=True)
def _state(monkeypatch, tmp_path):
    monkeypatch.setattr(clone_release, "READBACK_WAIT_S", 0)
    monkeypatch.setattr(fv, "STATE", tmp_path)
    monkeypatch.setitem(fv.CONFIG, "longform_slot_utc", "14:00")
    monkeypatch.delenv("LONGFORM_SLOT_UTC", raising=False)


def _record(**claims):
    base = {"verified": True, "unsupported_packaging": [], "checked": 40, "removed": []}
    base.update(claims)
    return {"title": "T", "grounding": "g", "claims": base, "routing": "auto",
            "long": {"id": LONG, "file": "l.mp4"},
            "shorts": [{"id": S1, "file": "a.mp4", "hook": "h", "kind": "crop"},
                       {"id": S2, "file": "b.mp4", "hook": "h", "kind": "board",
                        "claims": {"verified": True}}]}


def _qa(n, off=0, cut=0):
    return {"frames": n, "judged": n, "off_topic": [{}] * off, "cut_text": [{}] * cut}


def _checked(long_off=0, s1_off=0, hook=True):
    return {LONG: {"qa": _qa(clone_gate.LONG_FRAMES, long_off)},
            S1: {"qa": _qa(clone_gate.SHORT_FRAMES, s1_off), "hook_ok": hook},
            S2: {"qa": _qa(clone_gate.SHORT_FRAMES), "hook_ok": True}}


def test_cl6_a_passed_run_is_scheduled_long_first_then_shorts():
    yt = _YouTube()
    rows = clone_release.release(_record(), _checked(), yt, armed=True, now=NOW)
    assert [r["action"] for r in rows] == ["scheduled"] * 3
    assert rows[0]["publish_at"] == "2026-12-05T14:00:00Z"
    assert rows[1]["publish_at"] == "2026-12-05T16:00:00Z"
    assert rows[2]["publish_at"] > rows[1]["publish_at"]
    assert yt.sent[0]["status"]["privacyStatus"] == "private"
    assert yt.sent[0]["status"]["license"] == "youtube"
    assert clone_release.scheduled_long(clone_release.read_log(), "2026-12-05") == LONG


@pytest.mark.parametrize("record,checked", [
    (_record(verified=False), _checked()),
    (_record(unsupported_packaging=["T"]), _checked()),
    (_record(), _checked(long_off=5)),
])
def test_cl6_a_failed_long_keeps_everything_private(record, checked):
    yt = _YouTube()
    rows = clone_release.release(record, checked, yt, armed=True, now=NOW)
    assert [r["action"] for r in rows] == ["kept_private"] * 3
    assert yt.sent == []
    assert all(r["reasons"] for r in rows)


def test_cl6_one_bad_short_does_not_hold_back_the_rest():
    rows = clone_release.release(_record(), _checked(s1_off=2, hook=False), _YouTube(),
                                 armed=True, now=NOW)
    got = {r["video_id"]: r["action"] for r in rows}
    assert got == {LONG: "scheduled", S1: "kept_private", S2: "scheduled"}


def test_cl6_an_unarmed_channel_publishes_nothing():
    yt = _YouTube()
    rows = clone_release.release(_record(), _checked(), yt, armed=False, now=NOW)
    assert yt.sent == [] and all(r["action"] == "kept_private" for r in rows)


def test_cl6_one_long_per_day_and_a_cancel_frees_it():
    clone_release.write_log({"video_id": "otherlong01", "kind": "long", "action": "scheduled",
                             "publish_at": "2026-12-05T14:00:00Z"})
    yt = _YouTube()
    rows = clone_release.release(_record(), _checked(), yt, armed=True, now=NOW)
    assert yt.sent == [] and "otherlong01" in rows[0]["reasons"][0]
    clone_release.write_log({"video_id": "otherlong01", "kind": "long", "action": "cancelled"})
    rows = clone_release.release(_record(), _checked(), yt, armed=True, now=NOW)
    assert rows[0]["action"] == "scheduled"


def test_cl6_a_publish_time_that_never_reads_back_is_unconfirmed_and_holds_the_day():
    waits = []
    ok, why = clone_release.set_publish_at(_YouTube(keep_publish_at=False), LONG,
                                           "2026-12-05T14:00:00Z", sleep=waits.append)
    assert ok is None and "read-back" in why
    assert len(waits) == clone_release.READBACK_TRIES
    ok, why = clone_release.set_publish_at(_YouTube(privacy="public"), LONG,
                                           "2026-12-05T14:00:00Z", sleep=waits.append)
    assert ok is False and "already public" in why
    clone_release.write_log({"video_id": LONG, "kind": "long", "action": "unconfirmed",
                             "publish_at": "2026-12-05T14:00:00Z"})
    assert clone_release.scheduled_long(clone_release.read_log(), "2026-12-05") == LONG


@pytest.mark.parametrize("vid", sorted(clone_release.NEVER))
def test_cl6_the_never_list_cannot_be_published(vid):
    yt = _YouTube()
    ok, _ = clone_release.set_publish_at(yt, vid, "2026-12-05T14:00:00Z")
    assert ok is False and yt.sent == []


def test_cl6_dry_run_changes_nothing():
    yt = _YouTube()
    rows = clone_release.release(_record(), _checked(), yt, armed=True, dry=True, now=NOW)
    assert yt.sent == [] and rows[0]["action"] == "would_schedule"
    assert clone_release.scheduled_long(clone_release.read_log(), "2026-12-05") is None


def test_cl6_record_maps_files_to_ids_and_boards():
    rec = clone_gate.build_record(
        {"title": "T", "source_url": "https://en.wikipedia.org/wiki/Battle_of_Actium",
         "grounding": "g"}, {"verified": True}, {"routing": "auto"},
        "https://youtube.com/watch?v=" + LONG, "l.mp4",
        [("https://youtube.com/watch?v=" + S2, "b.mp4", 1)], ["h0", "h1"],
        {"b.mp4": {"verified": True}})
    assert rec["long"]["id"] == LONG
    assert rec["shorts"] == [{"id": S2, "url": "https://youtube.com/watch?v=" + S2,
                              "file": "b.mp4", "hook": "h1", "kind": "board",
                              "claims": {"verified": True}}]
    assert "Battle of Actium" in rec["subject"]
    json.dumps(rec)


def test_cl6_approval_arguments_are_validated():
    import clone_release as cli
    assert cli.parse_approvals(["long:" + LONG]) == [("long", LONG)]
    for bad in ("long:short", "reel:" + LONG, LONG, "long:" + LONG + ";x"):
        with pytest.raises(ValueError):
            cli.parse_approvals([bad])
