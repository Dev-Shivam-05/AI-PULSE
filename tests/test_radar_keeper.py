"""Radar Live: each session dispatches the broadcast keeper before the encoder connects
(2026-12-01: the keeper's cron fired once in 20 h, so the stream ran unseen all morning).
Pure functions and stubs only: no git, no network, no ffmpeg (CLAUDE.md)."""
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import radar_live as rl                 # noqa: E402

KEEPER_NOW = datetime(2026, 12, 1, 6, 0, 0, tzinfo=timezone.utc)
KEEPER_TOKEN = "gho_FAKE_TOKEN_1234567890"


def _keeper_run(created="2026-12-01T06:00:05Z", status="completed", conclusion="success"):
    return {"created_at": created, "status": status, "conclusion": conclusion}


class _KeeperResp:
    def __init__(self, code=200, data=None):
        self.status_code = code
        self._data = data

    def json(self):
        return self._data


def _keeper_clock():
    t = {"now": 0.0}

    def clock():
        return t["now"]

    def sleep(s):
        t["now"] += s
    return clock, sleep


def test_github_token_reads_the_password_line_without_prompting():
    seen = {}

    def run(cmd, **kw):
        seen.update(cmd=cmd, **kw)
        return SimpleNamespace(returncode=0, stdout=f"protocol=https\nhost=github.com\n"
                                                    f"username=x\npassword={KEEPER_TOKEN}\n")
    assert rl.github_token(run=run) == KEEPER_TOKEN
    assert seen["cmd"] == ["git", "credential", "fill"]
    assert "host=github.com" in seen["input"]
    assert seen["env"]["GCM_INTERACTIVE"] == "never"
    assert seen["env"]["GIT_TERMINAL_PROMPT"] == "0"


def test_github_token_is_empty_on_failure():
    assert rl.github_token(run=lambda *a, **k: SimpleNamespace(returncode=1, stdout="")) == ""

    def boom(*a, **k):
        raise OSError("no git")
    assert rl.github_token(run=boom) == ""
    assert rl.github_token(run=lambda *a, **k: SimpleNamespace(returncode=0, stdout="x=1")) == ""


def test_keeper_run_state_waits_for_a_run_newer_than_the_dispatch():
    since = "2026-12-01T05:59:00Z"
    assert rl.keeper_run_state(None, since) is None
    assert rl.keeper_run_state({"workflow_runs": "bad"}, since) is None
    old = _keeper_run(created="2026-11-30T16:49:49Z")
    assert rl.keeper_run_state({"workflow_runs": [old]}, since) is None
    going = _keeper_run(status="in_progress", conclusion=None)
    assert rl.keeper_run_state({"workflow_runs": [going, old]}, since) == ""
    assert rl.keeper_run_state({"workflow_runs": [_keeper_run(), old]}, since) == "success"
    assert rl.keeper_run_state({"workflow_runs": [_keeper_run(conclusion="failure")]},
                               since) == "failure"


def test_ensure_broadcast_dispatches_then_waits_for_the_run(monkeypatch):
    monkeypatch.setenv("LIVE_BROADCAST", "1")
    monkeypatch.setattr(rl, "_SECRETS", [])
    calls = []
    answers = [_KeeperResp(200, {"workflow_runs": []}),
               _KeeperResp(200, {"workflow_runs": [_keeper_run(status="queued", conclusion=None)]}),
               _KeeperResp(200, {"workflow_runs": [_keeper_run()]})]

    def post(url, **kw):
        calls.append(("post", url, kw))
        return _KeeperResp(204)

    def get(url, **kw):
        calls.append(("get", url, kw))
        return answers.pop(0)
    clock, sleep = _keeper_clock()
    out = rl.ensure_broadcast(token_fn=lambda: KEEPER_TOKEN, post=post, get=get,
                              now=KEEPER_NOW, clock=clock, sleep=sleep)
    assert out == "keeper run success"
    assert KEEPER_TOKEN not in out
    kind, url, kw = calls[0]
    assert kind == "post" and url.endswith("/actions/workflows/live_broadcast.yml/dispatches")
    assert kw["json"] == {"ref": "main"}
    assert kw["headers"]["Authorization"] == f"Bearer {KEEPER_TOKEN}"
    assert [c[0] for c in calls] == ["post", "get", "get", "get"]
    assert calls[1][1].endswith("/actions/workflows/live_broadcast.yml/runs")
    assert KEEPER_TOKEN in rl._SECRETS      # so log() redacts it if anything quotes it


def test_ensure_broadcast_gives_up_after_the_cap(monkeypatch):
    monkeypatch.setenv("LIVE_BROADCAST", "1")
    monkeypatch.setattr(rl, "_SECRETS", [])
    clock, sleep = _keeper_clock()
    out = rl.ensure_broadcast(token_fn=lambda: KEEPER_TOKEN,
                              post=lambda *a, **k: _KeeperResp(204),
                              get=lambda *a, **k: _KeeperResp(200, {"workflow_runs": []}),
                              now=KEEPER_NOW, clock=clock, sleep=sleep, wait=60)
    assert out == "keeper run not finished after 60s; connecting anyway"
    assert clock() >= 60


def test_ensure_broadcast_is_fail_soft_and_never_leaks_the_token(monkeypatch):
    monkeypatch.setenv("LIVE_BROADCAST", "1")
    monkeypatch.setattr(rl, "_SECRETS", [])
    clock, sleep = _keeper_clock()
    tok = lambda: KEEPER_TOKEN                                  # noqa: E731

    def boom(url, **kw):
        raise ConnectionError(f"Max retries exceeded, Authorization: Bearer {KEEPER_TOKEN}")
    out = rl.ensure_broadcast(token_fn=tok, post=boom, get=boom, now=KEEPER_NOW,
                              clock=clock, sleep=sleep)
    assert out.startswith("keeper skipped: ConnectionError")
    assert KEEPER_TOKEN not in out
    refused = rl.ensure_broadcast(token_fn=tok, post=lambda *a, **k: _KeeperResp(403),
                                  get=boom, now=KEEPER_NOW, clock=clock, sleep=sleep)
    assert refused == "keeper dispatch refused: HTTP 403"
    # a failing status read is retried, not fatal
    reads = [ValueError("bad json"), _KeeperResp(200, {"workflow_runs": [_keeper_run()]})]

    def flaky(url, **kw):
        r = reads.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    assert rl.ensure_broadcast(token_fn=tok, post=lambda *a, **k: _KeeperResp(204), get=flaky,
                               now=KEEPER_NOW, clock=clock, sleep=sleep) == "keeper run success"


def _keeper_main(monkeypatch, tmp_path, argv):
    monkeypatch.setattr(rl, "LOG", tmp_path / "radar_live.log")
    monkeypatch.setattr(rl, "SESSIONS", tmp_path / "radar_sessions.jsonl")
    monkeypatch.setattr(rl, "_SECRETS", [])
    monkeypatch.setattr(rl, "fetch_manifest", lambda: None)
    monkeypatch.setattr(rl, "schedule_installed", lambda: False)
    monkeypatch.setattr(rl, "keep_awake", lambda on: None)
    monkeypatch.setenv("YT_STREAM_KEY", "abcd-1234-efgh")
    monkeypatch.setenv("YT_STREAM_URL", "rtmps://a.rtmps.youtube.com/live2")
    seen = {}

    def session(dest, *a, **k):
        seen.update(k)
        return {"status": "ok"}
    monkeypatch.setattr(rl, "run_session", session)
    assert rl.main(argv) == 0
    return seen


def test_a_real_session_dispatches_the_keeper_and_a_local_test_never_does(monkeypatch, tmp_path):
    assert _keeper_main(monkeypatch, tmp_path, [])["keeper"] is rl.ensure_broadcast
    assert _keeper_main(monkeypatch, tmp_path, ["--out", str(tmp_path / "x.flv"),
                                                "--minutes", "1"])["keeper"] is None


def test_ensure_broadcast_respects_the_kill_switch_and_a_missing_credential(monkeypatch):
    monkeypatch.setenv("LIVE_BROADCAST", "0")
    never = lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not be called"))  # noqa: E731
    assert rl.ensure_broadcast(token_fn=never, post=never, get=never) == "off (live_broadcast)"
    monkeypatch.setenv("LIVE_BROADCAST", "1")
    assert rl.ensure_broadcast(token_fn=lambda: "", post=never, get=never) == \
        "no GitHub credential in git; relying on the keeper's cron"


# ---- mid-session keeper (2026-12-03: a restart outlived the broadcast) ----
def test_keeper_settled_only_when_another_run_cannot_help():
    assert rl.keeper_settled("keeper run success")
    assert rl.keeper_settled("off (live_broadcast)")
    assert rl.keeper_settled("no GitHub credential in git; relying on the keeper's cron")
    for s in ("keeper skipped: ConnectionError: x", "keeper dispatch refused: HTTP 403",
              "keeper run failure", "keeper run not finished after 240s; connecting anyway",
              "still running; connected anyway", "", None):
        assert not rl.keeper_settled(s)


def test_public_live_reads_the_page_like_live_metrics():
    page = lambda t: (lambda *a, **k: SimpleNamespace(text=t))  # noqa: E731
    assert rl.public_live(get=page('x "isLiveNow":true y'), handle="h") is True
    assert rl.public_live(get=page('"text":"1,203 watching now"'), handle="h") is True
    assert rl.public_live(get=page('"isLiveNow":false'), handle="h") is False
    seen = {}

    def get(url, **kw):
        seen["url"] = url
        raise ConnectionError("offline")
    assert rl.public_live(get=get, handle="tooldojo") is None
    assert seen["url"] == "https://www.youtube.com/@tooldojo/live"


def _redo_run(redo):
    """One tick that starts the keeper, then the tick that reads its result."""
    assert redo.tick() is None
    redo.thread.join(timeout=5)
    return redo.tick()


def test_keeper_redo_runs_after_a_restart_and_reconnects_once_when_not_live(monkeypatch, tmp_path):
    monkeypatch.setattr(rl, "LOG", tmp_path / "radar_live.log")
    calls = []
    redo = rl.KeeperRedo(lambda: calls.append(1) or "keeper run success",
                         clock=lambda: 0.0, live=lambda: False)
    assert redo.tick() is None and not calls          # nothing until a restart
    redo.restarted()
    assert _redo_run(redo) == "reconnect"
    assert calls == [1]
    redo.restarted()                                  # the reconnect it asked for ...
    assert redo.tick() is None and redo.thread is None  # ... runs nothing again
    assert calls == [1]
    redo.restarted()                                  # a real failure later does
    assert _redo_run(redo) == "reconnect" and calls == [1, 1]


def test_keeper_redo_leaves_a_live_or_unreadable_channel_alone(monkeypatch, tmp_path):
    monkeypatch.setattr(rl, "LOG", tmp_path / "radar_live.log")
    for live in (True, None):
        redo = rl.KeeperRedo(lambda: "keeper run success", clock=lambda: 0.0,
                             live=lambda v=live: v)
        redo.restarted()
        assert _redo_run(redo) is None


def test_keeper_redo_retries_an_unsettled_run_after_the_wait(monkeypatch, tmp_path):
    monkeypatch.setattr(rl, "LOG", tmp_path / "radar_live.log")
    t = {"now": 100.0}
    answers = ["keeper skipped: ConnectionError: offline", "keeper run success"]
    redo = rl.KeeperRedo(lambda: answers.pop(0), clock=lambda: t["now"], live=lambda: False)
    redo.want()                                       # the start-of-session run failed
    assert _redo_run(redo) is None
    assert redo.tick() is None and redo.thread is None   # waits KEEPER_WAIT s
    t["now"] += rl.KEEPER_WAIT
    assert _redo_run(redo) == "reconnect"
    assert "keeper skipped: ConnectionError" in (tmp_path / "radar_live.log").read_text("utf-8")


def test_keeper_redo_without_a_keeper_never_runs():
    redo = rl.KeeperRedo(None)
    redo.want()
    redo.restarted()
    assert redo.tick() is None and redo.thread is None
