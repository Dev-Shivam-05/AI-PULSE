"""Shorts narration pace (docs/spec/ai-pulse-v3-shorts-pace.md). No ffmpeg, no network:
the commands are built by pure functions and asserted on."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from factverse import pace  # noqa: E402


def test_config_ships_the_owners_number():
    assert json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["shorts_pace"] == 0.98


@pytest.mark.parametrize("value,want", [("0.98", 0.98), ("1", 1.0), ("", 1.0), ("fast", 1.0),
                                        ("nan", 1.0), ("0", 1.0), ("9", 1.0)])
def test_pace_reads_the_setting_and_refuses_junk(monkeypatch, value, want):
    monkeypatch.setenv("SHORTS_PACE", value)
    assert pace.pace() == want


def test_tts_rate_is_two_percent_slower():
    assert pace.edge_rate("+5%", 0.98) == "+3%"
    assert pace.edge_rate("+0%", 0.98) == "-2%"
    assert pace.edge_rate("+5%", 1.0) == "+5%"
    assert pace.edge_rate("fast", 0.98) == "fast"
    assert pace.kokoro_speed(1.0, 0.98) == 0.98
    assert pace.kokoro_speed("1.0", 0.98) == 0.98


def test_retime_stretches_both_streams_and_can_use_the_gpu():
    args = pace.retime_args("a.mp4", "b.mp4", 0.98, encoder="nvenc")
    assert args[args.index("-vf") + 1] == "settb=AVTB,setpts=PTS/0.98"
    assert args[args.index("-af") + 1] == "atempo=0.98"
    assert args[args.index("-hwaccel") + 1] == "cuda" and "h264_nvenc" in args
    assert args[args.index("-enc_time_base:v") + 1] == "1/90000"      # even 29.4 fps
    assert "libx264" in pace.retime_args("a.mp4", "b.mp4", 0.98)


def test_cut_shorts_stretch_after_the_captions_are_burned():
    from factverse import shorts
    args = shorts.caption_args("raw.mp4", "x.ass", "out.mp4", 0.98)
    assert args[args.index("-vf") + 1] == "ass=x.ass,settb=AVTB,setpts=PTS/0.98"
    assert args[args.index("-af") + 1] == "atempo=0.98"
    assert "copy" not in args and "-enc_time_base:v" in args


def test_pace_one_leaves_the_caption_pass_as_it_was():
    from factverse import shorts
    args = shorts.caption_args("raw.mp4", "x.ass", "out.mp4")
    assert args[args.index("-vf") + 1] == "ass=x.ass"
    assert args[args.index("-c:a") + 1] == "copy" and "-af" not in args


def test_native_short_synthesizes_slower(monkeypatch):
    from factverse import native_short as ns
    from factverse import tts_kokoro
    seen = {}
    monkeypatch.setenv("SHORTS_PACE", "0.98")
    monkeypatch.setattr(ns.fv, "TTS_PROVIDER", "edge", raising=False)
    monkeypatch.setattr(ns.fv, "RATE", "+5%")
    monkeypatch.setattr(ns.cap, "synth_with_words",
                        lambda t, v, rate, out: seen.update(rate=rate) or [(0, 1, "a")])
    ns.voice("hello")
    assert seen["rate"] == "+3%"
    monkeypatch.setattr(ns.fv, "TTS_PROVIDER", "kokoro", raising=False)
    monkeypatch.setattr(ns.fv, "VOICE_SPEED", 1.0)
    monkeypatch.setattr(tts_kokoro, "available", lambda: True)
    monkeypatch.setattr(tts_kokoro, "synth",
                        lambda t, out, voice=None, speed=None: seen.update(speed=speed) or out)
    ns.voice("hello")
    assert seen["speed"] == 0.98


def test_a_failed_slow_pass_still_ships_a_captioned_short(monkeypatch, tmp_path):
    from factverse import shorts
    calls = []

    class Done:
        stderr = "boom"

        def __init__(self, rc):
            self.returncode = rc

    def run(cmd, **kw):
        vf = cmd[cmd.index("-vf") + 1]
        calls.append(vf)
        if "setpts" in vf:
            return Done(1)
        out = Path(cmd[-1])
        (out if out.is_absolute() else Path(kw["cwd"]) / out).write_bytes(b"0" * 20000)
        return Done(0)

    monkeypatch.setenv("SHORTS_PACE", "0.98")
    monkeypatch.setattr(shorts.fv, "TEMP", tmp_path)
    monkeypatch.setattr(shorts.fv, "SHORTS", tmp_path)
    monkeypatch.setattr(shorts.subprocess, "run", run)
    monkeypatch.setattr(shorts, "_ensure_font", lambda: tmp_path)
    monkeypatch.setattr(shorts, "_wrap_hook", lambda hook, font: ([hook], 60))
    monkeypatch.setattr(shorts.eng, "dur", lambda p: 100.0)
    monkeypatch.setattr(shorts.eng, "find_best_moments",
                        lambda s: [{"scene_num": 1, "hook_text": "A hook"}])
    out = shorts.make_shorts("long.mp4", {"scenes": [{}, {}]}, [(1.0, 1.5, "word")],
                             max_count=1, storyboard=False)
    assert len(out) == 1
    assert "setpts" in calls[1] and calls[2].startswith("ass=") and "setpts" not in calls[2]

