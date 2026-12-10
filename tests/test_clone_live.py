"""v3-CL.5: the clone live session — broadcast, encoder keeper, public check, own-video marathon.
No network, no ffmpeg: the API client, the process and the clock are fakes."""
import datetime as dt
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from factverse import clone_broadcast as cb  # noqa: E402

import clone_live  # noqa: E402

NOW = dt.datetime(2026, 12, 6, 3, 0, tzinfo=dt.timezone.utc)


class _Call:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class _FakeYT:
    def __init__(self, streams=(), broadcasts=()):
        self.streams = list(streams)
        self.broadcasts = list(broadcasts)
        self.log = []

    def liveStreams(self):
        yt = self

        class _S:
            def list(self, **k):
                return _Call(lambda: {"items": yt.streams})

            def insert(self, part, body):
                def go():
                    s = {"id": "s1", "snippet": body["snippet"], "cdn": {"ingestionInfo": {
                        "rtmpsIngestionAddress": "rtmps://a/live2", "streamName": "SECRET"}}}
                    yt.streams.append(s)
                    yt.log.append("stream.insert")
                    return s
                return _Call(go)
        return _S()

    def liveBroadcasts(self):
        yt = self

        class _B:
            def list(self, **k):
                want = k["broadcastStatus"]
                return _Call(lambda: {"items": [b for b in yt.broadcasts if b["_list"] == want]})

            def insert(self, part, body):
                yt.log.append(("insert", body))
                return _Call(lambda: {"id": "b-new"})

            def bind(self, part, id, streamId):
                yt.log.append(("bind", id, streamId))
                return _Call(lambda: {})

            def transition(self, broadcastStatus, id, part):
                yt.log.append(("transition", broadcastStatus, id))
                return _Call(lambda: {})
        return _B()


def test_cl_live_broadcast_keeps_auto_stop_off():
    body = cb.broadcast_body("LIVE <x>", "d", "unlisted", NOW)
    assert body["contentDetails"] == {"enableAutoStart": True, "enableAutoStop": False, "enableDvr": True}
    assert body["status"]["privacyStatus"] == "unlisted"
    assert body["snippet"]["title"] == "LIVE x"
    with pytest.raises(ValueError):
        cb.broadcast_body("t", "d", "everyone", NOW)


def test_cl_live_stream_is_created_once_then_reused():
    yt = _FakeYT()
    sid, ingest = cb.ensure_stream(yt, "Starward Explained")
    assert (sid, ingest) == ("s1", "rtmps://a/live2/SECRET")
    assert cb.ensure_stream(yt, "Starward Explained")[0] == "s1"
    assert yt.log.count("stream.insert") == 1


def test_cl_live_resumes_the_same_broadcast():
    waiting = {"id": "b-old", "_list": "active", "snippet": {"title": "T"},
               "status": {"lifeCycleStatus": "live", "privacyStatus": "public"},
               "contentDetails": {"boundStreamId": "s1"}}
    yt = _FakeYT(broadcasts=[waiting])
    assert cb.open_broadcast(yt, "s1", "T", "d", "public", NOW) == "b-old"
    assert yt.log == []
    # another privacy is another broadcast: an unlisted test never reuses a public one
    assert cb.open_broadcast(yt, "s1", "T", "d", "unlisted", NOW) == "b-new"
    assert yt.log[-1] == ("bind", "b-new", "s1")
    assert cb.close_broadcast(yt, "b-new") == "complete"


def test_cl_live_not_enabled_is_recognised():
    assert cb.not_enabled(Exception('403 ... "The user is not enabled for live streaming."'))
    assert cb.not_enabled(Exception('403 ... "The user is blocked from live streaming."'))
    assert not cb.not_enabled(Exception("quota exceeded"))


def test_cl_live_public_page_is_the_proof():
    class _R:
        def __init__(self, code, text):
            self.status_code, self.text = code, text

    assert cb.public_is_live("x", get=lambda *a, **k: _R(200, '"isLiveNow":true')) is True
    assert cb.public_is_live("x", get=lambda *a, **k: _R(200, '"isLiveNow":false')) is False
    assert cb.public_is_live("x", get=lambda *a, **k: _R(429, "")) is None

    def _boom(*a, **k):
        raise OSError("down")
    assert cb.public_is_live("x", get=_boom) is None


class _Proc:
    def __init__(self, clock, lives_s):
        self.clock, self.dies = clock, clock["now"] + lives_s
        self.stderr = None

    def poll(self):
        return 1 if self.clock["now"] >= self.dies else None

    def kill(self):
        self.dies = self.clock["now"]


def _cl_clock():
    c = {"now": 0.0}
    return c, (lambda: c["now"]), (lambda s: c.__setitem__("now", c["now"] + s))


def test_cl_live_restarts_a_dead_encoder_and_checks_the_page():
    c, clock, sleep = _cl_clock()
    lives = iter([300, 10_000])
    checks, lefts = [], []

    def _rebuild(left):
        lefts.append(left)
        return ["ffmpeg", str(left)]

    res = clone_live.keep_encoder(None, "KEY", 1000, on_check=lambda: checks.append(c["now"]),
                                  popen=lambda *a, **k: _Proc(c, next(lives)), clock=clock,
                                  sleep=sleep, check_s=200, rebuild=_rebuild)
    assert res["ok"] and res["starts"] == 2
    assert lefts[1] < lefts[0]                       # the restart asks only for the time left
    assert checks


def test_cl_live_gives_up_after_repeated_fast_deaths():
    c, clock, sleep = _cl_clock()
    res = clone_live.keep_encoder(["x"], "KEY", 100_000, popen=lambda *a, **k: _Proc(c, 5),
                                  clock=clock, sleep=sleep)
    assert not res["ok"] and res["starts"] == clone_live.MAX_FAST_DEATHS


def test_cl_live_marathon_replays_only_public_videos(tmp_path):
    for n in ("a.mp4", "b.mp4"):
        (tmp_path / n).write_text("x")
    log = [{"youtube_url": "https://youtube.com/watch?v=AAAAAAAAAAA", "video": "a.mp4", "title": "A"},
           {"youtube_url": "https://youtube.com/watch?v=BBBBBBBBBBB", "video": "b.mp4", "title": "B"},
           {"youtube_url": "https://youtube.com/watch?v=CCCCCCCCCCC", "video": "gone.mp4"},
           {"youtube_url": None, "video": "a.mp4"}]
    statuses = {"AAAAAAAAAAA": "public", "BBBBBBBBBBB": "private", "CCCCCCCCCCC": "public"}
    assert clone_live.public_library(log, statuses, tmp_path) == [(tmp_path / "a.mp4", "A")]


def test_cl_live_marathon_command():
    a = clone_live.marathon_args("list.txt", "rtmps://x/KEY", 6000, 600, "nvenc",
                                 "REPLAY - Chronicle: 'Lane'")
    assert a[a.index("-stream_loop") + 1] == "-1" and a[a.index("-g") + 1] == "60"
    assert "h264_nvenc" in a and a[-1] == "rtmps://x/KEY"
    vf = a[a.index("-vf") + 1]
    assert "text='REPLAY - Chronicle Lane'" in vf           # quotes and colons cannot break the graph
    assert "libx264" in clone_live.marathon_args("l", "o", 6000, 5)
    assert clone_live.concat_list([Path("C:/a/it's.mp4")]) == "file 'C:/a/it'\\''s.mp4'\n"


def test_cl_live_sessions_stay_under_twelve_hours_and_default_to_unlisted():
    import inspect
    assert clone_live.MAX_HOURS < 12
    src = inspect.getsource(clone_live.main)
    assert 'default="unlisted"' in src


def test_cl6_auto_slot_tests_once_before_it_goes_public(tmp_path):
    import clone_live
    calls, marker = [], tmp_path / "live_tested.json"
    result = {"rc": 3}

    def run(cid, kind, minutes, privacy, kbps, min_hours):
        calls.append((minutes, privacy))
        return result["rc"]

    assert clone_live.auto_session("cl-space", "board", 11.5, 3000, 3, marker, run) == 3
    assert calls == [(5, "unlisted")] and not marker.exists()
    calls.clear()
    result["rc"] = 0
    assert clone_live.auto_session("cl-space", "board", 11.5, 3000, 3, marker, run) == 0
    assert calls == [(5, "unlisted"), (690.0, "public")] and marker.exists()
    calls.clear()
    clone_live.auto_session("cl-space", "board", 11.5, 3000, 3, marker, run)
    assert calls == [(690.0, "public")]
