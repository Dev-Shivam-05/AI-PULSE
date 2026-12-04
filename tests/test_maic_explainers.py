"""spec ai-pulse-maic: OpenMAIC-style explainers, brand pack v2, the edge voice route.

Pure tests: no Chromium, no ffmpeg, no network. Renderers are stubbed as the
consumer sees them (`explainer.render`, `brandpack._render`, `subprocess.run`)."""
import json
from pathlib import Path

import pytest

from factverse import ai_pipeline as ap
from factverse import brandpack
from factverse import config as fv
from factverse import explainer as ex


def _maic_board(**over):
    b = {"scene_num": 3, "kind": "flow", "title": "How RAG answers you",
         "steps": [{"label": "You ask", "detail": "your question becomes a search", "cue": "you ask"},
                   {"label": "It searches", "detail": "pulls the 5 closest passages", "cue": "searches"},
                   {"label": "It answers", "detail": "with a citation you can check", "cue": "answers"}]}
    b.update(over)
    return b


def _maic_script():
    return {"title": "t", "explainer": _maic_board(), "scenes": [
        {"scene_num": 1, "narration": "Here is the news."},
        {"scene_num": 2, "narration": "Background on the launch today."},
        {"scene_num": 3, "narration": "So how does it work? You ask a question, it searches your files "
                                      "and pulls the 5 closest passages, then it answers with a citation."},
        {"scene_num": 4, "narration": "Why it matters for you."},
        {"scene_num": 5, "narration": "That is the story."}]}


# ------------------------------------------------------------------ normalize
def test_maic_normalize_coerces_model_output():
    assert ex.normalize(None) is None
    assert ex.normalize("a board") is None
    assert ex.normalize(_maic_board(steps="one -> two")) is None            # 2 steps < MIN
    n = ex.normalize(_maic_board(steps="Ask it -> It searches -> It answers", kind="weird"))
    assert [s["label"] for s in n["steps"]] == ["Ask it", "It searches", "It answers"]
    assert n["kind"] == "flow"
    long = ex.normalize(_maic_board(title="one two three four five six seven eight"))
    assert long["title"] == "one two three four five six"
    assert ex.normalize(_maic_board(title="")) is None
    assert ex.normalize(_maic_board(scene_num="x"))["scene_num"] == 0
    six = [{"label": f"s{i}"} for i in range(6)]
    assert ex.normalize(_maic_board(steps=six)) is None
    assert ex.normalize(_maic_board(steps=[{"label": "**Bold**"}, "two", {"label": "three"}])
                        )["steps"][0]["label"] == "Bold"


def test_maic_numbers_must_be_spoken():
    b = ex.normalize(_maic_board())
    assert ex.numbers_ok(b, "it pulls the 5 closest passages")
    assert not ex.numbers_ok(b, "it pulls the five closest passages")
    b2 = ex.normalize(_maic_board(title="1,000 tokens per answer"))
    assert ex.numbers_ok(b2, "about 1000 tokens and 5 passages")


def test_maic_pick_scene_by_overlap_never_hook_or_close():
    s = _maic_script()
    b = ex.normalize(_maic_board(scene_num=1))          # a hint at the hook is ignored
    assert ex.pick_scene(s, b) == 2
    unrelated = ex.normalize(_maic_board(steps=[{"label": "Zebra"}, {"label": "Quokka"},
                                                {"label": "Narwhal"}]))
    assert ex.pick_scene(s, unrelated) is None


# ------------------------------------------------------------------ timing
def test_maic_reveal_times_follow_cues_and_stay_ordered():
    b = ex.normalize(_maic_board())
    words = [(10.0, 10.3, "You"), (10.3, 10.6, "ask"), (12.0, 12.5, "searches"),
             (15.0, 15.4, "answers")]
    rv = ex.reveal_times(b, 9.0, words, 9.0)
    assert rv == [ex.INTRO_S, 3.0, 6.0]       # step 1 is pinned, the rest follow cues
    assert ex.INTRO_S <= 0.6
    even = ex.reveal_times(b, 9.0)
    assert even[0] == ex.INTRO_S and even == sorted(even)
    assert even[-1] <= 9.0 - ex.OUTRO_S - ex.STEP_ANIM_S + 1e-6
    # a cue spoken too early (before the title) falls back to the even slot
    rv2 = ex.reveal_times(b, 9.0, [(9.1, 9.3, "you"), (9.3, 9.4, "ask")], 9.0)
    assert rv2[0] == ex.INTRO_S


def test_maic_frame_times_cover_whole_board():
    ts = ex.frame_times([0.9, 3.0], 6.0)
    assert ts[0] == 0.0 and ts[-1] < 6.0 and ts == sorted(set(ts))
    gaps = [b - a for a, b in zip(ts, ts[1:])]
    assert max(gaps) <= 1.0 / ex.IDLE_FPS + 2e-3     # times are rounded to ms


def test_maic_encode_args_tag_bt470bg_and_exact_length():
    args = ex.encode_args("l.txt", "o.mp4", 1920, 1080, 7.25)
    assert args[args.index("-t") + 1] == "7.250"
    assert "bt470bg" in args[args.index("-colorspace") + 1]
    assert "scale=1920:1080" in args[args.index("-vf") + 1]


# ------------------------------------------------------------------ the seam
def test_maic_place_replaces_the_scene_and_fails_soft(monkeypatch):
    monkeypatch.setenv("EXPLAINERS", "1")
    seen = {}

    def fake_render(board, dur, out, reveals, vertical=False, kicker="HOW IT WORKS"):
        seen.update(dur=dur, reveals=reveals)
        return out
    monkeypatch.setattr(ex, "render", fake_render)
    clips = [["a.mp4"], ["b.mp4"], ["c1.mp4", "c2.mp4"], ["d.mp4"], ["e.mp4"]]
    durs = [3.0, 4.0, 10.0, 4.0, 3.0]
    got = ex.place(_maic_script(), clips, durs, [])
    assert got["scene"] == 2 and clips[2] == [got["path"]] and seen["dur"] == 10.0
    assert clips[0] == ["a.mp4"] and clips[3] == ["d.mp4"]

    # too short a scene, a planted number, or a renderer failure: untouched
    clips = [["a"], ["b"], ["c"], ["d"], ["e"]]
    assert ex.place(_maic_script(), clips, [3, 4, 5.0, 4, 3], []) is None and clips[2] == ["c"]
    s = _maic_script()
    s["explainer"]["title"] = "99 percent faster"
    assert ex.place(s, clips, durs, []) is None
    monkeypatch.setattr(ex, "render", lambda *a, **k: None)
    assert ex.place(_maic_script(), clips, durs, []) is None and clips[2] == ["c"]
    monkeypatch.setattr(ex, "render", lambda *a, **k: 1 / 0)
    assert ex.place(_maic_script(), clips, durs, []) is None


def test_maic_place_is_off_by_switch(monkeypatch):
    monkeypatch.setenv("EXPLAINERS", "0")
    monkeypatch.setattr(ex, "render", lambda *a, **k: pytest.fail("rendered while off"))
    assert ex.place(_maic_script(), [["a"]] * 5, [3, 4, 10, 4, 3], []) is None


def test_maic_explainer_is_carried_through_rewrites():
    """_CARRY trap: a model-authored key not in _CARRY vanishes in the rewrite passes."""
    assert "explainer" in ap._CARRY
    src = {"explainer": _maic_board()}
    assert ap._carry_over(src, {})["explainer"] == _maic_board()


def test_maic_writer_rule_only_with_switch(monkeypatch):
    monkeypatch.setenv("EXPLAINERS", "1")
    on = ap._output_contract("14-18", "55-80")
    assert "explainer:" in on and '"explainer":{' in on
    monkeypatch.setenv("EXPLAINERS", "0")
    assert '"explainer":{' not in ap._output_contract("14-18", "55-80")


def test_maic_page_contract_exists():
    page = ex.PAGE.read_text(encoding="utf-8")
    for hook in ("window.__ready", "window.__load", "window.__seek"):
        assert hook in page
    # deterministic: nothing may animate on its own
    assert "transition:" not in page and "@keyframes" not in page
    assert (fv.ASSETS / "explainer" / "inter-var.woff2").stat().st_size > 10000
    tokens = (fv.ASSETS / "brand" / "tokens.css").read_text(encoding="utf-8")
    assert "#090D18" in tokens and "#22D3EE" in tokens


# ------------------------------------------------------------------ brand pack
def test_maic_lower_third_timing_and_args():
    assert brandpack.lower_third_at(None) is None
    assert brandpack.lower_third_at([0.0]) is None
    assert brandpack.lower_third_at([0.0, 6.2, 9.0]) == 6.7
    args = brandpack.overlay_args("v.mp4", "fr", "o.mp4", 6.7)
    assert args[args.index("-itsoffset") + 1] == "6.700"
    assert "between(t,6.700,11.200)" in args[args.index("-filter_complex") + 1]
    assert args[args.index("-c:a") + 1] == "copy"


def test_maic_lower_third_off_or_failing_keeps_the_video(monkeypatch):
    monkeypatch.setenv("BRAND_PACK", "0")
    assert brandpack.apply_lower_third("v.mp4", 3.0) == "v.mp4"
    monkeypatch.setenv("BRAND_PACK", "1")
    monkeypatch.setattr(brandpack, "_render", lambda *a, **k: None)
    assert brandpack.apply_lower_third("v.mp4", 3.0) == "v.mp4"


def test_maic_sting_falls_back_to_pillow_intro(monkeypatch, tmp_path):
    from factverse import branding
    made = []
    monkeypatch.setattr(branding, "make_intro", lambda out: made.append("pillow") or out)
    monkeypatch.setenv("BRAND_PACK", "1")
    monkeypatch.setattr(brandpack, "make_sting", lambda out: None)
    branding._make_intro_any(str(tmp_path / "i.mp4"))
    assert made == ["pillow"]
    monkeypatch.setattr(brandpack, "make_sting", lambda out: out)
    branding._make_intro_any(str(tmp_path / "i.mp4"))
    assert made == ["pillow"]
    # the stamp changes with the switch, so a cached bumper is re-rendered
    on = branding._brand_stamp()
    monkeypatch.setenv("BRAND_PACK", "0")
    assert branding._brand_stamp() != on


def test_maic_sting_args_pad_audio_to_length():
    a = brandpack.sting_args("fr", "s.wav", "o.mp4", 1920, 1080, 2.0)
    assert "apad,atrim=0:2.000" in a and a[a.index("-t") + 1] == "2.000"
    assert "-c:a" not in brandpack.sting_args("fr", None, "o.mp4", 1080, 1920, 1.6)


# ------------------------------------------------------------------ voice
def test_maic_config_default_is_the_edge_human_voice():
    """MAIC.1b: Chatterbox is the provider; the edge voice below stays the fallback
    (and is what speaks wherever `chatterbox_python` is not installed, e.g. CI)."""
    cfg = json.loads((Path(fv.BASE) / "config.json").read_text(encoding="utf-8"))
    assert cfg["tts_provider"] == "chatterbox" and cfg["chatterbox_python"] == ""
    assert cfg["voice"].endswith("Neural")
    rate = int(cfg["voice_rate"].strip("%+"))
    assert 8 <= rate <= 15
    assert cfg["explainers"] is True and cfg["brand_pack"] is True


def test_maic_edge_dialogue_needs_a_second_voice(monkeypatch):
    dialogue = {"scenes": [{"narration": "hello there", "speaker": "a"},
                           {"narration": "hi back", "speaker": "b"}]}
    monkeypatch.setenv("EDGE_VOICE_B", "")
    assert ap._dialogue_segments(dialogue, "", edge=True) is None
    monkeypatch.setenv("EDGE_VOICE_B", "en-US-AndrewMultilingualNeural")
    monkeypatch.setattr(fv, "VOICE", "en-IN-NeerjaExpressiveNeural")
    segs = ap._dialogue_segments(dialogue, "", edge=True)
    assert segs == [("en-IN-NeerjaExpressiveNeural", "hello there"),
                    ("en-US-AndrewMultilingualNeural", "hi back")]


def test_maic_edge_concat_args_join_with_a_breath():
    a = ap._edge_concat_args(["a.mp3", "b.mp3"], "o.mp3")
    g = a[a.index("-filter_complex") + 1]
    assert "apad=pad_dur=0.18" in g and "concat=n=2:v=0:a=1" in g


def test_maic_edge_route_single_voice(monkeypatch):
    monkeypatch.setattr(fv, "TTS_PROVIDER", "edge")
    monkeypatch.setattr(ap.tts_eleven, "available", lambda: False)
    monkeypatch.setattr(ap.tts_kokoro, "available", lambda: pytest.fail("kokoro on edge route"))
    calls = []
    monkeypatch.setattr(ap.captions, "synth_with_words",
                        lambda text, v, r, out: calls.append((v, r)) or [(0.0, 0.5, "hi")])
    audio, words = ap.synthesize_voice("hi", {})
    assert words == [(0.0, 0.5, "hi")] and calls == [(fv.VOICE, fv.RATE)]


def test_maic_edge_multi_falls_back_when_a_turn_fails(monkeypatch):
    monkeypatch.setattr(fv, "TTS_PROVIDER", "edge")
    monkeypatch.setattr(ap.tts_eleven, "available", lambda: False)
    monkeypatch.setenv("EDGE_VOICE_B", "en-US-AndrewMultilingualNeural")
    monkeypatch.setattr(ap, "_edge_multi", lambda segs, out: None)
    monkeypatch.setattr(ap.captions, "synth_with_words", lambda *a, **k: [(0.0, 0.5, "one")])
    dialogue = {"scenes": [{"narration": "a", "speaker": "a"}, {"narration": "b", "speaker": "b"}]}
    audio, words = ap.synthesize_voice("a . . . b", dialogue)
    assert words == [(0.0, 0.5, "one")]


def test_maic_outro_follows_the_pack(monkeypatch, tmp_path):
    """The sheet of the first sample ended on the Pillow outro (another font and
    emblem) after a pack sting — the outro must follow the same switch."""
    from factverse import branding
    made = []
    monkeypatch.setattr(branding, "make_outro", lambda out: made.append("pillow") or out)
    monkeypatch.setenv("BRAND_PACK", "1")
    monkeypatch.setattr(brandpack, "make_outro", lambda out: None)
    branding._make_outro_any(str(tmp_path / "o.mp4"))
    monkeypatch.setattr(brandpack, "make_outro", lambda out: out)
    branding._make_outro_any(str(tmp_path / "o.mp4"))
    assert made == ["pillow"]
    monkeypatch.setenv("BRAND_PACK", "0")
    branding._make_outro_any(str(tmp_path / "o.mp4"))
    assert made == ["pillow", "pillow"]


def test_maic_vertical_board_takes_six_steps():
    six = [{"label": f"s{i}"} for i in range(6)]
    assert ex.normalize(_maic_board(steps=six)) is None
    assert len(ex.normalize(_maic_board(steps=six), max_steps=ex.MAX_STEPS_V)["steps"]) == 6


# ------------------------------------------------------------------ word budgets (review item 4)
def test_maic_word_budgets_follow_the_measured_voice(monkeypatch):
    """Emma +10% reads 3.64 w/s against Kokoro 1.0's 3.21 on the same passage, so every
    budget grows by 1.134 and the video lands at the length the budgets were tuned for."""
    monkeypatch.delenv("VOICE_WORD_FACTOR", raising=False)
    monkeypatch.setenv("TTS_PROVIDER", "edge")
    monkeypatch.setenv("VOICE", "en-US-EmmaMultilingualNeural")
    monkeypatch.setenv("VOICE_RATE", "+10%")
    assert fv.voice_word_factor() == 1.134
    assert fv.word_budget(620) == 703 and fv.word_budget(900) == 1021
    assert fv.word_range("55-80") == "62-91"
    from factverse import opening, native_short
    assert opening.pilot_words() == (454, 567)
    # seconds stay where they were: words / wps is the same within 1 %
    for base in (620, 900, 400, 500):
        kokoro_s = base / fv.MEASURED_WPS[fv.BUDGET_BASE]
        emma_s = fv.word_budget(base) / 3.64
        assert abs(emma_s - kokoro_s) / kokoro_s < 0.01
    assert "62-91 words each" in ap._output_contract("14-18", "55-80")
    assert fv.word_budget(native_short.MAX_WORDS) == 74
    import inspect
    assert "fv.word_budget(MAX_WORDS)" in inspect.getsource(native_short)


def test_maic_word_factor_is_one_for_kokoro_and_unknown_voices(monkeypatch):
    monkeypatch.delenv("VOICE_WORD_FACTOR", raising=False)
    monkeypatch.setenv("TTS_PROVIDER", "kokoro")
    monkeypatch.setenv("KOKORO_VOICE", "af_heart")
    monkeypatch.setenv("VOICE_SPEED", "1.0")
    assert fv.voice_word_factor() == 1.0
    monkeypatch.setenv("TTS_PROVIDER", "edge")
    monkeypatch.setenv("VOICE", "xx-Unmeasured")
    assert fv.voice_word_factor() == 1.0           # never a guess
    monkeypatch.setenv("VOICE_WORD_FACTOR", "oops")
    assert fv.voice_word_factor() == 1.0


# ------------------------------------------------------------------ review of MAIC.1
def test_maic_captions_get_a_backing_box_only_with_the_pack(tmp_path):
    from factverse import captions
    words = [(0.0, 0.4, "Terminal."), (0.4, 0.8, "The"), (0.8, 1.2, "script")]
    plain = captions.build_ass(words, str(tmp_path / "a.ass"), play_w=1280, play_h=720)
    boxed = captions.build_ass(words, str(tmp_path / "b.ass"), play_w=1280, play_h=720, box=True)
    style = lambda path: next(l for l in open(path, encoding="utf-8") if l.startswith("Style: Live"))
    assert ",1,4,1,2," in style(plain)                 # default unchanged: outline 4, shadow 1
    sb = style(boxed).split(",")
    # BorderStyle 3 = opaque box in the outline colour; black at alpha 0x50
    assert sb[15] == "3" and sb[16] == "9" and sb[17] == "0" and sb[5] == "&H50000000"


def test_maic_board_never_waits_for_its_first_cue():
    b = ex.normalize(_maic_board())
    late = [(9.0 + 5.0, 9.0 + 5.3, "You"), (9.0 + 5.3, 9.0 + 5.6, "ask")]
    for rv in (ex.reveal_times(b, 9.0), ex.reveal_times(b, 9.0, late, 9.0),
               ex.reveal_times(b, 30.0)):
        assert rv[0] == ex.INTRO_S <= 0.6
    page = ex.PAGE.read_text(encoding="utf-8")
    assert "WIPE = 0.45" in page and "GHOST_AT = 0.3" in page      # wipe done before step 1
    assert "SAFE_TOP = 0.061" in page                              # title-safe top >= 5 %


def test_maic_vertical_bumpers_use_the_pack_and_fall_back(monkeypatch, tmp_path):
    from factverse import shorts
    calls = []
    monkeypatch.setattr(brandpack, "on", lambda: True)
    monkeypatch.setattr(brandpack, "make_sting", lambda out, vertical=False: calls.append(("sting", vertical)) or out)
    monkeypatch.setattr(brandpack, "make_outro", lambda out, vertical=False: calls.append(("outro", vertical)) or out)
    assert shorts._make_vintro(str(tmp_path / "i.mp4")) == str(tmp_path / "i.mp4")
    assert shorts._make_voutro(str(tmp_path / "o.mp4")) == str(tmp_path / "o.mp4")
    assert calls == [("sting", True), ("outro", True)]
    # a failed or switched-off pack hands the job to the Pillow body (never no bumper)
    monkeypatch.setattr(brandpack, "make_sting", lambda out, vertical=False: None)
    assert shorts._pack_bumper("intro", "x") is None
    monkeypatch.setattr(brandpack, "on", lambda: False)
    assert shorts._pack_bumper("outro", "x") is None and calls == [("sting", True), ("outro", True)]
