"""v3-L.7 core: factverse/live_broadcast.py keeps a public broadcast waiting on the key."""
import datetime as dt
from pathlib import Path

from factverse import live_broadcast as lb

ROOT = Path(__file__).resolve().parent.parent
NOW = dt.datetime(2026, 11, 24, 20, 0, 0)          # 01:30 IST on 11-25


def _stream(sid, status="inactive"):
    return {"id": sid, "status": {"streamStatus": status}}


def _bcast(bid, stream, life="complete", start="2026-11-24T02:00:00Z"):
    return {"id": bid, "status": {"lifeCycleStatus": life},
            "contentDetails": {"boundStreamId": stream},
            "snippet": {"actualStartTime": start}}


class _Call:
    def __init__(self, value, log=None, name=""):
        self.value, self.log, self.name = value, log, name

    def execute(self):
        if self.log is not None:
            self.log.append(self.name)
        return self.value


class _Broadcasts:
    def __init__(self, by_status, log):
        self.by_status, self.log = by_status, log
        self.inserted, self.bound = None, None

    def list(self, **kw):
        return _Call({"items": self.by_status.get(kw["broadcastStatus"], [])})

    def insert(self, part, body):
        self.inserted = body
        return _Call({"id": "NEWBCAST001"}, self.log, "insert")

    def bind(self, part, id, streamId):
        self.bound = (id, streamId)
        return _Call({"id": id}, self.log, "bind")


class _Streams:
    def __init__(self, items):
        self.items = items

    def list(self, **kw):
        assert "cdn" not in kw["part"]            # never fetch the ingestion key
        return _Call({"items": self.items})


class _YT:
    def __init__(self, streams, by_status):
        self.log = []
        self._s, self._b = _Streams(streams), _Broadcasts(by_status, self.log)

    def liveStreams(self):
        return self._s

    def liveBroadcasts(self):
        return self._b


def test_l7_pick_stream_prefers_the_one_receiving_data():
    streams = [_stream("S1"), _stream("S2", "active")]
    assert lb.pick_stream(streams, [_bcast("B1", "S1")]) == "S2"


def test_l7_pick_stream_falls_back_to_the_newest_broadcasts_stream():
    streams = [_stream("S1"), _stream("S2")]
    old = _bcast("B1", "S1", start="2026-10-05T17:36:10Z")
    new = _bcast("B2", "S2", start="2026-11-24T02:00:00Z")
    assert lb.pick_stream(streams, [old, new]) == "S2"
    assert lb.pick_stream([_stream("S9")], []) == "S9"
    assert lb.pick_stream([_stream("S1"), _stream("S2")], []) == ""      # cannot tell


def test_l7_waiting_broadcast_counts_only_open_states_on_that_stream():
    assert lb.waiting_broadcast([_bcast("B1", "S1", "complete")], "S1") == ""
    assert lb.waiting_broadcast([_bcast("B1", "S2", "ready")], "S1") == ""
    assert lb.waiting_broadcast([_bcast("B1", "S1", "ready")], "S1") == "B1"
    assert lb.waiting_broadcast([_bcast("B1", "S1", "live")], "S1") == "B1"


def test_l7_body_is_public_auto_start_no_auto_stop_with_the_contract_title():
    body = lb.broadcast_body(NOW)
    assert body["snippet"]["title"] == ("New AI Tools Today: Free & Open-Source Picks Trending "
                                         "on GitHub + Hugging Face | Nov 25")
    assert len(body["snippet"]["title"]) <= 100                  # YouTube's title limit
    desc = body["snippet"]["description"]
    assert desc.startswith("Which new AI tools are worth trying today?")
    assert "automated" not in desc.lower() and "nobody is watching" not in desc.lower()
    assert "AI voice" in desc                                    # disclosure kept
    assert body["snippet"]["scheduledStartTime"] == "2026-11-24T20:01:00Z"
    assert body["status"] == {"privacyStatus": "public", "selfDeclaredMadeForKids": False}
    assert body["contentDetails"]["enableAutoStart"] is True
    assert body["contentDetails"]["enableAutoStop"] is False     # owner 2026-11-30


def test_l7_ensure_does_nothing_when_one_is_already_waiting():
    yt = _YT([_stream("S1")], {"upcoming": [_bcast("B1", "S1", "ready")]})
    assert lb.ensure(yt, NOW) == ("exists", "B1", "S1")
    assert yt.log == []


def test_l7_ensure_inserts_then_binds_to_the_laptops_stream():
    yt = _YT([_stream("S1"), _stream("S2")],
             {"all": [_bcast("EN2ts_mLYaQ", "S2", "complete")]})
    assert lb.ensure(yt, NOW) == ("created", "NEWBCAST001", "S2")
    assert yt.log == ["insert", "bind"]
    assert yt.liveBroadcasts().bound == ("NEWBCAST001", "S2")


def test_l7_ensure_creates_nothing_when_the_stream_is_ambiguous():
    yt = _YT([_stream("S1"), _stream("S2")], {})
    assert lb.ensure(yt, NOW)[0] == "no_stream"
    assert yt.log == []


def test_l7_main_never_raises(monkeypatch, capsys):
    monkeypatch.setenv("LIVE_BROADCAST", "0")
    assert lb.main() == 0 and "off" in capsys.readouterr().out
    monkeypatch.setenv("LIVE_BROADCAST", "1")
    monkeypatch.setattr(lb, "_youtube", lambda: 1 / 0)
    assert lb.main() == 0 and "skipped" in capsys.readouterr().out


def test_l7_workflow_runs_the_module_with_the_token_only():
    wf = (ROOT / ".github" / "workflows" / "live_broadcast.yml").read_text(encoding="utf-8")
    assert "python -m factverse.live_broadcast" in wf
    assert "YT_TOKEN_B64" in wf
    assert "YT_STREAM_KEY" not in wf                    # the key never leaves the laptop
    assert "workflow_dispatch" in wf


# ------------------------------------------------------------------ growth-C6 metadata refresh
def test_c6_wanted_snippet_replaces_only_the_old_keeper_title():
    old = {"title": "ToolDojo Radar LIVE | AI Tools & Models | 2026-12-05"}
    want = lb.wanted_snippet(old, "2026-12-05T00:26:00Z")
    assert want["title"].endswith("| Dec 5") and want["title"].startswith("New AI Tools Today")
    assert want["categoryId"] == "28" and "new ai tools" in want["tags"]
    assert sum(len(t) for t in want["tags"]) < 500                # YouTube's tag budget
    assert lb.wanted_snippet({"title": "A title the owner typed"}, "") is None
    assert lb.wanted_snippet({"title": lb.title_for(dt.datetime(2026, 12, 5))}, "") is None


def test_c6_wanted_snippet_dates_by_the_ist_start_day():
    late_utc = {"title": "ToolDojo Radar LIVE | x"}
    assert lb.wanted_snippet(late_utc, "2026-12-05T20:00:00Z")["title"].endswith("| Dec 6")
    assert lb.wanted_snippet(late_utc, "garbage")["title"].startswith("New AI Tools Today")


class _Videos:
    def __init__(self, items):
        self.items, self.updated = items, None

    def list(self, **kw):
        return _Call({"items": self.items})

    def update(self, part, body):
        self.updated = body
        return _Call({})


def test_c6_refresh_meta_updates_an_old_broadcast_once():
    vids = _Videos([{"id": "B1", "snippet": {"title": "ToolDojo Radar LIVE | AI | 2026-12-05"},
                     "liveStreamingDetails": {"actualStartTime": "2026-12-05T00:26:00Z"}}])
    yt = type("YT", (), {"videos": lambda self: vids})()
    day = dt.datetime(2026, 12, 5, 1)
    assert lb.refresh_meta(yt, "B1", now=day) is True
    assert vids.updated["id"] == "B1" and vids.updated["snippet"]["title"].endswith("Dec 5")
    vids.items[0]["snippet"]["title"] = vids.updated["snippet"]["title"]
    vids.updated = None
    assert lb.refresh_meta(yt, "B1", now=day) is False and vids.updated is None


def test_live_redated_snippet_moves_only_the_keeper_title_to_today():
    old = {"title": lb.title_for(dt.datetime(2026, 12, 6)), "description": "edited by hand",
           "tags": ["a"], "categoryId": "28"}
    want = lb.redated_snippet(old, dt.datetime(2026, 12, 9, 19, 0))     # 00:30 IST on Dec 10
    assert want["title"].endswith("| Dec 10") and want["description"] == "edited by hand"
    assert want["tags"] == ["a"] and want["categoryId"] == "28"
    assert lb.redated_snippet(want, dt.datetime(2026, 12, 10, 5, 0)) is None
    assert lb.redated_snippet({"title": "A title the owner typed"}, dt.datetime(2026, 12, 10)) is None
