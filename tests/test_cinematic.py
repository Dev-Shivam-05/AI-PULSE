"""Cinematic look (factverse/cinematic.py): opt-in per channel, pure arg builders, no ffmpeg."""
import json
from pathlib import Path

from factverse import ai_pipeline as ap
from factverse import captions, cinematic as cm, clone_short, shorts
from factverse import config as fv

ROOT = Path(__file__).resolve().parents[1]
CINE = cm.settings({"cinematic": {}})


def _cine_channel(name: str) -> dict:
    return json.loads((ROOT / "channels" / f"{name}.json").read_text(encoding="utf-8"))


def _cine_on(monkeypatch):
    monkeypatch.setattr(cm.fv, "CHANNEL_ID", "cl-history")
    monkeypatch.setitem(cm.fv.CONFIG, "cinematic", _cine_channel("cl-history")["cinematic"])


# ------------------------------------------------------------------ the gate

def test_cinematic_only_cl_history_opts_in():
    assert cm.settings(_cine_channel("cl-history")) is not None
    assert cm.settings(_cine_channel("cl-space")) is None
    assert cm.settings(_cine_channel("cl-world")) is None
    assert cm.settings(json.loads((ROOT / "config.json").read_text(encoding="utf-8"))) is None


def test_cinematic_current_needs_a_clone_and_the_key(monkeypatch):
    monkeypatch.setattr(cm.fv, "CHANNEL_ID", "")
    monkeypatch.setitem(cm.fv.CONFIG, "cinematic", {})
    assert cm.current() is None                                   # ToolDojo never opts in
    _cine_on(monkeypatch)
    assert cm.current()["letterbox"] is True
    monkeypatch.setitem(cm.fv.CONFIG, "cinematic", {"grain": 99})
    assert cm.current() is None                                   # unhonourable -> plain look


def test_cinematic_off_builds_exactly_the_old_ffmpeg_commands(monkeypatch, tmp_path):
    monkeypatch.setattr(cm.fv, "CHANNEL_ID", "cl-space")
    monkeypatch.delitem(cm.fv.CONFIG, "cinematic", raising=False)
    assert cm.current() is None and cm.short_look(cm.current()) == ""

    # the long video's caption pass
    seen = []

    class _R:
        returncode, stderr = 1, ""

    monkeypatch.delenv("FV_ENCODER", raising=False)
    monkeypatch.setattr(captions.subprocess, "run", lambda a, **k: seen.append(a) or _R())
    monkeypatch.setattr(captions.fv, "LOGS", tmp_path)
    captions.burn_ass("v.mp4", str(tmp_path / "c.ass"))
    assert seen == [[fv.FFMPEG or "ffmpeg", "-y", "-i", "v.mp4", "-vf", "ass=c.ass",
                     "-c:v", "libx264", "-preset", "fast", "-crf", "21",
                     "-c:a", "copy", "-movflags", "+faststart", "v_cap.mp4"]]

    # the crop Short, the board Short, the dissolve join, the caption style
    assert shorts.crop_vf("OVR") == ("crop=ih*9/16:ih:(iw-ih*9/16)/2:0,"
                                     f"scale={shorts.VW}:{shorts.VH},setsar=1,OVR")
    mux = clone_short.mux_args("b.mp4", "v.mp3", "learn.ass", 10.0, "o.mp4")
    assert mux[mux.index("-filter_complex") + 1] == "[0:v]ass=learn.ass[v];[1:a]apad,atrim=0:10.000[a]"
    eng = ap.eng
    assert eng.xfade_join_args(["a", "b"], [5.0, 5.0], [True], "o") == \
        eng.xfade_join_args(["a", "b"], [5.0, 5.0], [True], "o", xd=eng.XFADE_S)
    words = [(0.0, 0.5, "Rome")]
    ass = Path(captions.build_ass(words, str(tmp_path / "p.ass"))).read_text(encoding="utf-8")
    assert "Style: Live,Arial,50," in ass and ",0,0,1,4,1,2,80,80,70,1" in ass


def _cine_render(monkeypatch, tmp_path):
    """_render_longform with every heavy seam stubbed; returns what each was handed."""
    got = {}
    monkeypatch.setattr(ap.eng, "step3_download", lambda s: [["a.mp4"], ["b.mp4"]])
    monkeypatch.setattr(ap, "synthesize_voice", lambda n, s: ("voice.mp3", []))
    monkeypatch.setattr(ap.captions, "transcribe_words", lambda a: [(0.0, 1.0, "Rome")])
    monkeypatch.setattr(ap.captions, "correct_words", lambda w, n: w)
    monkeypatch.setattr(ap.eng, "dur", lambda f: 20.0)
    monkeypatch.setattr(ap, "scene_durations", lambda s, w, d: [10.0, 10.0])
    monkeypatch.setattr(ap, "CLONE_LANE", True)
    monkeypatch.setattr(ap, "cohort_on", lambda: False)

    def _build(script, clips, audio, srt, **kw):
        got["build"], got["clips"] = kw, clips
        return str(tmp_path / "v.mp4")

    monkeypatch.setattr(ap.eng, "step5_build", _build)
    monkeypatch.setattr(ap, "_make_extras", lambda *a: ("t.jpg", []))
    monkeypatch.setattr(ap.captions, "build_ass", lambda w, o, **kw: got.setdefault("ass", kw) and o or o)
    monkeypatch.setattr(ap.captions, "burn_ass",
                        lambda v, a, **kw: got.setdefault("burn", kw) and v or v)
    monkeypatch.setattr(ap.cinematic, "restage", lambda c, s, cine: [["new_a.mp4"], ["new_b.mp4"]])
    monkeypatch.setattr(ap.cinematic, "make_title_card", lambda *a: "card.png")
    monkeypatch.setattr(ap.branding, "add_intro_outro", lambda v, **kw: v)
    monkeypatch.setattr(ap.l2, "inject", lambda v, at, **kw: (v, {"insight": None}))
    monkeypatch.setattr(ap, "qa_video", lambda v, d: True)
    script = {"title": "Rome", "format": "evergreen", "scenes": [{}, {}]}
    assert ap._render_longform(script, "Rome", "evergreen")
    return got


def test_cinematic_render_longform_untouched_without_the_key(monkeypatch, tmp_path):
    monkeypatch.setattr(cm.fv, "CHANNEL_ID", "cl-space")
    monkeypatch.delitem(cm.fv.CONFIG, "cinematic", raising=False)
    got = _cine_render(monkeypatch, tmp_path)
    assert got["clips"] == [["a.mp4"], ["b.mp4"]]
    assert got["build"] == {"scene_durs": [10.0, 10.0]}
    assert sorted(got["ass"]) == ["play_h", "play_w"]
    assert sorted(got["burn"]) == ["citations"]


def test_cinematic_render_longform_with_the_key(monkeypatch, tmp_path):
    _cine_on(monkeypatch)
    got = _cine_render(monkeypatch, tmp_path)
    assert got["clips"] == [["new_a.mp4"], ["new_b.mp4"]]
    assert got["build"]["xfade_s"] == 0.9
    assert got["ass"]["fontsize"] == 31 and got["ass"]["margin_v"] == 23
    assert "pad=1920:1080" in got["burn"]["finish"] and got["burn"]["card"] == "card.png"
    assert got["burn"]["card_s"] == 3.2


# ------------------------------------------------------------------ shots and finish

def test_cinematic_shot_grammar_rules():
    for n in range(1, 60):
        plan = cm.shot_plan(n)
        kinds = [s["kind"] for s in plan]
        assert len(plan) == n and all(k in cm.SHOT_KINDS for k in kinds)
        assert "parallax" not in kinds                                    # it ghosted map labels
        assert all(a != b for a, b in zip(kinds, kinds[1:])), kinds       # never the same move twice
        if n > 1:
            assert kinds[0] == "establish" and kinds[-1] == "push"        # open wide, land on the hero
    assert cm.shot_plan(0) == [] and cm.shot_plan(8) == cm.shot_plan(8)


def test_cinematic_zoompan_is_eased_and_stays_inside_the_canvas():
    for kind in cm.SHOT_KINDS:
        f = cm.zoompan_filter({"kind": kind, "dir": 1, "fx": 0.62, "fy": 0.42}, 6.0)
        assert f.startswith("scale=iw*2:ih*2") and "zoompan=" in f and "d=180" in f
        assert "*(3-2*" in f                                              # smoothstep, not linear
        assert "iw-iw/zoom" in f and "ih-ih/zoom" in f                    # the crop is clamped


def test_cinematic_letterbox_math_finish_order_and_short_look():
    chain = cm.finish_chain(CINE)
    assert "crop=1920:804:0:138,pad=1920:1080:0:138" in chain
    assert chain.index("curves") < chain.index("vignette") < chain.index("noise") < chain.index("crop=")
    look = cm.short_look(CINE)
    assert "noise=alls=6" in look and "vignette" in look and "pad=" not in look and "crop=" not in look
    assert shorts.crop_vf("OVR", look).endswith(f"setsar=1,{look},OVR")
    mux = clone_short.mux_args("b.mp4", "v.mp3", "learn.ass", 10.0, "o.mp4", look)
    assert f"[0:v]{look},ass=learn.ass[v];" in mux[mux.index("-filter_complex") + 1]


def test_cinematic_burn_args_grade_under_the_captions():
    a = cm.burn_args("ffmpeg", "v.mp4", "c.ass", ",drawtext=x", "o.mp4",
                     cm.finish_chain(CINE), "card.png", 3.2, 0.9)
    g = a[a.index("-filter_complex") + 1]
    assert "overlay=0:0:eof_action=pass" in g and "fade=t=out:st=2.300:d=0.900:alpha=1" in g
    assert g.index("overlay=") < g.index("curves") < g.index("pad=") < g.index("ass=c.ass")
    assert g.endswith("ass=c.ass,drawtext=x,format=yuv420p[v]")
    assert "0:a?" in a and a[a.index("-c:a") + 1] == "copy"
    bare = cm.burn_args("ffmpeg", "v.mp4", "c.ass", "", "o.mp4", "vignette=PI/5")
    assert bare.count("-i") == 1 and "overlay" not in bare[bare.index("-filter_complex") + 1]


def test_cinematic_dissolve_length_reaches_the_join():
    args = ap.eng.xfade_join_args(["a", "b"], [5.0, 5.0], [True], "o", xd=0.9)
    assert "duration=0.9" in args[args.index("-filter_complex") + 1]


def test_cinematic_restage_reshoots_stills_to_their_share_and_fits_the_board(tmp_path):
    for name in ("s0", "s1"):
        (tmp_path / f"{name}.jpg").write_bytes(b"x")
    clips = [[str(tmp_path / "s0.mp4"), str(tmp_path / "s1.mp4")], [str(tmp_path / "board.mp4")]]
    seen = []

    def _run(args, out):
        seen.append(args)
        return len(seen) != 2                      # the second render fails

    out = cm.restage(clips, [12.0, 7.0], CINE, run=_run)
    assert [len(r) for r in out] == [2, 1]
    assert out[0][0].endswith("s0_cine000_0.mp4")
    assert out[0][1] == clips[0][1]                # a failed shot keeps the old clip
    assert seen[0][seen[0].index("-frames:v") + 1] == str(round(6.15 * 30))
    board_vf = seen[2][seen[2].index("-vf") + 1]
    assert "scale=1920:804:force_original_aspect_ratio=decrease" in board_vf
    assert all("color_trc=unknown" in a[a.index("-vf") + 1] for a in seen)
    assert clips[0][0].endswith("s0.mp4")          # the input list is untouched


def test_cinematic_title_card_draws_and_rejects_an_unfittable_title(tmp_path):
    profile = {"bg": [24, 18, 12], "accent": [212, 166, 82], "text": [230, 214, 180],
               "title_font": "C:/Windows/Fonts/georgiab.ttf", "name": "Chronicle Lane"}
    from PIL import ImageFont
    font = str(fv.ASSETS / "fonts" / "short.ttf")
    if not Path(font).exists():
        import pytest
        try:
            ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 20)
        except OSError:
            pytest.skip("no TrueType font on this machine")
    out = tmp_path / "t.jpg"
    cm.title_card(profile, "HISTORY, TOLD STRAIGHT", "Battle of Talas 751: How Paper Crossed Asia", out)
    from PIL import Image
    assert Image.open(out).size == (1920, 1080)
    try:
        cm.title_card(profile, "X", "word " * 80, tmp_path / "x.jpg")
    except ValueError:
        return
    raise AssertionError("an unfittable title must raise, not clip")
