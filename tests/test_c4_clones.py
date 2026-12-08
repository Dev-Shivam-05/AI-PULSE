"""growth C4, clone side: Shorts name their subject, long videos link the next one.
Both switches live in channels/<id>.json; without them every command is the one built before."""
import json
import sys
from pathlib import Path

import pytest

from factverse import ai_pipeline as ap
from factverse import clone_short as cs
from factverse import shorts as sh
from factverse import watch_next as wn

ROOT = Path(__file__).resolve().parent.parent
PYRAMID = "https://en.wikipedia.org/wiki/Great_Pyramid_of_Giza"
SCRIPT = {"format": "evergreen", "title": "How Was It Built? What the Evidence Shows", "source_url": PYRAMID,
          "grounding": "g", "scenes": [{"narration": "n"}] * 8, "description": "d"}


@pytest.fixture(autouse=True)
def _switches_unset(monkeypatch):
    monkeypatch.delenv("SHORTS_NAME_SUBJECT", raising=False)
    monkeypatch.delenv("WATCH_NEXT_CLUSTER", raising=False)
    monkeypatch.delenv("SHORTS_LENGTH", raising=False)


@pytest.mark.parametrize("cid", ["cl-history", "cl-space", "cl-world"])
def test_c4_every_clone_channel_turns_both_on(cid):
    cfg = json.loads((ROOT / "channels" / f"{cid}.json").read_text(encoding="utf-8"))
    assert cfg["shorts_name_subject"] is True and cfg["watch_next_cluster"] is True
    assert cfg["shorts_length"] == {"min": 20, "max": 50, "prefer": [25, 40]}


def test_c4_tooldojos_own_config_has_neither_switch_here():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    assert "shorts_name_subject" not in cfg and "watch_next_cluster" not in cfg
    assert "shorts_length" not in cfg


def _short_commands(monkeypatch, tmp_path):
    """The ffmpeg command of the first cut Short and its hook, with ffmpeg stubbed out."""
    seen = {"cmds": [], "hooks": []}
    monkeypatch.setenv("STORYBOARD_SHORTS", "0")
    monkeypatch.setattr(sh.eng, "dur", lambda p: 200.0)
    monkeypatch.setattr(sh.eng, "find_best_moments",
                        lambda s: [{"scene_num": 3, "hook_text": "Ramps explain only part"}])
    monkeypatch.setattr(sh, "_ensure_font", lambda: tmp_path)
    monkeypatch.setattr(sh, "_wrap_hook", lambda hook, font_for: (seen["hooks"].append(hook) or [hook], 50))
    monkeypatch.setattr(sh.subprocess, "run", lambda cmd, **k: seen["cmds"].append(cmd)
                        or type("R", (), {"returncode": 1, "stderr": ""})())
    sh.make_shorts("content.mp4", SCRIPT, [(0.0, 1.0, "w")], scene_starts=[0, 20, 40], max_count=1)
    return seen


def test_c4_short_command_is_unchanged_without_the_switch(monkeypatch, tmp_path):
    seen = _short_commands(monkeypatch, tmp_path)
    assert seen["hooks"] == ["Ramps explain only part"]
    assert "text='Ramps explain only part'" in " ".join(map(str, seen["cmds"][0]))


def test_c4_short_first_line_names_the_article(monkeypatch, tmp_path):
    off = " ".join(map(str, _short_commands(monkeypatch, tmp_path)["cmds"][0]))
    monkeypatch.setenv("SHORTS_NAME_SUBJECT", "1")
    on = _short_commands(monkeypatch, tmp_path)
    assert on["hooks"] == ["Great Pyramid of Giza: Ramps explain only part"]
    same = " ".join(map(str, on["cmds"][0])).replace("Great Pyramid of Giza\\: ", "")
    assert same == off                                    # nothing but the hook text moved


def test_c4_short_title_names_the_article(monkeypatch):
    meta = {"title": "Ramps explain only part #Shorts", "description": "x"}
    assert ap.normalize_shorts_meta([dict(meta)], 1, SCRIPT)[0]["title"] == meta["title"]
    monkeypatch.setenv("SHORTS_NAME_SUBJECT", "1")
    assert ap.normalize_shorts_meta([dict(meta)], 1, SCRIPT)[0]["title"] == (
        "Great Pyramid of Giza: Ramps explain only part #Shorts")


@pytest.mark.parametrize("on", [False, True])
def test_c4_board_short_prompt_kicker_and_hook(monkeypatch, on):
    if on:
        monkeypatch.setenv("SHORTS_NAME_SUBJECT", "1")
    seen = {}
    board = {"title": "Moving the blocks", "steps": []}
    monkeypatch.setattr(cs.llm, "generate_json", lambda p, **k: seen.setdefault("prompt", p) and {})
    monkeypatch.setattr(cs, "check", lambda raw, g, asker=None: (board, "How did they do it?", {"removed": []}))
    monkeypatch.setattr(cs, "_copied", lambda n, g: False)
    monkeypatch.setattr(cs, "_render", lambda *a: seen.setdefault("render", a) and ("s.mp4", "w"))
    got = cs.make(SCRIPT)
    if on:
        assert seen["render"][2] == "GREAT PYRAMID OF GIZA"
        assert got["hook"] == "Great Pyramid of Giza: How did they do it?"
        assert 'names "Great Pyramid of Giza"' in seen["prompt"]
    else:
        assert len(seen["render"]) == 2 and got["hook"] == "How did they do it?"
        assert seen["prompt"] == cs.prompt(SCRIPT["title"], "g") and "names \"" not in seen["prompt"]


# ------------------------------------------------------------------ Watch next
VIDEOS = [{"id": "aaaaaaaaaaa", "title": "How Did Rome's Aqueducts Work?", "public_at": "2026-12-05T15:00:00Z"},
          {"id": "bbbbbbbbbbb", "title": "How Was the Great Pyramid Built?", "public_at": "2026-12-06T15:00:00Z"},
          {"id": "ccccccccccc", "title": "The Silk Road", "public_at": "2026-12-07T15:00:00Z"},
          {"id": "ddddddddddd", "title": "The Pyramid of Djoser", "public_at": "2026-12-20T15:00:00Z"}]


def test_c4_pick_prefers_the_same_subject_among_videos_already_public():
    got = wn.pick("Who built the pyramid at Meidum?", VIDEOS, "2026-12-10T15:00:00Z")
    assert got["id"] == "bbbbbbbbbbb"                      # not Djoser: public only on the 20th
    assert wn.pick("Vikings", VIDEOS, "2026-12-10T15:00:00Z")["id"] == "ccccccccccc"   # newest
    assert wn.pick("Anything", VIDEOS, "2026-12-01T00:00:00Z") is None
    assert wn.pick("Rome aqueducts", VIDEOS, "2026-12-10", exclude="aaaaaaaaaaa")["id"] != "aaaaaaaaaaa"


def test_c4_add_line_after_the_first_paragraph_once_and_only_if_it_fits():
    out = wn.add_line("Hook.\n\nBody.\n\n0:00 A", "bbbbbbbbbbb")
    assert out.split("\n\n")[1] == "▶ Watch next: https://youtube.com/watch?v=bbbbbbbbbbb"
    assert wn.add_line(out, "ccccccccccc") == out
    full = "é" * 2490
    assert wn.add_line(full, "bbbbbbbbbbb") == full
    assert wn.add_line("Hook.", "") == "Hook."


def test_c4_channel_longs_leave_out_shorts_lives_and_unscheduled_private():
    def item(vid, dur, privacy="public", publish_at=None, live=False):
        it = {"id": vid, "snippet": {"title": vid, "publishedAt": "2026-12-05T00:00:00Z"},
              "status": {"privacyStatus": privacy}, "contentDetails": {"duration": dur}}
        if publish_at:
            it["status"]["publishAt"] = publish_at
        if live:
            it["liveStreamingDetails"] = {"actualStartTime": "x"}
        return it

    items = [item("long", "PT12M3S"), item("short", "PT45S"), item("live", "PT11H", live=True),
             item("sched", "PT10M", "private", "2026-12-12T15:00:00Z"), item("held", "PT10M", "private")]

    class Req:
        def __init__(self, body):
            self.body = body

        def execute(self):
            return self.body

    class YT:
        def channels(self):
            return type("C", (), {"list": lambda _, **k: Req(
                {"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU"}}}]})})()

        def playlistItems(self):
            return type("P", (), {"list": lambda _, **k: Req(
                {"items": [{"contentDetails": {"videoId": i["id"]}} for i in items]})})()

        def videos(self):
            return type("V", (), {"list": lambda _, **k: Req({"items": items})})()

    got = wn.channel_longs(YT())
    assert [(v["id"], v["public_at"][:10]) for v in got] == [("long", "2026-12-05"), ("sched", "2026-12-12")]


def test_c4_for_new_upload_never_raises():
    def boom():
        raise RuntimeError("no token")
    assert wn.for_new_upload(boom, "t", "d", "2026-12-14T15:00:00Z") == "d"
    assert wn.for_new_upload(lambda: None, "t", "d", "2026-12-14T15:00:00Z") == "d"


def test_c4_existing_longs_link_only_to_videos_public_first():
    sys.path.insert(0, str(ROOT / "scripts"))
    import clone_watch_next as cli
    got = {v["id"]: t["id"] if t else None for v, t in cli.plan(VIDEOS, "2026-12-08T00:00:00")}
    assert got["aaaaaaaaaaa"] and got["bbbbbbbbbbb"] and got["ccccccccccc"]   # public: link to public now
    assert got["ddddddddddd"] == "bbbbbbbbbbb"
    assert "ddddddddddd" not in got.values()                                  # not public yet for anyone
    snip = cli.new_snippet({"title": "t", "categoryId": "27", "tags": ["a"], "defaultLanguage": "en",
                            "publishedAt": "x", "channelId": "y"}, "new")
    assert snip == {"title": "t", "categoryId": "27", "tags": ["a"], "defaultLanguage": "en",
                    "description": "new"}
