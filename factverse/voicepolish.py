"""
Voice polish (spec docs/spec/ai-pulse-quality-v3.md, "Voice").

One ffmpeg pass over the narration, whichever provider spoke it, under `quality_v3`:
a light FFT denoise, rumble high-pass, a small cut in the boxy low-mids, a small presence lift,
a room-tone floor so sentence gaps are not digital silence, and loudness to -16 LUFS.
There is no de-esser and no compressor: in a UTMOS ablation (2026-12-05) each of them LOWERED
the predicted MOS of both voices (Chatterbox 4.44 -> 4.30 with both, Edge Emma 4.43 -> 4.15),
and the TTS voices are already level, so compression only flattened them. Timing is untouched (no tempo, no trim), so word timings and
scene durations measured on the raw voice stay valid.

Fail soft: polish() returns the new path or None; the caller keeps the raw voice.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from factverse import config as fv

# ------------------------------------------------------------------ locked values (spec "Voice")
HIGHPASS_HZ = 70
# light FFT denoise first: compression + loudness raise a model's own hiss (Chatterbox's
# floor went from -54 to -48 dBFS without it, measured 2026-12-05)
DENOISE = "afftdn=nr=12:nf=-50:tn=1"
MUD_HZ, MUD_GAIN_DB = 250, -2.0
PRESENCE_HZ, PRESENCE_GAIN_DB = 2500, 1.5   # below the 5-9 kHz sibilance band
ROOM_TONE_AMP = 0.0008            # pink noise, low-passed: a floor about 60 dB under the voice
ROOM_TONE_LP_HZ = 3000
TARGET_LUFS, TARGET_TP, TARGET_LRA = -16.0, -1.5, 11
SAMPLE_RATE = 44100


def chain() -> str:
    """The voice's filter chain (before the room tone is mixed in). PURE."""
    return (f"{DENOISE},highpass=f={HIGHPASS_HZ},"
            f"equalizer=f={MUD_HZ}:t=q:w=1.0:g={MUD_GAIN_DB},"
            f"equalizer=f={PRESENCE_HZ}:t=q:w=1.2:g={PRESENCE_GAIN_DB}")


def polish_args(inp: str, out: str, seconds: float, gain_db: float | None = None) -> list[str]:
    """ffmpeg args for one polish pass. PURE (tests assert on them).

    gain_db None = the MEASURE pass (chain + room tone, measured by ebur128, written to a
    null sink). With gain_db = the RENDER pass: the same graph, one linear gain to
    TARGET_LUFS and a true-peak limiter. A linear gain keeps the noise floor where the
    chain left it; single-pass loudnorm (dynamic mode) lifted Chatterbox's gaps 6 dB."""
    graph = (f"[0:a]aformat=sample_fmts=fltp:sample_rates={SAMPLE_RATE}:channel_layouts=mono,"
             f"{chain()}[v];"
             f"anoisesrc=color=pink:amplitude={ROOM_TONE_AMP}:sample_rate={SAMPLE_RATE}:"
             f"duration={seconds:.3f},lowpass=f={ROOM_TONE_LP_HZ},"
             f"aformat=sample_fmts=fltp:channel_layouts=mono[room];"
             f"[v][room]amix=inputs=2:duration=first:normalize=0")
    ff = [fv.FFMPEG or "ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(inp)]
    if gain_db is None:
        return ff + ["-filter_complex", graph + ",ebur128=framelog=quiet[a]", "-map", "[a]", "-f", "null", "-"]
    tp_lin = 10 ** ((TARGET_TP - 0.5) / 20)   # sample-peak limiter, 0.5 dB under the true-peak target
    graph += (f",volume={gain_db:.2f}dB,alimiter=limit={tp_lin:.4f}:attack=5:release=50:level=disabled,"
              f"aresample={SAMPLE_RATE}[a]")
    return ff + ["-loglevel", "error", "-filter_complex", graph, "-map", "[a]", "-c:a", "pcm_s16le", str(out)]


def measured_lufs(stderr: str) -> float | None:
    """Integrated loudness from ebur128's summary. PURE."""
    import re
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", stderr or "")
    return float(m[-1]) if m else None


def _seconds(path: str) -> float:
    try:
        r = subprocess.run([fv.FFPROBE or "ffprobe", "-v", "error", "-show_entries", "format=duration",
                            "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except Exception:  # noqa: BLE001
        return 0.0


def polish(path: str, out: str | None = None) -> str | None:
    """Polish a narration file. Returns the polished WAV, or None (keep the raw voice)."""
    try:
        secs = _seconds(path)
        if secs <= 0:
            return None
        out = out or str(Path(path).with_name(Path(path).stem + "_polished.wav"))
        m = subprocess.run(polish_args(path, out, secs), capture_output=True, text=True, timeout=600)
        lufs = measured_lufs(m.stderr)
        if lufs is None or lufs < -70:
            print("   ⚠️ voice polish: loudness not measured")
            return None
        r = subprocess.run(polish_args(path, out, secs, TARGET_LUFS - lufs), capture_output=True,
                           text=True, timeout=600)
        if r.returncode != 0 or not Path(out).exists():
            print(f"   ⚠️ voice polish failed: {(r.stderr or '')[-160:]}")
            return None
        if abs(_seconds(out) - secs) > 0.1:      # timing must not move (word timings)
            print("   ⚠️ voice polish changed the length — raw voice kept")
            return None
        print(f"   🎚️ voice polished (denoise, EQ, room tone, {TARGET_LUFS:.0f} LUFS)")
        return out
    except Exception as e:  # noqa: BLE001
        print(f"   ⚠️ voice polish skipped: {str(e)[:120]}")
        return None
