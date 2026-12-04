"""Procedural sound (spec v3-CL.3 §6): an original ambient bed and sparse cues, generated
with numpy, so there is no third-party audio and no cost. Loudness: voice -16 LUFS-I, bed
-30 (inside -32..-28), master -14 +-1, true peak <= -1.5 dBTP, 48 kHz.

`amix` must run with normalize=0 (CLAUDE.md trap: the default halves the voice).
"""
from __future__ import annotations

import math

SR = 48000
VOICE_LUFS, BED_LUFS, MASTER_LUFS, TRUE_PEAK = -16.0, -30.0, -14.0, -1.5
CUE_PEAK_DBFS = -20.0

_KEYWORDS = (("rustle", ("rustle", "papyrus", "paper", "page", "scroll")),
             ("tick", ("tick",)),
             ("swell", ("swell", "rise")),
             ("pulse", ("pulse", "thump", "boom", "impact")))


def cue_kind(text: str | None) -> str | None:
    """Map a script's free-text sound note to a cue we can synthesise, or None (bed only). PURE.
    Ambience notes ('harbour ambience', 'wind') return None: the bed already carries them."""
    t = str(text or "").lower()
    for kind, words in _KEYWORDS:
        if any(w in t for w in words):
            return kind
    return None


def _np():
    import numpy as np
    return np


def bed(seconds: float, seed: int = 7, base_hz: float = 55.0):
    """Warm low drone: filtered brown noise + two detuned sines with a slow swell."""
    np = _np()
    n = int(seconds * SR)
    rng = np.random.default_rng(seed)
    brown = np.cumsum(rng.standard_normal(n)).astype(np.float64)
    brown -= np.convolve(brown, np.ones(4801) / 4801, mode="same")   # remove the DC wander
    brown /= (np.abs(brown).max() or 1)
    t = np.arange(n) / SR
    lfo = 0.6 + 0.4 * np.sin(2 * math.pi * t / 23.0)
    tone = (np.sin(2 * math.pi * base_hz * t) + 0.6 * np.sin(2 * math.pi * base_hz * 1.5 * 1.003 * t)
            + 0.25 * np.sin(2 * math.pi * base_hz * 2.01 * t))
    sig = 0.55 * brown + 0.25 * tone * lfo
    fade = np.minimum(1, np.minimum(t / 2.0, (seconds - t) / 2.0).clip(0))
    return (sig * fade).astype(np.float32)


def cue(kind: str, seed: int = 0):
    np = _np()
    rng = np.random.default_rng(seed)
    if kind == "tick":
        n = int(0.09 * SR)
        t = np.arange(n) / SR
        s = np.sin(2 * math.pi * 1150 * t) * np.exp(-t * 55) + 0.3 * np.sin(2 * math.pi * 2300 * t) * np.exp(-t * 90)
    elif kind == "rustle":
        n = int(0.8 * SR)
        t = np.arange(n) / SR
        noise = rng.standard_normal(n)
        hp = noise - np.convolve(noise, np.ones(9) / 9, mode="same")            # crude high-pass
        crackle = (rng.random(n) < 0.004).astype(float) * rng.uniform(0.5, 1, n)
        env = np.sin(math.pi * t / 0.8) ** 1.5 * (0.6 + 0.4 * np.abs(np.sin(2 * math.pi * 7 * t)))
        s = (0.5 * hp + np.convolve(crackle, np.ones(40) / 8, mode="same")) * env
    elif kind == "swell":
        n = int(2.6 * SR)
        t = np.arange(n) / SR
        env = (t / 2.6) ** 2 * np.exp(-(t - 2.2).clip(0) * 6)
        s = (np.sin(2 * math.pi * 49 * t) + 0.5 * np.sin(2 * math.pi * 73.5 * t)) * env
    else:  # pulse
        n = int(1.0 * SR)
        t = np.arange(n) / SR
        s = np.sin(2 * math.pi * (60 - 20 * t) * t) * np.exp(-t * 5)
    s = s / (np.abs(s).max() or 1) * 10 ** (CUE_PEAK_DBFS / 20)
    return s.astype(np.float32)


def place(cues: list[tuple[float, str]], seconds: float):
    """One fx track with each (second, kind) cue placed. PURE apart from numpy."""
    np = _np()
    out = np.zeros(int(seconds * SR) + SR, dtype=np.float32)
    for i, (at, kind) in enumerate(cues):
        c = cue(kind, seed=i)
        a = int(max(at, 0) * SR)
        b = min(len(out), a + len(c))
        out[a:b] += c[: b - a]
    return out[: int(seconds * SR)]


def write_wav(path, samples) -> str:
    import soundfile as sf
    sf.write(str(path), samples, SR, subtype="PCM_16")
    return str(path)


def mix_args(voice: str, bed_wav: str, fx_wav: str, out: str) -> list[str]:
    """ffmpeg args: each stem normalised to its target, summed WITHOUT amix's 1/N scaling,
    then the master normalised to -14 LUFS / -1.5 dBTP at 48 kHz. PURE."""
    fc = (f"[0:a]aresample={SR},loudnorm=I={VOICE_LUFS}:TP={TRUE_PEAK}:LRA=11[v];"
          f"[1:a]aresample={SR},loudnorm=I={BED_LUFS}:TP=-6:LRA=7[b];"
          f"[2:a]aresample={SR}[f];"
          f"[v][b][f]amix=inputs=3:duration=first:normalize=0,"
          f"loudnorm=I={MASTER_LUFS}:TP={TRUE_PEAK}:LRA=11,aresample={SR}[m]")
    return ["ffmpeg", "-y", "-i", voice, "-i", bed_wav, "-i", fx_wav, "-filter_complex", fc,
            "-map", "[m]", "-c:a", "pcm_s16le", out]


def parse_loudnorm(stderr: str) -> dict | None:
    """The JSON block loudnorm prints with print_format=json, or None. PURE."""
    import json
    import re
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr or "")
    if not m:
        return None
    try:
        return json.loads(m[-1])
    except ValueError:
        return None


def master_pass2_args(src: str, out: str, measured: dict) -> list[str]:
    """Second loudnorm pass in linear mode from the first pass's measurement: one-pass dynamic
    loudnorm landed at -15.1 LUFS / -1.3 dBTP on the 2026-12-04 prototype (spec: -14 +-1,
    <= -1.5 dBTP). PURE."""
    m = measured
    f = (f"loudnorm=I={MASTER_LUFS}:TP={TRUE_PEAK - 0.3}:LRA=11:linear=true:"
         f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
         f"measured_thresh={m['input_thresh']}:offset={m['target_offset']},"
         f"alimiter=limit={10 ** ((TRUE_PEAK - 0.3) / 20):.4f}:level=disabled,aresample={SR}")
    return ["ffmpeg", "-y", "-v", "error", "-i", src, "-af", f, "-c:a", "pcm_s16le", out]


def master_two_pass(src: str, out: str) -> bool:
    """Measure, then normalise linearly. Fail soft: False keeps the one-pass master."""
    import subprocess
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-af",
                        f"loudnorm=I={MASTER_LUFS}:TP={TRUE_PEAK}:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = parse_loudnorm(r.stderr)
    if not m:
        return False
    return subprocess.run(master_pass2_args(src, out, m)).returncode == 0
