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


class _Videos:
    def __init__(self, log, fail=False):
        self.log, self.fail, self.updated = log, fail, None

    def update(self, part, body):
        if self.fail:
            raise RuntimeError("quota")
        self.updated = (part, body)
        return _Call({"id": body["id"]}, self.log, "tags")


class _YT:
    def __init__(self, streams, by_status, tags_fail=False):
        self.log = []
        self._s, self._b = _Streams(streams), _Broadcasts(by_status, self.log)
        self._v = _Videos(self.log, tags_fail)

    def videos(self):
        return self._v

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


def test_l7_body_is_public_auto_start_auto_stop_with_the_contract_title():
    body = lb.broadcast_body(NOW)
    assert body["snippet"]["title"] == ("🔴 AI Tools LIVE: New AI Tools Today & AI News Live"
                                        " | ToolDojo Radar | 2026-11-25")
    assert len(body["snippet"]["title"]) <= 100
    desc = body["snippet"]["description"]
    assert desc.startswith("🔴 AI tools LIVE: new AI tools today")
    # the v3-L.2 section 3 disclosure is still there, verbatim
    assert "An automated live board of AI tools trending right now." in desc
    assert "comments are read afterwards." in desc
    assert "(narration in English)" in desc and len(desc) <= 5000
    assert body["snippet"]["scheduledStartTime"] == "2026-11-24T20:01:00Z"
    assert body["status"] == {"privacyStatus": "public", "selfDeclaredMadeForKids": False}
    assert body["contentDetails"]["enableAutoStart"] is True
    assert body["contentDetails"]["enableAutoStop"] is True


def test_l7_ensure_does_nothing_when_one_is_already_waiting():
    yt = _YT([_stream("S1")], {"upcoming": [_bcast("B1", "S1", "ready")]})
    assert lb.ensure(yt, NOW) == ("exists", "B1", "S1")
    assert yt.log == []


def test_l7_ensure_inserts_then_binds_to_the_laptops_stream():
    yt = _YT([_stream("S1"), _stream("S2")],
             {"all": [_bcast("EN2ts_mLYaQ", "S2", "complete")]})
    assert lb.ensure(yt, NOW) == ("created", "NEWBCAST001", "S2")
    assert yt.log == ["insert", "bind", "tags"]
    assert yt.liveBroadcasts().bound == ("NEWBCAST001", "S2")
    part, body = yt.videos().updated
    inserted = yt.liveBroadcasts().inserted["snippet"]
    assert part == "snippet" and body["id"] == "NEWBCAST001"
    # a snippet update replaces the snippet: title and description go back unchanged
    assert body["snippet"]["title"] == inserted["title"]
    assert body["snippet"]["description"] == inserted["description"]
    assert body["snippet"]["categoryId"] == "28"
    tags = body["snippet"]["tags"]
    for want in ("ai tools live", "new ai tools today", "ai news live", "ai tools hindi"):
        assert want in tags
    assert len(",".join(tags)) <= 500


def test_l7_tags_failure_still_reports_the_created_broadcast(capsys):
    yt = _YT([_stream("S1", "active")], {}, tags_fail=True)
    assert lb.ensure(yt, NOW) == ("created", "NEWBCAST001", "S1")
    assert yt.log == ["insert", "bind"]
    assert "tags not set: RuntimeError" in capsys.readouterr().out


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
