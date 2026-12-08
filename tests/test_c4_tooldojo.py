"""growth C4: ToolDojo changes. The switches are pinned to the OLD behaviour in conftest."""
import datetime as dt
import json
from pathlib import Path

import pytest

import test_p2_opening as p2
from factverse import ai_pipeline as ap

ROOT = Path(__file__).resolve().parent.parent


def _c4_normal_render_stubs(monkeypatch, tmp_path, extra=None):
    """_p2_run fails the test if a pilot render calls the normal tool lane's helpers. A
    released video IS a normal tool video, so they are stubbed and counted instead."""
    def patch(calls):
        calls.update(builds=0, code_card=0, evidence_clip=0)
        monkeypatch.setattr(ap.screencap, "inject_code_card",
                            lambda *a, **k: calls.__setitem__("code_card", calls["code_card"] + 1))
        monkeypatch.setattr(ap.receipts, "install_scene_idx", lambda s: None)
        monkeypatch.setattr(ap.receipts, "inject_receipt_clip", lambda *a, **k: None)
        monkeypatch.setattr(ap.evidence, "place_clip",
                            lambda *a, **k: calls.__setitem__("evidence_clip", 1) or "e.mp4")
        monkeypatch.setattr(ap.eng, "step5_build",
                            lambda s, clips, *a, **k: calls.__setitem__("builds", calls["builds"] + 1)
                            or str(tmp_path / "v.mp4"))
        if extra:
            extra()
    return patch


def test_c4_pilot_lint_failure_ships_the_normal_tool_video(monkeypatch, tmp_path):
    p2._p2_on(monkeypatch)
    monkeypatch.setenv("PILOT_A_BLOCKS", "0")
    patch = _c4_normal_render_stubs(
        monkeypatch, tmp_path,
        extra=lambda: monkeypatch.setattr(ap, "_pilot_lint", lambda s, arm: (s, ["limitation_missing"])))
    rows, calls = p2._p2_run(monkeypatch, tmp_path, p2._p2_script(tmp_path), [], patch=patch)
    row = rows[-1]
    assert row["status"] == "RENDER_ONLY" and row["format"] == "tool"
    assert [r["status"] for r in rows] == ["RENDER_ONLY"]          # nothing blocked, no fallback
    assert calls["render"] == 0 and calls["builds"] == 1 and calls["code_card"] == 1
    assert "experiment" not in row and "arm" not in row           # not a pilot member
    assert row["opening"] == {"passed": False, "failures": ["limitation_missing"], "stage": "script"}


def test_c4_encoded_gate_failure_rerenders_once_as_a_normal_video(monkeypatch, tmp_path):
    p2._p2_on(monkeypatch)
    monkeypatch.setenv("PILOT_A_BLOCKS", "0")
    fail = {"passed": False, "failures": ["step_late"]}
    rows, calls = p2._p2_run(monkeypatch, tmp_path, p2._p2_script(tmp_path), [fail, dict(fail)],
                             patch=_c4_normal_render_stubs(monkeypatch, tmp_path))
    assert [r["status"] for r in rows] == ["RENDER_ONLY"]
    assert calls["render"] == 2 and calls["builds"] == 3 and calls["code_card"] == 1
    assert "experiment" not in rows[-1] and rows[-1]["duration_s"] is None
    assert rows[-1]["opening"]["stage"] == "render"


def test_c4_a_refused_repair_ships_the_script_that_passed_the_gates(monkeypatch, tmp_path):
    p2._p2_on(monkeypatch)
    monkeypatch.setenv("PILOT_A_BLOCKS", "0")
    script = p2._p2_script(tmp_path)
    seen = []

    def extra():
        monkeypatch.setattr(ap, "_pilot_fix", lambda s, f, arm: dict(s, scenes=[]))
        monkeypatch.setattr(ap, "_recheck_fixed", lambda s: "factcheck")
        monkeypatch.setattr(ap.eng, "step3_download",
                            lambda s: seen.append(len(s["scenes"])) or [["stock.mp4"] for _ in s["scenes"]])
    rows, _ = p2._p2_run(monkeypatch, tmp_path, script,
                         [{"passed": False, "failures": ["step_late"]}],
                         patch=_c4_normal_render_stubs(monkeypatch, tmp_path, extra=extra))
    assert [r["status"] for r in rows] == ["RENDER_ONLY"]
    assert seen[-1] == seen[0] > 0                                 # the refused rewrite is not used


def test_c4_pilot_a_blocks_on_keeps_the_old_block(monkeypatch, tmp_path):
    p2._p2_on(monkeypatch)
    fail = {"passed": False, "failures": ["step_late"]}
    rows, _ = p2._p2_run(monkeypatch, tmp_path, p2._p2_script(tmp_path), [fail, dict(fail)])
    assert [r["status"] for r in rows[-2:]] == ["OPENING_BLOCKED", "FELL_BACK"]


@pytest.mark.parametrize("name", ["config.json", "config.example.json"])
def test_c4_config_turns_the_pilot_block_off(name):
    cfg = json.loads((ROOT / name).read_text(encoding="utf-8"))
    assert cfg["pilot_a"] is True and cfg["pilot_a_blocks"] is False


# =============================================================== tool is the default lane
def _c4_lane(monkeypatch, default="1", viral=None, news_done=True):
    monkeypatch.setenv("TOOL_DEFAULT_LANE", default)
    monkeypatch.setenv("TOOL_FORMAT", "1")
    monkeypatch.setenv("LANE_MIX_V2", "1")
    monkeypatch.setenv("DEBATE_FORMAT", "1")
    monkeypatch.setattr(ap, "viral_pick", lambda r: viral)
    monkeypatch.setattr(ap, "news_published_this_week", lambda day, rows=None: news_done)
    monkeypatch.setattr(ap.debate, "panel", lambda: [1] * 5)


_C4_WEEK = [dt.date(2026, 12, 7) + dt.timedelta(days=i) for i in range(7)]   # Mon..Sun


def _c4_sig(kind):
    return {"kind": kind, "title": f"{kind} thing", "url": "https://github.com/a/b"}


def test_c4_every_day_is_a_tutorial_day(monkeypatch):
    _c4_lane(monkeypatch)
    sigs = [_c4_sig("tool"), _c4_sig("news")]
    assert [ap.decide_format(None, sigs, today=d)[0] for d in _C4_WEEK] == ["tool"] * 7


def test_c4_switch_off_is_the_old_week(monkeypatch):
    _c4_lane(monkeypatch, default="0")
    sigs = [_c4_sig("tool"), _c4_sig("news")]
    assert [ap.decide_format(None, sigs, today=d)[0] for d in _C4_WEEK] == [
        "tool", "tool", "debate", "tool", "tool", "evergreen", "roundup"]


def test_c4_hot_story_once_a_week_and_evergreen_only_without_a_tool(monkeypatch):
    hot = (_c4_sig("news"), ap.VIRAL_THRESHOLD)
    _c4_lane(monkeypatch, viral=hot, news_done=False)
    assert ap.decide_format(None, [_c4_sig("tool")], today=_C4_WEEK[6]) == ("news", hot)
    _c4_lane(monkeypatch)
    assert ap.decide_format(None, [_c4_sig("news")], today=_C4_WEEK[0])[0] == "evergreen"
    for forced in ("news", "evergreen", "roundup", "debate"):        # a dispatch is unchanged
        assert ap.decide_format(forced, [_c4_sig("tool")], today=_C4_WEEK[0])[0] == forced


def test_c4_a_blocked_tutorial_tries_a_tutorial_before_evergreen():
    first = ap._fallback_format("tool", None, False, True, tool_first=True)
    second = ap._fallback_format("tool", first, True, True, tool_first=True)
    assert (first, second) == ("tool", "evergreen")
    assert ap._fallback_format("tool", None, False, True) == "evergreen"          # switch off
    assert ap._fallback_format("tool", "tool", False, True, tool_first=True) is None   # forced run
    assert ap._fallback_format("news", None, False, True, tool_first=True) == "tool"
    assert ap._fallback_format("evergreen", None, False, True, tool_first=True) is None


@pytest.mark.parametrize("name", ["config.json", "config.example.json"])
def test_c4_config_makes_tool_the_default_lane(name):
    cfg = json.loads((ROOT / name).read_text(encoding="utf-8"))
    assert cfg["tool_default_lane"] is True and cfg["tool_format"] is True


# =============================================================== documentation route
def _c4_tool_writer(monkeypatch, docs_route):
    p2._p2_on(monkeypatch, pilot_a=False, query=False)
    monkeypatch.setenv("EVIDENCE_DOCS_ROUTE", docs_route)
    monkeypatch.setattr(ap, "_ledger_rows", lambda: [])
    monkeypatch.setattr(ap.evidence, "gather", lambda item, probe_result=None: ap.evidence.empty("none"))
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "README pip install demo-tool " * 80)
    monkeypatch.setattr(ap, "_verified_facts", lambda u: {})
    monkeypatch.setattr(ap, "_top_issues", lambda u: [])
    seen = {}

    def fake(prompt, **k):
        seen["p"] = prompt
        return {"title": "t", "description": "d", "scenes": p2._p2_scenes(),
                "deliverable": {"kind": "command", "text": "pip install demo-tool", "url": p2._P2_GH}}
    monkeypatch.setattr(ap.llm, "generate_json", fake)
    return ap.script_tool({"title": "acme/demo-tool", "source": "github", "url": p2._P2_GH}), seen


def test_c4_no_demo_evidence_uses_the_labelled_documentation_route(monkeypatch):
    s, seen = _c4_tool_writer(monkeypatch, "1")
    assert s["evidence"]["source"] == "docs" and "documentation only" in seen["p"]
    assert ap.cohort_label_chip(s, [0.0, 9.0]) == [(0.0, 7.0, ap.evidence.LABELS["docs"])]
    s["scenes"][0]["narration"] = "We tested it and it is fast."          # still a truth failure
    assert ap.evidence.overclaims(s)


def test_c4_docs_route_off_still_skips(monkeypatch):
    s, seen = _c4_tool_writer(monkeypatch, "0")
    assert s is None and "p" not in seen
    assert ap.cohort_label_chip({"evidence": ap.evidence.docs_record(None)}, [0.0, 9.0]) == []


def test_c4_docs_route_keeps_the_candidate_without_a_probe(monkeypatch):
    p2._p2_on(monkeypatch, pilot_a=False, query=False)
    monkeypatch.setenv("EVIDENCE_DOCS_ROUTE", "1")
    monkeypatch.setattr(ap.evidence, "probe", lambda c: pytest.fail("probe gate must be off"))
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    tried = []
    monkeypatch.setattr(ap, "script_tool", lambda c: tried.append(c["title"]) or {"scenes": []})
    ap.build_script("tool", [{"kind": "tool", "title": "acme/demo-tool", "url": p2._P2_GH}])
    assert tried == ["acme/demo-tool"]


@pytest.mark.parametrize("name", ["config.json", "config.example.json"])
def test_c4_config_turns_the_docs_route_on(name):
    cfg = json.loads((ROOT / name).read_text(encoding="utf-8"))
    assert cfg["evidence_engine"] is True and cfg["evidence_docs_route"] is True


# =============================================================== thumbnail text fits the frame
_C4_LONG = "AI agents: what they actually do and how they work"     # published cut off, 12-03


def _c4_width(line, font):
    from PIL import Image, ImageDraw
    return ImageDraw.Draw(Image.new("L", (8, 8))).textlength(line, font=font)


@pytest.mark.parametrize("text", [_C4_LONG, "Neural Networks Explained: How AI Actually Learns",
                                  "W" * 40, "OPENAI QUIETLY SHIPPED A NEW REASONING MODEL"])
def test_c4_headline_is_measured_and_keeps_every_word(text):
    from factverse import thumbnail as tn
    lines, size, font = tn._fit_headline(text)
    assert " ".join(lines).split() == text.upper().split() and len(lines) <= 4
    assert all(_c4_width(l, font) <= tn.W - 2 * tn.X_EDGE for l in lines)


@pytest.mark.parametrize("text", ["LINUX ONLY", "48 AI TASKS VERIFIED", "FREE", ""])
def test_c4_a_headline_that_fitted_is_laid_out_as_before(text):
    from factverse import thumbnail as tn
    lines, size, font = tn._fit_headline(text)
    assert lines == tn._wrap_two(text) and size == tn._headline_font(tn._wrap_two(text))[0]


def test_c4_engine_fallback_thumbnail_drops_no_word():
    from PIL import Image, ImageDraw, ImageFont
    import factverse_engine as eng
    from factverse import thumbnail as tn
    draw = ImageDraw.Draw(Image.new("RGB", (1280, 720)))
    font = tn._font(108)
    lines, used = eng._fit_thumb_lines(draw, _C4_LONG.upper(), font, 13, 2)
    assert " ".join(lines).split() == _C4_LONG.upper().split() and len(lines) <= 2
    assert all(draw.textlength(l, font=used) <= 1200 for l in lines)
    short, same = eng._fit_thumb_lines(draw, "LINUX ONLY", font, 13, 2)
    assert short == ["LINUX ONLY"] and same is font


def test_c4_thumb_text_is_never_cut_inside_a_word():
    assert ap._clip_words("AI AGENTS: WHAT THEY ACTUALLY DO", 26) == "AI AGENTS: WHAT THEY"
    assert ap._clip_words("LINUX RTX 20/30/40", 26) == "LINUX RTX 20/30/40"
    assert ap._clip_words("X" * 40, 26) == "X" * 26


# =============================================================== Shorts name their subject
_C4_TOOL = {"format": "tool", "signal_title": "Zagitta/gpu-unlock: unlock your GPU", "title": "t",
            "scenes": [{"narration": "n"}] * 8, "description": "d"}


def test_c4_subject_of_each_lane():
    from factverse import shorts as sh
    assert sh.subject_of(_C4_TOOL) == "gpu-unlock"
    assert sh.subject_of({"format": "news", "title": "FantasticML: AI Research Benchmarks"}) == "FantasticML"
    assert sh.subject_of({"format": "news", "title": "Apple Build an AI Agent App Store"}) == ""
    assert sh.subject_of({"format": "roundup", "title": "Apple: this week"}) == ""
    long = sh.subject_of({"format": "tool", "title": "nvidia/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B"})
    assert long == "NVIDIA-Nemotron-3.5" and len(long) <= sh.SUBJECT_MAX_CHARS
    wiki = {"format": "evergreen", "title": "How Was It Built?",
            "source_url": "https://en.wikipedia.org/wiki/Great_Pyramid_of_Giza"}
    assert sh.subject_of(wiki) == "Great Pyramid of Giza"
    assert sh.subject_of(dict(wiki, source_url="https://en.wikipedia.org/wiki/Mercury_(planet)")) == "Mercury"


def test_c4_name_subject_adds_the_name_once():
    from factverse import shorts as sh
    assert sh.name_subject("Why the price drop backfires", "gpu-unlock") == (
        "gpu-unlock: Why the price drop backfires")
    assert sh.name_subject("GPU Unlock needs Linux", "gpu-unlock") == "GPU Unlock needs Linux"
    assert sh.name_subject("Any hook", "") == "Any hook"


def test_c4_short_title_names_the_subject_only_when_on(monkeypatch):
    meta = [{"title": "Only one OS works #Shorts", "description": "x"}]
    assert ap.normalize_shorts_meta([dict(meta[0])], 1, _C4_TOOL)[0]["title"] == "Only one OS works #Shorts"
    monkeypatch.setenv("SHORTS_NAME_SUBJECT", "1")
    assert ap.normalize_shorts_meta([dict(meta[0])], 1, _C4_TOOL)[0]["title"] == (
        "gpu-unlock: Only one OS works #Shorts")
    long = ap.normalize_shorts_meta([{"title": "word " * 30 + "#Shorts"}], 1, _C4_TOOL)[0]["title"]
    assert long.startswith("gpu-unlock: ") and long.endswith(" #Shorts") and len(long) <= 100


@pytest.mark.parametrize("on,expected", [("0", "Why Linux only"), ("1", "gpu-unlock: Why Linux only")])
def test_c4_first_caption_on_screen(monkeypatch, tmp_path, on, expected):
    from factverse import shorts as sh
    monkeypatch.setenv("SHORTS_NAME_SUBJECT", on)
    monkeypatch.setenv("STORYBOARD_SHORTS", "0")
    seen = []
    monkeypatch.setattr(sh.eng, "dur", lambda p: 200.0)
    monkeypatch.setattr(sh.eng, "find_best_moments",
                        lambda s: [{"scene_num": 3, "hook_text": "Why Linux only"}])
    monkeypatch.setattr(sh, "_ensure_font", lambda: tmp_path)
    monkeypatch.setattr(sh, "_wrap_hook", lambda hook, font_for: (seen.append(hook) or [hook], 50))
    monkeypatch.setattr(sh.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 1, "stderr": ""})())
    sh.make_shorts("content.mp4", _C4_TOOL, [(0.0, 1.0, "w")], scene_starts=[0, 20, 40], max_count=1)
    assert expected in seen


@pytest.mark.parametrize("on", ["0", "1"])
def test_c4_moments_prompt_asks_for_the_subject_only_when_on(monkeypatch, on):
    import factverse_engine as eng
    monkeypatch.setenv("SHORTS_NAME_SUBJECT", on)
    seen = {}
    monkeypatch.setattr(eng, "gemini", lambda p, **k: seen.setdefault("p", p) and None)
    eng.find_best_moments({"scenes": [{"narration": "n"}] * 6})
    assert ("starts with the name" in seen["p"]) is (on == "1")


@pytest.mark.parametrize("name", ["config.json", "config.example.json"])
def test_c4_config_turns_subject_naming_on(name):
    assert json.loads((ROOT / name).read_text(encoding="utf-8"))["shorts_name_subject"] is True


# =============================================================== Watch next, by topic
def _c4_row(vid, title, fmt="tool", day="2026-12-01", status="PUBLISHED", **over):
    r = {"status": status, "youtube_url": f"https://youtube.com/watch?v={vid}", "title": title,
         "format": fmt, "publish_at": f"{day}T16:45:00Z", "timestamp": f"{day}T10:00:00"}
    r.update(over)
    return r


_C4_ROWS = [_c4_row("aaaaaaaaaaa", "gpu-unlock: which GeForce cards work", day="2026-11-01"),
            _c4_row("bbbbbbbbbbb", "Silicon Brains: How Chips Work", "evergreen", "2026-12-01"),
            _c4_row("ccccccccccc", "RemoveMacAI cleans your Mac", day="2026-12-02"),
            _c4_row("ddddddddddd", "gpu-unlock on a future day", day="2026-12-30"),
            _c4_row("eeeeeeeeeee", "gpu-unlock held back", status="HELD")]
_C4_SLOT = "2026-12-09T16:45:00Z"


def test_c4_watch_next_picks_the_same_subject_that_is_already_public(monkeypatch):
    monkeypatch.setenv("WATCH_NEXT_CLUSTER", "1")
    monkeypatch.setattr(ap, "_ledger_family", lambda s: "")
    pick = ap.watch_next_url({"title": "gpu-unlock needs Linux", "format": "tool"}, _C4_SLOT, _C4_ROWS)
    assert pick == "https://youtube.com/watch?v=aaaaaaaaaaa"
    other = ap.watch_next_url({"title": "A new coding agent", "format": "tool"}, _C4_SLOT, _C4_ROWS)
    assert other.endswith("ccccccccccc")                        # no shared word: newest tutorial


def test_c4_watch_next_off_or_empty_keeps_the_previous_upload(monkeypatch):
    monkeypatch.setattr(ap, "_last_published_url", lambda: "PREV")
    assert ap.watch_next_url({"title": "x"}, _C4_SLOT, _C4_ROWS) == "PREV"
    monkeypatch.setenv("WATCH_NEXT_CLUSTER", "1")
    assert ap.watch_next_url({"title": "x"}, _C4_SLOT, []) == "PREV"


def test_c4_watch_next_never_raises_before_the_upload(monkeypatch):
    monkeypatch.setenv("WATCH_NEXT_CLUSTER", "1")
    monkeypatch.setattr(ap.learn, "read_runs", lambda p: (_ for _ in ()).throw(OSError("boom")))
    assert ap.watch_next_url({"title": "x"}, _C4_SLOT) == ""


@pytest.mark.parametrize("name", ["config.json", "config.example.json"])
def test_c4_config_turns_watch_next_on(name):
    assert json.loads((ROOT / name).read_text(encoding="utf-8"))["watch_next_cluster"] is True


def test_c4_config_gives_tooldojo_the_short_length_rule():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for name in ("config.json", "config.example.json"):
        cfg = json.loads((root / name).read_text(encoding="utf-8-sig"))
        assert cfg["shorts_length"] == {"min": 20, "max": 50, "prefer": [25, 40]}
