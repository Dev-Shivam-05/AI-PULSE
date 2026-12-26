"""Upload watch (scripts/upload_watch.py). Made-up data only: no network, no token, no task."""
import datetime as dt
import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import upload_watch as uw  # noqa: E402

NOW = dt.datetime(2026, 12, 26, 4, 45, tzinfo=dt.timezone.utc)      # Saturday 10:15 IST
MONDAY = dt.datetime(2026, 12, 28, 4, 45, tzinfo=dt.timezone.utc)
TITLES = {"cl-space": "Starward Explained", "cl-world": "worldmechanisms",
          "cl-history": "Chronicle Lane", "tooldojo": "ToolDojo"}


def _z(at):
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


def _video(vid, ago_days, kind="long", privacy="public", publish_in=None, live=False, now=NOW):
    at = now - dt.timedelta(days=ago_days)
    item = {"id": vid, "snippet": {"publishedAt": _z(at)},
            "status": {"privacyStatus": privacy, "uploadStatus": "processed"},
            "contentDetails": {"duration": "PT9M30S" if kind == "long" else "PT40S"}}
    if publish_in is not None:
        item["status"]["publishAt"] = _z(now + dt.timedelta(days=publish_in))
    if live:
        item["liveStreamingDetails"] = {}
    return item


def _fresh(ago=0.5, now=NOW):
    return [_video("freshLong01", ago, now=now), _video("freshShort1", ago, "short", now=now)]


class World:
    """YouTube, the tokens, the task scheduler and Telegram, all made up."""

    def __init__(self, root, monkeypatch, now=NOW):
        self.root, self.sent, self.send_ok = root, [], True
        self.videos = {c: _fresh(now=now) for c in TITLES}
        self.broken = {}                        # channel -> error text
        self.ledger = ""
        monkeypatch.setattr(uw, "access_token", self.token)
        monkeypatch.setattr(uw, "api_get", self.api)
        monkeypatch.setattr(uw, "http_text", self.http)
        monkeypatch.setattr(uw, "task_info", lambda name: "task result 1 on 25 Dec")
        monkeypatch.setattr(uw, "send", self.send)

    def token(self, root, cid):
        return cid

    def api(self, token, resource, params):
        who = "tooldojo" if params.get("forHandle") else token
        if resource == "playlistItems":
            who = params["playlistId"]
        if resource == "videos":
            return {"items": [v for vs in self.videos.values() for v in vs
                              if v["id"] in params["id"].split(",")]}
        if who in self.broken:
            raise uw.CheckError(self.broken[who])
        if resource == "channels":
            return {"items": [{"snippet": {"title": TITLES[who]},
                               "contentDetails": {"relatedPlaylists": {"uploads": who}}}]}
        return {"items": [{"contentDetails": {"videoId": v["id"]}} for v in self.videos[who]]}

    def http(self, url):
        if url == uw.LEDGER_URL:
            return self.ledger
        return json.dumps({"workflow_runs": [{"conclusion": "success",
                                              "created_at": "2026-12-25T20:15:00Z"}]})

    def send(self, text, say):
        self.sent.append(text)
        return self.send_ok

    def only(self, cid, *items):
        """Give a channel its own ids so one channel's videos never answer for another."""
        self.videos[cid] = list(items)

    def run(self, now=NOW, *args):
        return uw.main(list(args), root=self.root, now=now)


@pytest.fixture
def world(tmp_path, monkeypatch):
    w = World(tmp_path, monkeypatch)
    for cid in TITLES:                          # unique ids per channel
        w.videos[cid] = [dict(v, id=f"{v['id']}-{cid}") for v in w.videos[cid]]
    return w


def _release(root, cid, *rows):
    d = root / "state" / cid
    d.mkdir(parents=True, exist_ok=True)
    (d / "release.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_all_on_time_on_a_saturday_sends_nothing(world):
    assert world.run() == 0
    assert world.sent == []


def test_late_channel_is_named_with_date_cadence_days_and_last_run(world):
    world.only("cl-world", _video("oldLong-w", 9.5), _video("oldShort-w", 9, "short"))
    assert world.run() == 0
    assert len(world.sent) == 1                                     # one message, both kinds
    text = world.sent[0]
    assert ("Upload missed: World Mechanisms (long video) - last public or scheduled video "
            "16 Dec 2026, expected every 2 days, 7 days late. Last run: task result 1 on 25 Dec"
            in text)
    assert "World Mechanisms (Shorts)" in text
    assert "Starward" not in text and "Chronicle" not in text


def test_one_day_of_grace_then_late(world):
    assert uw.judge(NOW - dt.timedelta(days=3), NOW, 2) == (False, 0)
    assert uw.judge(NOW - dt.timedelta(days=3, hours=1), NOW, 2) == (True, 1)
    assert uw.judge(NOW - dt.timedelta(days=8), NOW, 7) == (False, 0)


def test_never_uploaded_is_late(world):
    world.only("cl-history")
    world.run()
    assert "Chronicle Lane (long video) - last public or scheduled video never" in world.sent[0]
    assert "never uploaded" in world.sent[0]


def test_only_private_videos_is_late(world):
    world.only("cl-space", _video("privLong-s", 0.2, privacy="private"),
               _video("privShort-s", 0.2, "short", privacy="private"))
    world.run()
    assert "Starward Explained (long video)" in world.sent[0]
    assert "Starward Explained (Shorts)" in world.sent[0]


def test_scheduled_counts_but_a_past_publish_time_does_not():
    ahead = _video("aaaaaaaaaaa", 5, privacy="private", publish_in=1)
    missed = _video("bbbbbbbbbbb", 5, privacy="private", publish_in=-1)
    assert uw.counted_time(ahead, NOW) == NOW + dt.timedelta(days=1)
    assert uw.counted_time(missed, NOW) is None
    assert uw.counted_time(_video("ccccccccccc", 1, privacy="unlisted"), NOW) is None


def test_a_far_ahead_schedule_does_not_hide_a_gap(world):
    """Review F1: a scheduled video counts only within cadence + 1 day from now."""
    world.only("cl-world", _video("oldLong-w", 10), _video("oldShort-w", 10, "short"),
               _video("farLong-w", 0, privacy="private", publish_in=11),
               _video("farShort-w", 0, "short", privacy="private", publish_in=11))
    _release(world.root, "cl-world", {"video_id": "farLong-w", "kind": "long",
                                      "action": "scheduled",
                                      "publish_at": _z(NOW + dt.timedelta(days=11))})
    world.run()
    assert len(world.sent) == 1
    text = world.sent[0]
    assert ("World Mechanisms (long video) - last public or scheduled video 16 Dec 2026, "
            "expected every 2 days, 8 days late.") in text
    assert "World Mechanisms (Shorts)" in text
    assert "A video scheduled for 06 Jan 2027 does not count until it is public" in text
    assert "Records say" not in text                    # the records and YouTube agree


def test_a_queued_video_after_a_gap_does_not_cover_it(world):
    """Review R1: 5 days since the last public one; the next, in 2 days, leaves a 7 day gap."""
    world.only("cl-world", _video("oldLong-w", 5), _video("oldShort-w", 5, "short"),
               _video("nextLong-w", 0, privacy="private", publish_in=2),
               _video("nextShort-w", 0, "short", privacy="private", publish_in=2))
    world.run()
    text = world.sent[0]
    assert "World Mechanisms (long video) - last public or scheduled video 21 Dec 2026" in text
    assert "World Mechanisms (Shorts)" in text
    assert ("A video scheduled for 28 Dec 2026 does not count until it is public "
            "(gap before it over 3 days).") in text


def test_a_schedule_within_cadence_of_the_last_public_one_counts(world):
    items = [_video("oldLong-w", 2), _video("nextLong-w", 0, privacy="private", publish_in=1)]
    got = uw.latest_uploads(items, NOW, {}, {"long": 2})
    assert got["long"] == NOW + dt.timedelta(days=1)            # 3 days apart: counted
    world.only("cl-world", *items, _video("freshShort-w", 0.5, "short"))
    world.run()
    assert world.sent == []


def test_the_tooldojo_ledger_is_not_believed_across_a_gap(world):
    world.only("tooldojo", _video("oldLong-t", 4), _video("freshShort-t", 0.2, "short"))
    world.ledger = json.dumps({
        "status": "PUBLISHED", "timestamp": "2026-12-26T01:00:00",
        "publish_at": _z(NOW + dt.timedelta(days=10)),
        "youtube_url": "https://youtube.com/watch?v=schedLong01", "shorts": []})
    world.run()
    assert "ToolDojo (long video) - last public or scheduled video 22 Dec 2026" in world.sent[0]


def test_a_hanging_last_run_read_does_not_hold_the_alert(world, monkeypatch):
    world.only("cl-world", _video("oldLong-w", 9.5), _video("freshShort-w", 0.5, "short"))
    monkeypatch.setattr(uw, "DETAIL_CAP_S", 0.2)
    release = threading.Event()
    monkeypatch.setattr(uw, "task_info", lambda name: release.wait(3) and "late answer")
    started = time.monotonic()
    try:
        assert world.run() == 0
    finally:
        release.set()
    assert time.monotonic() - started < 2
    assert "Upload missed: World Mechanisms" in world.sent[0]
    assert "Last run: no answer within" in world.sent[0]


def test_a_failed_check_names_the_last_public_date_not_a_queued_one(world):
    world.broken["cl-history"] = "YouTube API channels HTTP 403 quotaExceeded"
    _release(world.root, "cl-history",
             {"video_id": "oldLong-hhh", "kind": "long", "action": "scheduled",
              "publish_at": "2026-12-16T15:00:00Z"},
             {"video_id": "queuedLongh", "kind": "long", "action": "scheduled",
              "publish_at": "2027-01-10T15:00:00Z"})
    world.run()
    assert "Records alone say last public upload 16 Dec 2026." in world.sent[-1]
    assert "2027" not in world.sent[-1]


def test_a_slow_youtube_ends_in_check_failed_within_the_time_budget(world, monkeypatch):
    """Review F2: the task is ended at 600 s, so the message must not wait for every retry."""
    monkeypatch.setattr(uw, "CHECK_BUDGET_S", 0.8, raising=False)
    monkeypatch.setattr(uw, "CHANNEL_CAP_S", 0.2, raising=False)
    answer, release = uw.api_get, threading.Event()

    def slow(token, resource, params):
        release.wait(1.0)                               # longer than a channel's share
        return answer(token, resource, params)
    monkeypatch.setattr(uw, "api_get", slow)
    started = time.monotonic()
    try:
        code = world.run()
    finally:
        release.set()
    assert time.monotonic() - started < 3
    assert code == 1 and len(world.sent) == 1
    assert world.sent[0].startswith("Upload check FAILED (not an all-clear): ToolDojo - ")
    for name in ("Starward Explained", "World Mechanisms", "Chronicle Lane"):
        assert name in world.sent[0]


def test_the_worst_case_of_a_run_stays_under_300_seconds():
    senders, messages = 2, 2
    assert uw.CHECK_BUDGET_S + senders * messages * uw.TELEGRAM_TIMEOUT_S <= 300


def test_a_key_in_a_logged_url_never_reaches_the_message():
    got = uw.clean("HTTPError: https://x.test/a?key=AbC123&access_token=Zz9 /bot12:AAxx/send")
    assert not any(secret in got for secret in ("AbC123", "Zz9", "AAxx"))


def test_the_monday_line_names_what_is_not_watched(world):
    for cid in TITLES:
        world.videos[cid] = [dict(v, id=f"{v['id']}-{cid}") for v in _fresh(now=MONDAY)]
    (world.root / "channels").mkdir()
    (world.root / "channels" / "cl-world.json").write_text('{"shorts_per_day": 0}',
                                                           encoding="utf-8")
    world.run(MONDAY)
    assert world.sent == ["Upload watch: all channels on schedule (4 checked, 28 Dec). "
                          "Not watched: World Mechanisms Shorts."]


def test_live_replays_do_not_hide_a_stop(world):
    world.only("cl-space", _video("replay-s", 0.1, live=True),
               _video("oldLong-s", 9), _video("oldShort-s", 9, "short"))
    world.run()
    assert "Starward Explained (long video)" in world.sent[0]


def test_youtube_wins_over_the_release_ledger_and_the_message_says_so(world):
    world.only("cl-world", _video("oldLong-w", 9.5), _video("oldShort-w", 9, "short"))
    _release(world.root, "cl-world",
             {"at": "2026-12-25T00:00:00Z", "video_id": "claimedLong", "kind": "long",
              "action": "scheduled", "publish_at": "2026-12-25T16:00:00Z"},
             {"at": "2026-12-25T01:00:00Z", "video_id": "newShortKpt", "kind": "short",
              "action": "kept_private", "reasons": ["2 of 8 frames off topic (limit 1)"]})
    world.run()
    text = world.sent[0]
    assert "Records say 25 Dec 2026, YouTube says 16 Dec 2026 (YouTube counted)." in text
    assert "Newest short kept private on 25 Dec 2026: 2 of 8 frames off topic (limit 1)." in text


def test_a_deleted_or_kept_private_row_is_not_an_upload_in_the_records():
    rows = [{"video_id": "a", "kind": "short", "action": "scheduled",
             "publish_at": "2026-12-11T05:00:00Z"},
            {"video_id": "a", "kind": "short", "action": "deleted"},
            {"video_id": "b", "kind": "long", "action": "scheduled",
             "publish_at": "2026-12-09T05:00:00Z"},
            {"video_id": "b", "kind": "long", "action": "cancel_failed"}]
    got = uw.release_records("\n".join(json.dumps(r) for r in rows) + "\nnot json")
    assert got["latest"]["short"] is None
    assert got["latest"]["long"] == uw.parse_time("2026-12-09T05:00:00Z")


def test_missing_files_do_not_read_as_fine(world, tmp_path):
    world.only("cl-world", _video("oldLong-w", 9.5), _video("freshShort-w", 0.5, "short"))
    assert uw.newest_log(tmp_path, "cl-world") == "no run log"
    world.run()
    assert "no run log" in world.sent[0] and "no release.jsonl" in world.sent[0]


def test_missing_token_file_is_a_failed_check(tmp_path):
    with pytest.raises(uw.CheckError, match="token file of cl-space is missing"):
        uw.access_token(tmp_path, "cl-space")


def test_utf16_log_from_powershell_is_read(tmp_path):
    d = tmp_path / "logs" / "cl-world"
    d.mkdir(parents=True)
    (d / "run_20261225.log").write_bytes(
        ("  \U0001f4dd Script ready\r\n  \U0001f6d1 FACT-CHECK GATE: critical claim unsupported: "
         "['48\\u202fBC']\r\n  memory of cl-world: 2 line(s)\r\n"
         "     VIDEO Corinth Canal - kept private: stays private\r\n").encode("utf-16"))
    got = uw.newest_log(tmp_path, "cl-world")
    assert got.endswith("FACT-CHECK GATE: critical claim unsupported: ['48 BC']")
    assert got.isascii()


def test_a_running_task_keeps_the_last_reason(tmp_path):
    """Review F8: the newest log of a run that is still going has no reason yet."""
    d = tmp_path / "logs" / "cl-world"
    d.mkdir(parents=True)
    (d / "run_20261225.log").write_text("FACT-CHECK GATE: refused", encoding="utf-8")
    (d / "run_20261226.log").write_text("Format today: EVERGREEN", encoding="utf-8")
    os.utime(d / "run_20261225.log", (1, 1))
    assert uw.newest_log(tmp_path, "cl-world").endswith("FACT-CHECK GATE: refused")


def test_api_error_sends_a_separate_check_failed_message(world):
    world.broken["cl-history"] = "YouTube API channels HTTP 403 quotaExceeded"
    world.only("cl-world", _video("oldLong-w", 9.5), _video("freshShort-w", 0.5, "short"))
    assert world.run() == 1
    late, failed = world.sent
    assert "Chronicle" not in late
    assert failed.startswith("Upload check FAILED (not an all-clear): Chronicle Lane - ")
    assert "quotaExceeded" in failed


def test_a_refused_token_is_a_failed_check_not_silence(world, monkeypatch):
    def refused(root, cid):
        raise uw.CheckError(f"token of {cid} refused (RefreshError: invalid_grant)")
    monkeypatch.setattr(uw, "access_token", refused)
    assert world.run(MONDAY) == 1
    assert len(world.sent) == 1 and "FAILED" in world.sent[0]
    assert "on schedule" not in world.sent[0]
    for name in ("ToolDojo", "Starward Explained", "World Mechanisms", "Chronicle Lane"):
        assert name in world.sent[0]


def test_a_token_of_another_channel_is_refused(world):
    with pytest.raises(uw.CheckError, match="not Chronicle Lane"):
        uw.fetch_uploads("cl-space", {"mine": "true"}, "Chronicle Lane", {}, {"long": 7}, NOW)


def test_one_alert_per_channel_per_day(world):
    world.only("cl-world", _video("oldLong-w", 9.5), _video("freshShort-w", 0.5, "short"))
    world.run()
    world.run(NOW + dt.timedelta(hours=12))                         # same IST day
    assert len(world.sent) == 1
    world.run(NOW + dt.timedelta(days=1))
    assert len(world.sent) == 2


def test_a_send_that_failed_is_tried_again(world):
    world.only("cl-world", _video("oldLong-w", 9.5), _video("freshShort-w", 0.5, "short"))
    world.send_ok = False
    assert world.run() == 1
    world.send_ok = True
    assert world.run(NOW + dt.timedelta(hours=12)) == 0
    assert len(world.sent) == 2


def test_all_clear_only_on_monday_and_once(world):
    for cid in TITLES:
        world.videos[cid] = [dict(v, id=f"{v['id']}-{cid}") for v in _fresh(now=MONDAY)]
    world.run(MONDAY)
    world.run(MONDAY + dt.timedelta(hours=12))
    assert world.sent == ["Upload watch: all channels on schedule (4 checked, 28 Dec)."]


def test_dry_run_sends_and_writes_nothing(world, capsys):
    world.only("cl-world", _video("oldLong-w", 9.5), _video("freshShort-w", 0.5, "short"))
    assert world.run(NOW, "--dry-run") == 0
    assert world.sent == []
    assert not (world.root / "logs" / "upload_watch" / "state.json").exists()
    out = capsys.readouterr().out
    assert sum(1 for line in out.splitlines() if " | long video: last " in line) == 4
    assert "WOULD SEND:" in out


def test_test_message_is_marked_and_does_not_use_up_the_days_alert(world):
    world.only("cl-world", _video("oldLong-w", 9.5), _video("freshShort-w", 0.5, "short"))
    world.run(NOW, "--test")
    world.run()
    assert world.sent[0].startswith("TEST - upload watch setup")
    assert world.sent[1].startswith("Upload missed: World Mechanisms")


def test_tooldojo_scheduled_long_is_believed_until_its_publish_time(world):
    world.only("tooldojo", _video("oldLong-t", 1.5), _video("freshShort-t", 0.2, "short"))
    row = {"status": "PUBLISHED", "timestamp": "2026-12-25T09:00:00",
           "publish_at": "2026-12-26T16:45:00Z",
           "youtube_url": "https://youtube.com/watch?v=schedLong01", "shorts": []}
    world.ledger = json.dumps(row)
    world.run()
    assert world.sent == []
    world.run(NOW + dt.timedelta(days=1))                  # past publish time, not on YouTube
    assert "ToolDojo (long video)" in world.sent[-1]


def test_a_closed_console_does_not_stop_the_alert(world, monkeypatch):
    class Closed:
        def write(self, *a):
            raise OSError(22, "Invalid argument")

        def flush(self):
            raise OSError(22, "Invalid argument")
    world.only("cl-world", _video("oldLong-w", 9.5), _video("freshShort-w", 0.5, "short"))
    monkeypatch.setattr(sys, "stdout", Closed())
    assert world.run() == 0
    assert len(world.sent) == 1 and world.sent[0].startswith("Upload missed: World Mechanisms")


def test_a_crash_of_the_check_is_reported(world, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(uw, "check_channel", boom)
    assert world.run() == 1
    assert world.sent == ["Upload check FAILED (not an all-clear): the check itself crashed - "
                          "RuntimeError: boom."]


def test_telegram_error_never_prints_the_token(monkeypatch):
    said = []
    monkeypatch.setattr(uw, "telegram_targets", lambda: [("PIS bot", "123:SECRET", "42")])

    def post(url, **k):
        raise ConnectionError(f"Max retries exceeded with url: {url}")
    monkeypatch.setattr(uw.requests, "post", post)
    assert uw.send("x", said.append) is False
    assert said and "SECRET" not in " ".join(said)


def test_send_reports_the_message_id_and_falls_back(monkeypatch):
    said, tried = [], []
    monkeypatch.setattr(uw, "telegram_targets",
                        lambda: [("first", "t1", "1"), ("second", "t2", "2")])

    class Answer:
        def __init__(self, code, body):
            self.status_code, self._body = code, body

        def json(self):
            return self._body

    def post(url, **k):
        tried.append(url)
        return (Answer(401, {"ok": False, "description": "Unauthorized"}) if len(tried) == 1
                else Answer(200, {"ok": True, "result": {"message_id": 77}}))
    monkeypatch.setattr(uw.requests, "post", post)
    assert uw.send("x", said.append) is True
    assert said[-1] == "telegram: ok=true message_id=77 via second"


def test_api_get_retries_then_raises_without_the_token(monkeypatch):
    calls = []

    def get(url, **k):
        calls.append(1)
        raise uw.requests.ConnectionError("down")
    monkeypatch.setattr(uw.requests, "get", get)
    with pytest.raises(uw.CheckError) as e:
        uw.api_get("SECRETTOKEN", "channels", {}, sleep=lambda s: None)
    assert len(calls) == 3 and "SECRETTOKEN" not in str(e.value)
