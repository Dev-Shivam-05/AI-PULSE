"""quality-v3 (spec docs/spec/ai-pulse-quality-v3.md): motion diagrams, the text check,
eased crossfades, voice polish, knowledge rules. Pure functions only - no ffmpeg, no
Chromium, no model, no network."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from factverse import ai_pipeline as ap               # noqa: E402
from factverse import captions, flowanim, knowledge   # noqa: E402
from factverse import textcheck, voicepolish          # noqa: E402
from factverse import explainer                       # noqa: E402
import factverse_engine as eng                        # noqa: E402


# ------------------------------------------------------------------ diagrams
def _qv3_graph():
    return {"title": "How RAG answers a question", "kind": "architecture", "scene_num": 3,
            "nodes": [{"id": "d", "label": "Your documents", "sub": "split into chunks", "row": 0, "col": 0},
                      {"id": "e", "label": "Embeddings", "sub": "1536 numbers", "row": 0, "col": 1},
                      {"id": "q", "label": "Your question", "row": 1, "col": 0},
                      {"id": "t", "label": "Top 5 chunks", "row": 1, "col": 1}],
            "edges": [["d", "e"], ["e", "t"], ["q", "t"], ["q", "nope"], ["t", "t"], ["d", "e"]]}


def test_qv3_normalize_graph_maps_ids_and_drops_bad_edges():
    b = flowanim.normalize(_qv3_graph())
    assert b["kind"] == "architecture" and len(b["nodes"]) == 4
    assert b["edges"] == [[0, 1], [1, 3], [2, 3]]          # unknown id, self loop, duplicate dropped
    assert b["nodes"][0]["row"] == 0 and b["nodes"][3]["col"] == 1
    assert b["steps"][1] == {"label": "Embeddings", "detail": "1536 numbers", "cue": ""}


def test_qv3_normalize_legacy_steps_become_a_chain():
    b = flowanim.normalize({"title": "Three steps", "steps": [
        {"label": "One", "detail": "a"}, {"label": "Two"}, "Three"]})
    assert [n["label"] for n in b["nodes"]] == ["One", "Two", "Three"]
    assert b["edges"] == [[0, 1], [1, 2]]


def test_qv3_normalize_refuses_and_coerces():
    assert flowanim.normalize("not a dict") is None
    assert flowanim.normalize({"title": "x", "nodes": [{"label": "a"}, {"label": "b"}]}) is None
    g = _qv3_graph()
    g["nodes"][1]["row"], g["nodes"][1]["col"] = 0, 0                 # two boxes in one cell
    assert all("row" not in n for n in flowanim.normalize(g)["nodes"])  # -> auto layout
    v = flowanim.normalize(_qv3_graph(), vertical=True)               # Shorts: one column, a chain
    assert all("row" not in n for n in v["nodes"]) and v["edges"] == [[0, 1], [1, 2], [2, 3]]


def test_qv3_place_is_behind_the_switch(monkeypatch):
    called = {}
    monkeypatch.setenv("EXPLAINERS", "1")
    monkeypatch.setenv("QUALITY_V3", "1")
    monkeypatch.setattr(flowanim, "place", lambda *a: called.setdefault("flow", True) and None)
    explainer.place({"explainer": {}}, [["a"]], [10.0], [])
    assert called == {"flow": True}


def test_qv3_reveal_times_leave_the_recap_window():
    b = flowanim.normalize(_qv3_graph())
    r = flowanim.reveal_times(b, 20.0, None, 0.0)
    assert r[0] == explainer.INTRO_S and r == sorted(r)
    assert r[-1] <= 20.0 - flowanim.RECAP_S - explainer.STEP_ANIM_S + 1e-6
    assert explainer.OUTRO_S == 0.8                                    # restored


# ------------------------------------------------------------------ text check
def _qv3_report(**over):
    t = {"id": "node0.label", "role": "body", "px": 46, "lines": 2, "overflow": False, "text": "x"}
    t.update(over)
    return {"texts": [t, {"id": "title", "role": "title", "px": 84, "lines": 1, "overflow": False}],
            "boxes": [{"id": "title", "x": 96, "y": 120, "w": 900, "h": 90},
                      {"id": "node0", "x": 96, "y": 260, "w": 360, "h": 240}]}


def test_qv3_text_check_passes_and_fails_each_rule():
    assert textcheck.check_report(_qv3_report()) == []
    assert "44 px" in textcheck.check_report(_qv3_report(px=40))[0]
    assert "lines" in textcheck.check_report(_qv3_report(lines=3))[0]
    assert "overflows" in textcheck.check_report(_qv3_report(overflow=True))[0]
    assert textcheck.check_report(_qv3_report(px=50), vertical=True)[0].startswith("node0.label: 50 px < 56")
    r = _qv3_report()
    r["boxes"][1]["y"] = 150                                           # under the title
    assert any("overlaps the title" in p for p in textcheck.check_report(r))
    r = _qv3_report()
    r["boxes"][1]["h"] = 600                                           # into the caption band
    assert any("caption band" in p for p in textcheck.check_report(r))
    assert textcheck.check_report({}) == ["no text report"]


def test_qv3_title_minimum_is_72():
    r = _qv3_report()
    r["texts"][1]["px"] = 70
    assert any("72 px" in p for p in textcheck.check_report(r))


def _qv3_words(text, step=0.4):
    return [(i * step, i * step + 0.35, w) for i, w in enumerate(text.split())]


def test_qv3_caption_check_measures_drawn_size(tmp_path):
    words = _qv3_words("retrieval augmented generation pipelines are everywhere now")
    ok = captions.build_ass(words, str(tmp_path / "a.ass"), play_w=1280, play_h=720, fontsize=50)
    assert textcheck.check_ass(ok, 1920, 1080) == []                   # 50 at 720 = 75 px at 1080
    small = captions.build_ass(words, str(tmp_path / "b.ass"), play_w=1280, play_h=720, fontsize=24)
    assert any("< 44 px" in p for p in textcheck.check_ass(small, 1920, 1080))
    wide = captions.build_ass(_qv3_words("internationalization " * 6), str(tmp_path / "c.ass"),
                              play_w=1280, play_h=720, fontsize=50, max_words=6)
    assert any("wide" in p for p in textcheck.check_ass(wide, 1920, 1080))


def test_qv3_enforce_strict_raises():
    assert textcheck.enforce([], "x", strict=True) is True
    assert textcheck.enforce(["bad"], "x", strict=False) is False
    try:
        textcheck.enforce(["bad"], "x", strict=True)
        raise AssertionError("should raise")
    except textcheck.TextCheckError:
        pass


# ------------------------------------------------------------------ transitions
def test_qv3_eased_crossfade_args():
    g, label = eng.xfade_graph([5.0, 5.0, 5.0], [True, True], xd=eng.SMOOTH_XFADE_S, expr=eng.EASE_EXPR)
    assert g.count("xfade=transition=custom:expr='") == 2 and "duration=0.4" in g
    assert "offset=4.600" in g and "offset=9.600" in g                 # ends on the boundary
    plain, _ = eng.xfade_graph([5.0, 5.0], [True])
    assert "transition=fade:duration=0.5" in plain                     # off: unchanged
    a = eng.xfade_join_args(["a.ts", "b.ts"], [5.0, 5.0], [True], "o.ts", smooth=True, fmt="mpegts")
    assert a[-3:] == ["-f", "mpegts", "o.ts"] and "transition=custom" in a[a.index("-filter_complex") + 1]
    assert 0.3 <= eng.SMOOTH_XFADE_S <= 0.5


def test_qv3_ease_expression_is_cubic_in_out():
    # evaluate the same formula in Python at the ends and the middle
    def ease(u):
        return 4 * u ** 3 if u < 0.5 else 1 - (2 - 2 * u) ** 3 / 2
    assert ease(0) == 0 and ease(1) == 1 and abs(ease(0.5) - 0.5) < 1e-9 and ease(0.25) < 0.25
    assert "4*pow(ld(0),3)" in eng.EASE_EXPR and "1-pow(2-2*ld(0),3)/2" in eng.EASE_EXPR


def test_qv3_smooth_follows_the_switch(monkeypatch):
    monkeypatch.setenv("QUALITY_V3", "0")
    assert eng.smooth_on() is False
    monkeypatch.setenv("QUALITY_V3", "1")
    assert eng.smooth_on() is True


# ------------------------------------------------------------------ voice polish
def test_qv3_polish_args_measure_then_linear_gain():
    m = voicepolish.polish_args("in.wav", "out.wav", 12.0)
    g = m[m.index("-filter_complex") + 1]
    assert "ebur128" in g and m[-3:] == ["-f", "null", "-"]
    for part in ("afftdn", "highpass=f=70", "equalizer=f=250", "equalizer=f=2500",
                 "anoisesrc=color=pink", "duration=12.000", "normalize=0"):
        assert part in g, part
    # the UTMOS ablation dropped both (each lowered predicted MOS for both voices)
    assert "deesser" not in g and "acompressor" not in g
    r = voicepolish.polish_args("in.wav", "out.wav", 12.0, gain_db=3.25)
    g2 = r[r.index("-filter_complex") + 1]
    assert "volume=3.25dB" in g2 and "alimiter" in g2 and "loudnorm" not in g2 and r[-1] == "out.wav"


def test_qv3_measured_lufs_parses_the_summary():
    err = "...\n  Integrated loudness:\n    I:         -21.4 LUFS\n    Threshold: -31.6 LUFS\n"
    assert voicepolish.measured_lufs(err) == -21.4
    assert voicepolish.measured_lufs("nothing") is None


# ------------------------------------------------------------------ knowledge
def test_qv3_sources_are_only_copied_urls():
    s = {"grounding": "see https://arxiv.org/abs/2005.11401 and more",
         "sources": [{"title": "RAG paper", "url": "https://arxiv.org/abs/2005.11401"},
                     {"title": "made up", "url": "https://example.com/invented"},
                     {"title": "js", "url": "javascript:alert(1)"},
                     "https://arxiv.org/abs/2005.11401"]}
    out = knowledge.trusted_sources(s)
    assert out == [{"title": "RAG paper", "url": "https://arxiv.org/abs/2005.11401"}]
    assert knowledge.trusted_sources({"sources": "nonsense"}) == []


def test_qv3_description_block_is_added_once():
    src = [{"title": "RAG paper", "url": "https://arxiv.org/abs/2005.11401"}]
    d1 = knowledge.add_to_description("Hello.\n\n#AI", src)
    assert d1.endswith("Sources:\n- RAG paper: https://arxiv.org/abs/2005.11401")
    assert knowledge.add_to_description(d1, src) == d1
    assert knowledge.add_to_description("x", []) == "x"


def test_qv3_filler_hits():
    assert knowledge.filler_hits("In today's video, let's dive in!") == ["in today's video", "let's dive in"]
    assert knowledge.filler_hits("RAG searched 21 million passages.") == []


def test_qv3_sources_is_carried_and_listed(monkeypatch):
    assert "sources" in ap._CARRY
    monkeypatch.setenv("QUALITY_V3", "1")
    raw = {"title": "RAG", "description": "About RAG.",
           "grounding": "https://arxiv.org/abs/2005.11401",
           "sources": [{"title": "RAG paper", "url": "https://arxiv.org/abs/2005.11401"},
                       {"title": "fake", "url": "https://fake.example/x"}],
           "scenes": [{"scene_num": i, "narration": "word " * 30, "visual_query": "x"} for i in range(1, 6)]}
    s = ap._validate_script(raw, "RAG", "")
    assert s is not None
    assert s["description"].count("Sources:") == 1 and "fake.example" not in s["description"]
    s2 = ap._validate_script(s, "RAG", "")
    assert s2["description"].count("Sources:") == 1


def test_qv3_writer_prompt_gets_the_rules_only_when_on(monkeypatch):
    monkeypatch.setenv("EXPLAINERS", "1")
    monkeypatch.setenv("QUALITY_V3", "0")
    off = ap._output_contract("5", "50")
    assert "KNOWLEDGE RULES" not in off and '"sources"' not in off
    monkeypatch.setenv("QUALITY_V3", "1")
    on = ap._output_contract("5", "50")
    assert "KNOWLEDGE RULES" in on and '"sources":[' in on and '"nodes":' in on and '"edges"' in on


# ------------------------------------------------------------------ stat-card fallback label
def test_qv3_card_snippet_never_cuts_a_word(monkeypatch):
    from factverse import infographics as ig
    long_text = ("The idea comes from a 2020 paper by Patrick Lewis and colleagues at Facebook AI "
                 "Research. Before writing a single word, their model searched 21 million Wikipedia "
                 "passages, each 100 words long. That matters because a model's memory stops.")
    snip = ig._snippet(long_text, 160)
    assert long_text.startswith(snip) and long_text[len(snip)] == " "
    assert ig._snippet("short", 160) == "short"
    monkeypatch.setattr(ig.llm if hasattr(ig, "llm") else __import__("factverse.llm").llm,
                        "generate_json", lambda *a, **k: None, raising=False)
    cards = ig.plan_cards({"scenes": [{"narration": "Hook."}, {"narration": long_text}]})
    assert all(not c["label"].endswith("Wikipedi") for c in cards)


# ------------------------------------------------------------------ lower third vs stat card
def test_qv3_lower_third_waits_for_a_leading_stat_card(monkeypatch):
    from factverse import brandpack
    clips = [["a.mp4"], ["/t/statcard_02.mp4", "b.mp4"], ["c.mp4"]]
    shares = [10.0, 20.0, 8.0]
    monkeypatch.setenv("QUALITY_V3", "0")
    assert ap.lead_card_s(clips, shares) == 0.0          # switch off: unchanged
    monkeypatch.setenv("QUALITY_V3", "1")
    assert ap.lead_card_s(clips, shares) == 10.0         # card gets 20 s / 2 clips
    assert brandpack.lower_third_at([0.0, 10.0, 30.0], 10.0) == 20.5
    assert ap.lead_card_s([["a"], ["b.mp4", "/t/statcard_02.mp4"]], shares) == 0.0
    assert ap.lead_card_s([["a"]], shares) == 0.0
    assert ap.lead_card_s(None, shares) == 0.0           # never raises


# ------------------------------------------------------------------ caption band + contrast (X11, X12)
def test_qv3_caption_band_filter_args():
    vf = captions.band_filter(1080)
    assert vf.endswith(",") and "crop=iw:ih-820:0:820" in vf and "boxblur=10:1" in vf
    assert "overlay=0:820" in vf and "color=black@0.85" in vf
    assert captions.band_top_px(1080) == 820


def test_qv3_contrast_and_band_check(tmp_path):
    from factverse import textcheck
    assert round(textcheck.contrast((255, 255, 255), (0, 0, 0)), 1) == 21.0
    ass = tmp_path / "c.ass"
    captions.build_ass([(0.0, 0.4, "Hello"), (0.4, 0.8, "world")], str(ass), box=True)
    assert textcheck.check_ass_band(str(ass), 1080, 0.85, 820) == []
    weak = textcheck.check_ass_band(str(ass), 1080, 0.30, 820)
    assert any("contrast" in p for p in weak)                    # band too thin: fails
    high = textcheck.check_ass_band(str(ass), 1080, 0.85, 1000)
    assert any("above the band" in p for p in high)              # caption outside the band


def test_qv3_long_render_asks_for_the_band(monkeypatch):
    import inspect
    src = inspect.getsource(ap._render_longform)
    assert 'band=fv.flag("quality_v3")' in src
