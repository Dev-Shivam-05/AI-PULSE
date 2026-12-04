"""v3-CL.5: private-first clone uploads, honest Shorts metadata and the local render runner."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from factverse import clone_ops  # noqa: E402
from factverse import config as fv  # noqa: E402

import clone_run  # noqa: E402


def _cl_channel(monkeypatch, cid="cl-space", **settings):
    monkeypatch.delenv("UPLOAD_PRIVACY", raising=False)
    monkeypatch.delenv("YOUTUBE_CATEGORY", raising=False)
    monkeypatch.setattr(fv, "CHANNEL_ID", cid)
    for k, v in settings.items():
        monkeypatch.setitem(fv.CONFIG, k, v)


def test_cl_tooldojo_is_never_forced_private(monkeypatch):
    _cl_channel(monkeypatch, cid="", upload_privacy="private", youtube_category="27")
    assert clone_ops.private_only() is False
    assert clone_ops.category_id() == "28"
    assert clone_ops.playlist_title("Free AI Tools, Tested") == "Free AI Tools, Tested"


@pytest.mark.parametrize("value,armed", [("private", False), ("", False), ("public", False),
                                         ("schedul", False), ("schedule", True),
                                         (" Schedule ", True)])
def test_cl_uploads_are_private_and_only_the_word_schedule_arms_release(monkeypatch, value, armed):
    _cl_channel(monkeypatch, upload_privacy=value)
    assert clone_ops.private_only() is True
    assert clone_ops.armed() is armed


def test_cl_every_channel_file_is_armed_by_the_owners_order():
    """2026-12-05: the owner ordered public posting; the release gate still decides per video."""
    import json
    for cid in clone_run.CLONES:
        cfg = json.loads((ROOT / "channels" / f"{cid}.json").read_text(encoding="utf-8"))
        assert cfg["upload_privacy"] == "schedule", cid
        assert cfg["youtube_category"].isdigit(), cid


def _cl_fake_youtube(monkeypatch, sent):
    """Stub the Google client the way the engine imports it (inside the function)."""
    import types

    class _Req:
        def next_chunk(self):
            return None, {"id": "abcdefghijk"}

    class _Videos:
        def insert(self, part, body, media_body):
            sent.append(body)
            return _Req()

    discovery = types.ModuleType("googleapiclient.discovery")
    discovery.build = lambda *a, **k: types.SimpleNamespace(videos=lambda: _Videos())
    http = types.ModuleType("googleapiclient.http")
    http.MediaFileUpload = lambda *a, **k: object()
    pkg = types.ModuleType("googleapiclient")
    monkeypatch.setitem(sys.modules, "googleapiclient", pkg)
    monkeypatch.setitem(sys.modules, "googleapiclient.discovery", discovery)
    monkeypatch.setitem(sys.modules, "googleapiclient.http", http)


@pytest.mark.parametrize("mode", ["private", "schedule"])
def test_cl_engine_upload_body(monkeypatch, mode):
    """Even an armed channel uploads private with no publish time: the release gate sets it."""
    from factverse import ai_pipeline as ap
    _cl_channel(monkeypatch, upload_privacy=mode, youtube_category="27")
    sent = []
    _cl_fake_youtube(monkeypatch, sent)
    monkeypatch.setattr(ap.eng, "yt_auth", lambda: object())
    url = ap.eng.yt_upload("v.mp4", "T", "D", ["a b"], publish_at="2026-12-06T14:00:00Z")
    assert url.endswith("abcdefghijk")
    status = sent[0]["status"]
    assert status["privacyStatus"] == "private"
    assert "publishAt" not in status
    assert sent[0]["snippet"]["categoryId"] == "27"


def test_cl_engine_private_even_without_a_slot(monkeypatch):
    from factverse import ai_pipeline as ap
    _cl_channel(monkeypatch, upload_privacy="private")
    sent = []
    _cl_fake_youtube(monkeypatch, sent)
    monkeypatch.setattr(ap.eng, "yt_auth", lambda: object())
    ap.eng.yt_upload("v.mp4", "T", "D", [], is_short=True)
    assert sent[0]["status"]["privacyStatus"] == "private"     # the engine's default is public


def test_cl_shorts_meta_says_only_what_the_video_checked():
    script = {"title": "Actium: How Land Power Won", "source_url": "https://en.wikipedia.org/wiki/Battle_of_Actium"}
    meta = clone_ops.shorts_meta(script, ["400 ships at Actium"], 2, "#History")
    assert meta[0]["title"] == "400 ships at Actium #Shorts"
    assert meta[1]["title"] == "Actium: How Land Power Won Part 2 #Shorts"
    for m in meta:
        assert script["source_url"] in m["description"]
        assert "#History #Shorts" in m["description"]
        assert len(m["title"]) <= 100
    assert clone_ops.shorts_meta(script, [], 1, "")[0]["title"] == "Actium: How Land Power Won #Shorts"
    assert clone_ops.shorts_meta(script, None, 0, "") == []


def test_cl_duplicate_guard_reads_this_channels_ledger(monkeypatch, tmp_path):
    """ToolDojo publishing today must not make a clone skip its own day."""
    from factverse import ai_pipeline as ap
    asked = []

    class _R:
        returncode = 1
        stdout = ""

    def _run(cmd, **k):
        asked.append(cmd)
        return _R()

    import subprocess
    monkeypatch.delenv("FORCE_PUBLISH", raising=False)
    monkeypatch.setattr(subprocess, "run", _run)
    monkeypatch.setattr(ap, "RUNS_LOG", tmp_path / "none.jsonl")
    for cid, rel in (("", "state/runs.jsonl"), ("cl-space", "state/cl-space/runs.jsonl")):
        asked.clear()
        monkeypatch.setattr(ap.fv, "CHANNEL_ID", cid)
        assert ap.already_published_today() is False
        assert ["git", "show", f"origin/main:{rel}"] in asked


# ------------------------------------------------------------------ the local runner

def test_cl_run_env_keeps_tooldojo_secrets_out():
    base = {"PATH": "x", "GEMINI_API_KEY": "tooldojo", "YT_STREAM_KEY": "tooldojo-key"}
    env = clone_run.channel_env("cl-history", base, {"GROQ_API_KEY": "g"})
    assert env["GEMINI_API_KEY"] == "" and env["YT_STREAM_KEY"] == ""
    assert env["GROQ_API_KEY"] == "g" and env["FV_CHANNEL"] == "cl-history" and env["PATH"] == "x"
    env = clone_run.channel_env("cl-space", base, {"GEMINI_API_KEY": "own"})
    assert env["GEMINI_API_KEY"] == "own"


def test_cl_run_env_file(tmp_path):
    f = tmp_path / ".env"
    f.write_bytes('﻿# c\nGROQ_API_KEY="abc"\nEMPTY=\n'.encode("utf-8"))
    assert clone_run.read_env_file(f) == {"GROQ_API_KEY": "abc", "EMPTY": ""}
    assert clone_run.read_env_file(tmp_path / "nope") == {}


def test_cl_run_names_the_missing_owner_steps(tmp_path):
    (tmp_path / "channels" / "cl-world").mkdir(parents=True)
    assert len(clone_run.missing_steps("cl-world", tmp_path)) == 2
    for n in ("client_secret.json", "youtube_token.pickle"):
        (tmp_path / "channels" / "cl-world" / n).write_text("x")
    assert clone_run.missing_steps("cl-world", tmp_path) == []


def test_cl_run_lock_is_exclusive_and_survives_a_dead_owner(tmp_path):
    lock = tmp_path / "render.lock"
    assert clone_run.take_lock(lock, alive=lambda pid: True)
    assert not clone_run.take_lock(lock, alive=lambda pid: True)
    assert clone_run.take_lock(lock, alive=lambda pid: False)      # power cut: taken over


def test_cl_run_waits_then_gives_up():
    t = {"now": 0.0}
    slept = []

    def _sleep(s):
        slept.append(s)
        t["now"] += s

    ok, why = clone_run.wait_until(lambda: (False, "busy"), 10, 300, _sleep, lambda: t["now"])
    assert (ok, why) == (False, "busy") and slept == [300, 300]
    ok, _ = clone_run.wait_until(lambda: (True, ""), 10, 300, _sleep, lambda: t["now"])
    assert ok and len(slept) == 2


def test_cl_gemini_answer_split_over_parts_is_read_whole():
    from factverse import llm
    parts = [{"text": '{"title": "A', "x": 1}, {"text": 'B"}', "thoughtSignature": "s"},
             {"text": "private reasoning", "thought": True}]
    assert llm._strip_json(llm._gemini_text(parts)) == {"title": "AB"}
    assert llm._gemini_text([]) is None
    assert llm._gemini_text(None) is None


def test_cl_run_world_reads_the_shared_ollama_file(tmp_path):
    shared = tmp_path / "ollama.env"
    shared.write_text("AAZIKO_OLLAMA_URL=http://x\nAAZIKO_OLLAMA_API_KEY=k\n", encoding="utf-8")
    d = tmp_path / "channels" / "cl-world"
    d.mkdir(parents=True)
    (d / ".env").write_text("OPENROUTER_API_KEY=o\n", encoding="utf-8")
    keys = clone_run.own_keys("cl-world", tmp_path, shared)
    assert set(keys) == {"AAZIKO_OLLAMA_URL", "AAZIKO_OLLAMA_API_KEY", "OPENROUTER_API_KEY"}
    assert clone_run.own_keys("cl-space", tmp_path, shared) == {}


def test_cl_run_retries_only_a_fact_check_block():
    def _drive(statuses, results):
        calls = {"n": 0}

        def _once():
            calls["n"] += 1
            return results[calls["n"] - 1]

        got = clone_run.run_with_retries(_once, lambda: statuses[calls["n"] - 1])
        return got, calls["n"]

    ok = {"status": "PUBLISHED"}
    assert _drive(["FACTCHECK_BLOCKED", "PUBLISHED"], [None, ok]) == (ok, 2)
    assert _drive(["FACTCHECK_BLOCKED"] * 3, [None] * 3) == (None, 3)
    assert _drive(["UPLOAD_FAILED"], [None]) == (None, 1)
    assert _drive(["POLICY_BLOCKED", "NO_SCRIPT", "PUBLISHED"], [None, None, ok]) == (ok, 3)
    assert _drive(["QA_FAILED"], [None]) == (None, 1)


def test_cl_router_reads_the_recheck_after_a_passed_rewrite(monkeypatch):
    first, recheck = {"advice": True}, {"advice": False}
    _cl_channel(monkeypatch)
    assert clone_ops.advice_verdict(first, recheck) is recheck
    _cl_channel(monkeypatch, cid="")
    assert clone_ops.advice_verdict(first, recheck) is first     # ToolDojo unchanged


def test_cl_top_up_asks_until_long_enough_or_stuck(monkeypatch):
    from factverse import ai_pipeline as ap
    sizes = []

    def _grow(script, missing):
        sizes.append(missing)
        if len(script["scenes"]) >= 3:
            return None
        return dict(script, scenes=script["scenes"] + [{"narration": "w " * 100}])

    monkeypatch.setattr(ap, "add_scenes", _grow)
    start = {"scenes": [{"narration": "w " * 100}]}
    out = ap.top_up(start, 1000)
    assert len(out["scenes"]) == 3 and sizes == [900, 800, 700]
    assert ap.top_up(start, 100) is start                          # already long enough
    monkeypatch.setattr(ap, "add_scenes", lambda s, m: None)
    assert ap.top_up(start, 1000) is start


def test_cl_setup_calls_a_description_saved_only_when_every_line_reads_back():
    import importlib.util
    spec = importlib.util.spec_from_file_location("clone_setup",
                                                  ROOT / "channels" / "_setup" / "clone_setup.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    wanted = """First line.

Second  line here."""
    assert mod.description_saved(wanted, "First line.   Second line here. extra") is True
    assert mod.description_saved(wanted, "First line.") is False
    assert mod.description_saved("", "anything") is False

    class _Button:
        def wait_for(self, **_):
            pass

        def get_attribute(self, _):
            return "true"

        def click(self, **_):
            raise AssertionError("a disabled Publish button must not count as published")

    class _Page:
        def locator(self, _):
            return _Button()

    assert mod._publish(_Page()) is False


def test_cl6_a_spent_quota_moves_on_at_once_and_history_can_fall_back():
    import clone_run
    from factverse import llm
    assert llm._hopeless("1498", "") and llm._hopeless(None, "Request too large for model")
    assert not llm._hopeless("7", "rate limit") and not llm._hopeless(None, "slow down")
    assert clone_run.uses_ollama("cl-history") and clone_run.uses_ollama("cl-world")
    assert not clone_run.uses_ollama("cl-space")
