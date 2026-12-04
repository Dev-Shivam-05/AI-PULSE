"""v3-MAIC.1b realism: camera moves on stills, grade, ducked bed, whooshes, voice seam.
Pure functions only — no ffmpeg, no Chromium, no model."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from factverse import camera, sounddesign as sd   # noqa: E402
from factverse import config as fv                # noqa: E402
import factverse_engine as eng                    # noqa: E402


# ------------------------------------------------------------------ camera
def _realism_rect(tag, x, y, w, h):
    return {"tag": tag, "x": x, "y": y, "w": w, "h": h}


def test_realism_focus_prefers_code_then_heading_and_scales():
    rects = [_realism_rect("h1", 0, 0, 600, 40), _realism_rect("h2", 10, 100, 300, 20),
             _realism_rect("pre", 20, 200, 500, 80), _realism_rect("pre", 20, 300, 100, 20)]
    f = camera.pick_focus(rects, 3)
    assert f["tag"] == "pre" and f["x"] == 60 and f["w"] == 1500       # largest pre, x3
    f2 = camera.pick_focus([r for r in rects if r["tag"] != "pre"], 1)
    assert f2["tag"] == "h2"
    assert camera.pick_focus([], 3) is None
    assert camera.pick_focus(["junk", None], 3) is None


def test_realism_move_plan_crop_stays_inside_and_pushes_in():
    focus = {"x": 1700, "y": 950, "w": 200, "h": 100, "tag": "pre"}    # bottom-right corner
    plan = camera.move_plan(90, focus, (100, 100))
    for f in plan:
        x0, y0, x1, y1 = f["box"]
        assert x0 >= -1e-6 and y0 >= -1e-6 and x1 <= camera.W + 1e-6 and y1 <= camera.H + 1e-6
    first, last = plan[0]["box"], plan[-1]["box"]
    assert first == (0.0, 0.0, camera.W, camera.H)                      # starts on the full view
    assert (last[2] - last[0]) == pytest.approx(camera.W / camera.PUSH_END)


def test_realism_cursor_glides_then_rests_on_target_with_one_click_ring():
    focus = {"x": 300, "y": 400, "w": 800, "h": 200, "tag": "h2"}
    plan = camera.move_plan(90, focus, (1000, 900))
    assert plan[0]["rest"] == (1000, 900)                               # starts where it was
    tx, ty = camera.cursor_target(focus)
    assert plan[-1]["rest"] == pytest.approx((tx, ty))
    rings = [i for i, f in enumerate(plan) if f["ring"] is not None]
    assert rings and rings[0] / camera.FPS >= camera.GLIDE_START + camera.GLIDE_S - 1e-6
    assert len(rings) <= int(camera.CLICK_S * camera.FPS) + 1


def test_realism_no_focus_means_centre_push():
    plan = camera.move_plan(30, None, (0, 0))
    x0, y0, x1, y1 = plan[-1]["box"]
    assert (x0 + x1) / 2 == pytest.approx(camera.W / 2)
    assert (y0 + y1) / 2 == pytest.approx(camera.H / 2)


def test_realism_ease_is_bounded_and_monotone():
    vals = [camera.ease(t / 20) for t in range(-2, 23)]
    assert vals[0] == 0 and vals[-1] == 1
    assert all(b >= a for a, b in zip(vals, vals[1:]))


def test_realism_focus_meta_is_json_and_capped():
    meta = json.loads(camera.focus_meta([_realism_rect("h2", 1, 2, 3, 4)] * 50 + ["x"], 3))
    assert meta["scale"] == 3 and len(meta["rects"]) == 40


# ------------------------------------------------------------------ sound
def test_realism_sfx_times_skip_edges_and_bursts():
    assert sd.sfx_times([0.2, 3.0, 4.0, 7.5, 99.8], 100.0) == [3.0, 7.5]
    assert sd.sfx_times([], 50) == []


def test_realism_whoosh_peaks_where_the_transition_is():
    total, t = 6.0, 3.0
    buf = sd.sfx_array([t], total)
    env = np.abs(buf).sum(axis=1)
    # 50 ms windows: the loudest one is within 0.12 s of the transition time
    win = int(0.05 * sd.SR)
    sums = [env[i:i + win].sum() for i in range(0, len(env) - win, win)]
    peak_t = (int(np.argmax(sums)) + 0.5) * 0.05
    assert abs(peak_t - t) < 0.12
    assert np.max(np.abs(buf)) <= sd.SFX_GAIN + 1e-6


def test_realism_bed_is_a_seamless_stereo_loop():
    bed = sd.make_bed(cycles=1)
    assert bed.ndim == 2 and bed.shape[1] == 2
    assert np.max(np.abs(bed)) <= 0.7 + 1e-6
    # loop seam: the jump from the last sample to the first is no bigger than a
    # typical sample-to-sample step inside the track
    step = np.abs(np.diff(bed, axis=0)).max()
    assert np.abs(bed[0] - bed[-1]).max() <= step + 1e-6


def test_realism_duck_graph_keys_the_bed_on_the_voice():
    g = sd.duck_graph("1:a", "2:a", "3:a", 120.0)
    assert "asplit=2[voice][key]" in g
    assert f"volume={sd.BED_GAIN}" in g
    assert "[bedraw][key]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=380[music]" in g
    assert "[voice][music][sfx]amix=inputs=3:duration=first:normalize=0[a]" in g
    assert "afade=t=out:st=118.000:d=2.0" in g


def test_realism_duck_graph_voice_only_and_sfx_only():
    assert sd.duck_graph("1:a", None, None, 10) == "[1:a]aformat=fltp:44100:stereo,volume=1.0[a]"
    g = sd.duck_graph("1:a", None, "2:a", 10)
    assert "sidechaincompress" not in g and "amix=inputs=2" in g


def test_realism_mux_finish_grades_and_numbers_inputs():
    a = eng.mux_args("j.mp4", "v.mp3", 300.0, "f.mp4", bgm="bed.mp3", sfx="sfx.wav", finish=True)
    assert a[:9] == ["ffmpeg", "-y", "-i", "j.mp4", "-i", "v.mp3", "-i", "bed.mp3", "-i"]
    fc = a[a.index("-filter_complex") + 1]
    assert camera.GRADE_VF in fc and "noise=alls=3:allf=t" in fc
    assert "[2:a]aloop" in fc and "[3:a]aformat" in fc
    b = eng.mux_args("j.mp4", "v.mp3", 300.0, "f.mp4", sfx="sfx.wav", finish=True)
    fcb = b[b.index("-filter_complex") + 1]
    assert "[2:a]aformat=fltp:44100:stereo,atrim" in fcb and "sidechaincompress" not in fcb


def test_realism_finish_off_is_todays_mux():
    assert eng.mux_args("j.mp4", "v.mp3", 300.0, "f.mp4", bgm="b.mp3") == \
        eng.mux_args("j.mp4", "v.mp3", 300.0, "f.mp4", bgm="b.mp3", sfx="s.wav", finish=False)


def test_realism_switches_are_off_in_tests():
    assert fv.flag("realism", True) is False
    assert fv.flag("camera_moves", True) is False


# ------------------------------------------------------------------ voice v2
from factverse import tts_chatterbox as tc          # noqa: E402
from factverse import ai_pipeline as ap             # noqa: E402


def test_realism_chatterbox_job_reads_the_settings(monkeypatch):
    monkeypatch.setenv("CHATTERBOX_MODEL", "original")
    monkeypatch.setenv("CHATTERBOX_SPEED", "1.0")
    j = tc.job("Hi . . . there")
    assert j["model"] == "original" and j["speed"] == 1.0
    assert j["sentence_gap"] == 0.22 and j["scene_gap"] == 0.45
    assert j["exaggeration"] == 0.5 and j["cfg_weight"] == 0.5


def test_realism_chatterbox_unavailable_without_an_interpreter(monkeypatch, tmp_path):
    monkeypatch.setenv("CHATTERBOX_PYTHON", "")
    assert tc.available() is False and tc.synth("x", str(tmp_path / "v.wav")) is None
    monkeypatch.setenv("CHATTERBOX_PYTHON", str(tmp_path / "nope.exe"))
    assert tc.available() is False


def test_realism_chatterbox_falls_back_to_edge(monkeypatch):
    monkeypatch.setattr(fv, "TTS_PROVIDER", "chatterbox")
    monkeypatch.setenv("CHATTERBOX_PYTHON", "")
    seen = {}

    def _edge(text, voice, rate, out):
        seen["voice"] = voice
        return [(0.0, 0.3, "hi")]
    monkeypatch.setattr(ap.captions, "synth_with_words", _edge)
    monkeypatch.setattr(ap.tts_eleven, "available", lambda: False)
    audio, words = ap.synthesize_voice("hi", {})
    assert audio and words == [(0.0, 0.3, "hi")] and seen["voice"] == fv.VOICE


def test_realism_chatterbox_used_when_installed(monkeypatch):
    monkeypatch.setattr(fv, "TTS_PROVIDER", "chatterbox")
    monkeypatch.setattr(tc, "available", lambda: True)
    monkeypatch.setattr(tc, "synth", lambda text, out: out)
    monkeypatch.setattr(ap.tts_eleven, "available", lambda: False)
    monkeypatch.setattr(ap.captions, "synth_with_words",
                        lambda *a: (_ for _ in ()).throw(AssertionError("edge must not run")))
    audio, words = ap.synthesize_voice("one sentence.", {})
    assert audio.endswith("voice.wav") and words is None


def test_realism_word_factor_follows_the_voice_that_speaks(monkeypatch, tmp_path):
    monkeypatch.delenv("VOICE_WORD_FACTOR", raising=False)
    monkeypatch.setenv("TTS_PROVIDER", "chatterbox")
    monkeypatch.setenv("VOICE", "en-US-EmmaMultilingualNeural")
    monkeypatch.setenv("VOICE_RATE", "+10%")
    monkeypatch.setenv("CHATTERBOX_PYTHON", "")
    assert fv.voice_word_factor() == round(3.64 / 3.21, 3)            # CI: edge speaks
    py = tmp_path / "python.exe"
    py.write_text("")
    monkeypatch.setenv("CHATTERBOX_PYTHON", str(py))
    monkeypatch.setenv("CHATTERBOX_MODEL", "original")
    monkeypatch.setenv("CHATTERBOX_SPEED", "1.0")
    assert fv.voice_word_factor() == round(3.72 / 3.21, 3)


def test_realism_phrase_gap_splits_at_sentence_pauses(tmp_path):
    from factverse import captions
    words = [(0.0, 0.3, "would"), (0.62, 0.9, "Step"), (0.9, 1.2, "two")]   # 0.32 s pause
    old = captions.build_ass(words, str(tmp_path / "a.ass"), max_words=3)
    new = captions.build_ass(words, str(tmp_path / "b.ass"), max_words=3,
                             max_gap=captions.PHRASE_GAP)
    assert Path(old).read_text(encoding="utf-8").count("Dialogue:") == 1
    assert Path(new).read_text(encoding="utf-8").count("Dialogue:") == 2
