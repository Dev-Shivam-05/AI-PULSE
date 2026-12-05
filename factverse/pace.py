"""Shorts narration pace (docs/spec/ai-pulse-v3-shorts-pace.md).

The owner (2026-12-05): Shorts narrate a little too fast, slow them 2%. Long videos and
the live keep their pace. One number, config `shorts_pace` (0.98); 1.0 or a missing /
unusable value means "leave everything as it was".

Two ways to apply it, by where a Short's voice comes from:
  * its own TTS (native concept Short, board Short): synthesize slower - `edge_rate`,
    `kokoro_speed`. Word timings come from that audio, so captions stay in step.
  * cut from a long video (crop / storyboard Shorts): the audio is already spoken, so the
    FINAL pass stretches picture and sound together - `video_filter` goes AFTER the burned
    captions in the same chain, so they move with the words.
"""
from __future__ import annotations

import math
import re
import subprocess
from pathlib import Path

from factverse import config as fv

_RATE_RE = re.compile(r"^\s*([+-]\d{1,3})%\s*$")
# Without the fine encoder timebase the new frame times snap back to the 1/30 s grid and one
# frame in 49 is held twice. With it every frame lands at exactly t / pace (30 -> 29.4 fps).
TIMING = ["-fps_mode", "passthrough", "-enc_time_base:v", "1/90000", "-video_track_timescale", "90000"]


def pace() -> float:
    """The configured pace, or 1.0 when it is missing or unusable."""
    try:
        p = float(fv.setting("shorts_pace", 1.0))
    except (TypeError, ValueError):
        return 1.0
    return p if math.isfinite(p) and 0.5 <= p <= 2.0 else 1.0


def edge_rate(rate: str, p: float) -> str:
    """PURE. edge-tts takes a signed whole percent: "+5%" at 0.98 -> "+3%", "+0%" -> "-2%".
    A rate that is not in that form is returned unchanged."""
    m = _RATE_RE.match(str(rate or ""))
    if p == 1.0 or not m:
        return rate
    return f"{round(((100 + int(m.group(1))) * p) - 100):+d}%"


def kokoro_speed(speed, p: float) -> float:
    """PURE. Kokoro takes a float multiplier."""
    try:
        return round(float(speed) * p, 4)
    except (TypeError, ValueError):
        return p


def video_filter(p: float) -> str:
    """PURE. Stretch the picture by 1/p. Use with TIMING on the output."""
    return f"settb=AVTB,setpts=PTS/{p}"


def audio_filter(p: float) -> str:
    """PURE. Same stretch for the sound, pitch unchanged."""
    return f"atempo={p}"


def retime_args(src: str, dst: str, p: float, encoder: str = "libx264") -> list:
    """PURE. Re-time a FINISHED file (captions already burned). `nvenc` decodes and
    encodes on the GPU (this PC); CI has none, so the default is libx264."""
    ff = fv.FFMPEG or "ffmpeg"
    head = [ff, "-y", "-v", "error"]
    if encoder == "nvenc":
        head += ["-hwaccel", "cuda"]
        codec = ["-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", "19", "-b:v", "0"]
    else:
        codec = ["-c:v", "libx264", "-preset", "fast", "-crf", "20"]
    return head + ["-i", str(src), "-vf", video_filter(p), "-af", audio_filter(p),
                   *TIMING, *codec, "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dst)]


def retime(src: str, dst: str, p: float, encoder: str = "libx264") -> str | None:
    """`dst` on success, None on any failure (fail soft, and say which)."""
    try:
        r = subprocess.run(retime_args(src, dst, p, encoder), capture_output=True, text=True,
                           timeout=600)
        out = Path(dst)
        if r.returncode == 0 and out.exists() and out.stat().st_size > 10000:
            return str(dst)
        print(f"  ↻ re-time failed: {(r.stderr or '')[-200:]}")
    except Exception as e:  # noqa: BLE001 — a pace change must never cost a Short
        print(f"  ↻ re-time failed: {type(e).__name__}")
    return None
