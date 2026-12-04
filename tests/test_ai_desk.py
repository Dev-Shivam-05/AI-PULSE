"""v3-CL.3 nightly AI desk: pure parts only (no browser, no network)."""
import json
import sys
from pathlib import Path

import pytest

DESK = Path(__file__).resolve().parents[1] / "scripts" / "ai_desk"
sys.path.insert(0, str(DESK))

import chatgpt_desk as desk  # noqa: E402
import nightly  # noqa: E402


def test_conversation_id_only_from_a_saved_chat():
    assert desk.conversation_id("https://chatgpt.com/c/6b128ff8-1234-83ec-90bc-f3d89c208de8") \
        == "6b128ff8-1234-83ec-90bc-f3d89c208de8"
    assert desk.conversation_id("https://chatgpt.com/?temporary-chat=true") is None
    assert desk.conversation_id("") is None


def test_image_kind_refuses_html_error_pages():
    assert desk.image_kind(b"\x89PNG\r\n\x1a\n....") == "png"
    assert desk.image_kind(b"\xff\xd8\xff\xe0..") == "jpg"
    assert desk.image_kind(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "webp"
    assert desk.image_kind(b"<!DOCTYPE html>") is None


def test_image_prompt_asks_for_exactly_one_image():
    p = desk.image_prompt("A harbour at dusk")
    assert p.startswith("A harbour at dusk")
    assert "exactly ONE image" in p and "No text" in p


def test_image_lock_is_exclusive(tmp_path, monkeypatch):
    monkeypatch.setattr(desk, "LOCK", tmp_path / "img.lock")
    with desk.image_lock() as first:
        assert first is True
        with desk.image_lock(wait_s=0) as second:
            assert second is False          # never two image jobs at once
    assert not (tmp_path / "img.lock").exists()


def test_image_lock_breaks_a_stale_holder(tmp_path, monkeypatch):
    lock = tmp_path / "img.lock"
    lock.write_text("1 0")
    import os
    os.utime(lock, (0, 0))
    monkeypatch.setattr(desk, "LOCK", lock)
    with desk.image_lock() as held:
        assert held is True


@pytest.mark.parametrize("mem,ok", [
    (None, False), ((2.0, 9.0), False), ((8.0, 3.0), False), ((3.0, 4.0), True), ((7.0, 6.9), True)])
def test_ram_guard(mem, ok):
    assert nightly.ram_ok(mem)[0] is ok


def test_parse_json_tolerates_fences_and_chatter():
    raw = 'Sure!\n```json\n{"title": "A {b}", "scenes": [{"narration": "x \\"y\\""}]}\n```\nbye'
    assert nightly.parse_json(raw)["title"] == "A {b}"
    assert nightly.parse_json("no json here") is None
    assert nightly.parse_json(None) is None
    assert nightly.parse_json("[1, 2]") is None


def test_clean_script_coerces_wrong_types():
    raw = {"title": 5, "scenes": [
        {"narration": "Hello world.", "shots": [
            {"visual_type": "hologram", "seconds": "abc", "camera": "spin", "key_text": "Key"},
            "not a dict"]},
        {"narration": "  "}, "junk"],
        "illustrations": [{"ref": "A/../x", "prompt": "p"}, {"ref": "B"}],
        "timeline": [{"label": "48 BC", "event": "Fire", "status": "maybe"}] * 7}
    s = nightly.clean_script(raw)
    assert len(s["scenes"]) == 1
    sh = s["scenes"][0]["shots"][0]
    assert sh["visual_type"] == "illustration" and sh["seconds"] == 8.0 and sh["camera"] == "push"
    assert [i["ref"] for i in s["illustrations"]] == ["Ax"]          # path chars stripped
    assert len(s["timeline"]) == 5 and s["timeline"][0]["status"] == "confirmed"
    assert nightly.clean_script({"scenes": "x"}) is None
    assert nightly.clean_script("x") is None


def test_script_prompt_carries_the_rules_and_the_source():
    p = nightly.script_prompt("cl-history", {"channel_name": "Chronicle Lane"}, "Library of Alexandria",
                              "SOURCE TEXT", 80)
    assert "Chronicle Lane" in p and "SOURCE TEXT" in p
    assert "event_timeline" in p and "first 5 s" in p
    assert "never invent" in p


def test_every_clone_has_a_style_prefix_under_60_words():
    styles = json.loads((DESK / "styles.json").read_text(encoding="utf-8"))
    for cid in nightly.CLONES:
        assert 20 <= len(styles[cid].split()) <= 60
        assert "text" in styles[cid].lower()          # every prefix bans text in the art


def test_dry_run_writes_prompts_and_opens_no_browser(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(desk, "ask_text", lambda *a, **k: called.append("text"))
    monkeypatch.setattr(desk, "make_image", lambda *a, **k: called.append("image"))
    rc = nightly.main(["--dry-run", "--channels", "cl-history", "--root", str(tmp_path), "--day", "d"])
    assert rc == 0 and called == []
    assert (tmp_path / "cl-history" / "d" / "script_prompt.txt").is_file()


class _DeskLibPage:
    """Stands in for the Playwright page; records what make_image asks of it."""
    url = "https://chatgpt.com/c/6b12a6e2-0000-4000-8000-000000000000"

    def __init__(self, calls):
        self.calls = calls

    def evaluate(self, js, arg=None):
        if js is desk._FETCH_JS:
            self.calls.append("fetch")
            import base64
            png = bytes([0x89]) + b"PNG" + bytes([13, 10, 26, 10]) + b"0" * 64
            return {"ok": True, "b64": base64.b64encode(png).decode()}
        if js is desk._LIB_PURGE_JS:
            self.calls.append(("purge", arg))
            return {"ok": True, "found": 1, "left": 0, "in_trash": 0}
        raise AssertionError("unexpected evaluate")


def test_purge_library_never_sends_a_short_or_empty_prefix():
    class Boom:
        def evaluate(self, *a):
            raise AssertionError("must not reach the page")
    assert desk.purge_library(Boom(), ["", None, "6b12a6e"]) == {"ok": True, "found": 0}


def test_purge_library_fails_soft_and_says_so():
    class Raises:
        def evaluate(self, *a):
            raise RuntimeError("page closed")
    r = desk.purge_library(Raises(), ["6b12a6e2"])
    assert r["ok"] is False                     # unverified is never reported as deleted


def test_make_image_saves_then_deletes_chat_then_library_media(tmp_path, monkeypatch):
    import contextlib
    calls = []
    page = _DeskLibPage(calls)
    monkeypatch.setattr(desk, "LOCK", tmp_path / "img.lock")
    monkeypatch.setattr(desk, "_window", lambda url: contextlib.nullcontext(page))
    monkeypatch.setattr(desk, "_logged_out", lambda p: False)
    monkeypatch.setattr(desk, "_type_and_send", lambda p, t: True)
    monkeypatch.setattr(desk, "_wait_image", lambda p, s: {"src": "blob:x", "w": 1672, "h": 941})
    monkeypatch.setattr(desk, "delete_chat",
                        lambda p, cid: calls.append(("delete", (tmp_path / "img.png").is_file())) or True)
    r = desk.make_image("a scroll", tmp_path / "img")
    assert [c if isinstance(c, str) else c[0] for c in calls] == ["fetch", "delete", "purge"]
    assert calls[1] == ("delete", True)          # file on disk before the chat is touched
    prefixes, wait_ms = calls[2][1]
    assert prefixes == ["6b12a6e2-0000-4000-8000-000000000000"] and wait_ms > 0
    assert r["library_deleted"] is True and r["library_found"] == 1 and r["chat_deleted"] is True
