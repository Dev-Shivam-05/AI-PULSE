"""
v3-MAIC.1b sound design (spec ai-pulse-maic.md, section "Realism").

  * make_bed      - the channel's own music bed, synthesised here (no licence, no
                    Content ID risk): a warm pad on Am7-Fmaj7-Cmaj7-G6, a soft plucked
                    arpeggio with a stereo echo, a sub pulse. Rendered as a seamless
                    loop. scripts/make_bed.py writes assets/music/bed/ from it.
  * whoosh        - a short filtered-noise sweep for scene transitions.
  * sfx_track     - one mono-compatible stereo WAV the length of the narration with a
                    whoosh whose peak lands on each transition time.
  * duck_graph    - the audio filtergraph: voice at unity, the bed ducked under the voice
                    (sidechaincompress keyed by the voice), the sfx track on top.

Only numpy is needed (already a CI test dependency). Pure functions return arrays or
strings; the two writers are the only seams that touch the disk.
"""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 84
BED_GAIN = 0.25            # bed gain before ducking (was a flat 0.07 under the voice)
DUCK = {"threshold": 0.03, "ratio": 6, "attack": 15, "release": 380}
WHOOSH_S = 0.55            # length of one whoosh
WHOOSH_PEAK = 0.7          # share of WHOOSH_S where it is loudest
SFX_GAIN = 0.22            # whoosh peak level (linear, ~-13 dBFS) before the mix

# chord tones in semitones above A2 (110 Hz)
_PROG = [(0, 12, 15, 19, 22),     # Am7
         (-4, 8, 12, 15, 19),     # Fmaj7
         (3, 15, 19, 22, 26),     # Cmaj7
         (-2, 10, 14, 17, 21)]    # G6


def _hz(semi: float) -> float:
    return 110.0 * 2 ** (semi / 12)


def _add(buf: np.ndarray, start: int, sig: np.ndarray) -> None:
    """Add `sig` into the circular `buf` at `start` (wraps, so the loop is seamless)."""
    n = len(buf)
    i = start % n
    first = min(len(sig), n - i)
    buf[i:i + first] += sig[:first]
    if first < len(sig):
        _add(buf, 0, sig[first:])


def _pad_note(f: float, dur: float, detune: float, rng) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    sig = np.zeros_like(t)
    for h in range(1, 7):                       # soft saw: harmonics rolled off fast
        ph = rng.uniform(0, 2 * np.pi)
        sig += np.sin(2 * np.pi * f * h * (1 + detune) * t + ph) / h ** 1.8
    att, rel = 0.9, 1.4
    env = np.minimum(1, t / att) * np.minimum(1, np.maximum(0, (dur - t) / rel))
    return sig * env


def _pluck(f: float, rng) -> np.ndarray:
    t = np.arange(int(0.9 * SR)) / SR
    sig = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t + rng.uniform(0, 1))
    return sig * np.exp(-t / 0.22) * np.minimum(1, t / 0.004)


def make_bed(cycles: int = 4, seed: int = 7) -> np.ndarray:
    """Stereo float32 (n, 2) in -1..1, a seamless loop of `cycles` x 8 bars. PURE."""
    rng = np.random.default_rng(seed)
    beat = 60.0 / BPM
    bar = 4 * beat
    chord_len = 2 * bar
    total = int(round(cycles * len(_PROG) * chord_len * SR))
    L, R = np.zeros(total), np.zeros(total)
    for c in range(cycles):
        for k, chord in enumerate(_PROG):
            t0 = (c * len(_PROG) + k) * chord_len
            s0 = int(t0 * SR)
            for semi in chord[1:]:
                f = _hz(semi)
                _add(L, s0, 0.06 * _pad_note(f, chord_len + 1.4, -0.0025, rng))
                _add(R, s0, 0.06 * _pad_note(f, chord_len + 1.4, +0.0025, rng))
            # sub: root, a soft swell on every beat
            tb = np.arange(int(chord_len * SR)) / SR
            sub = np.sin(2 * np.pi * _hz(chord[0] - 12) * tb)
            sub *= 0.5 + 0.5 * np.minimum(1, (tb % beat) / 0.25) * np.exp(-(tb % beat) / 0.6)
            sub *= np.minimum(1, tb / 0.05) * np.minimum(1, (chord_len - tb) / 0.05)
            _add(L, s0, 0.05 * sub)
            _add(R, s0, 0.05 * sub)
            # arpeggio: eighth notes over the chord tones, an octave up, quiet
            tones = [chord[1], chord[2], chord[3], chord[4], chord[3], chord[2]]
            for e in range(16):
                f = _hz(tones[e % len(tones)] + 12)
                p = 0.045 * _pluck(f, rng) * (0.8 + 0.2 * rng.random())
                at = s0 + int(e * beat / 2 * SR)
                pan = 0.5 + 0.25 * np.sin(e / 3.0)
                _add(L, at, p * (1 - pan))
                _add(R, at, p * pan)
                # dotted-eighth echo, crossed over to the other side
                d = int(0.75 * beat * SR)
                _add(L, at + d, 0.35 * p * pan)
                _add(R, at + d, 0.35 * p * (1 - pan))
    st = np.stack([L, R], axis=1)
    peak = float(np.max(np.abs(st))) or 1.0
    return (st / peak * 0.7).astype(np.float32)


def whoosh(seed: int = 3) -> np.ndarray:
    """Stereo float32 (n, 2): band-limited noise whose centre sweeps up as it swells,
    peaking at WHOOSH_PEAK of WHOOSH_S, panned left to right. PURE."""
    rng = np.random.default_rng(seed)
    n = int(WHOOSH_S * SR)
    x = rng.standard_normal(n)
    t = np.arange(n) / n
    # time-varying one-pole low-pass then high-pass: the cutoff rises 400 Hz -> 4 kHz
    fc = 400 * (10 ** (t * 1.0))
    a = np.exp(-2 * np.pi * fc / SR)
    lp = np.zeros(n)
    hp = np.zeros(n)
    y = 0.0
    for i in range(n):
        y = (1 - a[i]) * x[i] + a[i] * y
        lp[i] = y
    z = 0.0
    prev = 0.0
    ah = np.exp(-2 * np.pi * (fc * 0.35) / SR)
    for i in range(n):
        z = ah[i] * (z + lp[i] - prev)
        prev = lp[i]
        hp[i] = z
    rise = np.clip(t / WHOOSH_PEAK, 0, 1) ** 2.2
    fall = np.clip((1 - t) / (1 - WHOOSH_PEAK), 0, 1) ** 1.5
    env = np.minimum(rise, fall)
    sig = hp * env
    sig = sig / (np.max(np.abs(sig)) or 1.0)
    pan = np.clip(t, 0.15, 0.85)
    return np.stack([sig * (1 - pan), sig * pan], axis=1).astype(np.float32)


def sfx_times(boundaries: list, total: float, min_gap: float = 2.0) -> list[float]:
    """Transition times that get a whoosh: inside (WHOOSH_S, total - WHOOSH_S) and at
    least `min_gap` apart (a burst of short scenes would otherwise whoosh like a
    machine gun). PURE."""
    out = []
    for b in sorted(float(x) for x in boundaries or []):
        if b <= WHOOSH_S or b >= total - WHOOSH_S:
            continue
        if out and b - out[-1] < min_gap:
            continue
        out.append(round(b, 3))
    return out


def sfx_array(times: list, total: float) -> np.ndarray:
    """Stereo float32 (n, 2) of length `total` with a whoosh peaking at each time. PURE."""
    buf = np.zeros((int(round(total * SR)) + 1, 2), dtype=np.float32)
    w = whoosh() * SFX_GAIN
    lead = int(WHOOSH_S * WHOOSH_PEAK * SR)
    for t in times:
        s = int(round(t * SR)) - lead
        if s < 0:
            continue
        e = min(len(buf), s + len(w))
        buf[s:e] += w[:e - s]
    return buf


def write_wav(path: str, st: np.ndarray, sr: int = SR) -> str:
    pcm = (np.clip(st, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(pcm.shape[1] if pcm.ndim == 2 else 1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return str(path)


def sfx_track(boundaries: list, total: float, out_wav: str) -> str | None:
    """Write the whoosh track; None when there is nothing to place or on failure."""
    try:
        times = sfx_times(boundaries, total)
        if not times:
            return None
        Path(out_wav).parent.mkdir(parents=True, exist_ok=True)
        return write_wav(out_wav, sfx_array(times, total))
    except Exception as e:  # noqa: BLE001 - fail soft: no whooshes
        print(f"   ⚠️ sfx track failed: {e}")
        return None


def duck_graph(voice: str, bed: str | None, sfx: str | None, adur: float,
               fade_in: float = 1.0, fade_out: float = 2.0) -> str:
    """Audio filtergraph ending in [a]. `voice`, `bed`, `sfx` are input labels like
    "1:a" (bed/sfx may be None). The voice stays at unity (normalize=0, see mux_args).
    PURE."""
    parts = [f"[{voice}]aformat=fltp:44100:stereo,volume=1.0[voice]"]
    mix = ["[voice]"]
    if bed:
        out_at = max(0.0, float(adur) - fade_out)
        parts[0] = f"[{voice}]aformat=fltp:44100:stereo,volume=1.0,asplit=2[voice][key]"
        parts.append(f"[{bed}]aloop=loop=-1:size=2e+09,atrim=0:{adur},"
                     f"aformat=fltp:44100:stereo,volume={BED_GAIN},"
                     f"afade=t=in:st=0:d={fade_in},afade=t=out:st={out_at:.3f}:d={fade_out}[bedraw]")
        parts.append("[bedraw][key]sidechaincompress="
                     f"threshold={DUCK['threshold']}:ratio={DUCK['ratio']}:"
                     f"attack={DUCK['attack']}:release={DUCK['release']}[music]")
        mix.append("[music]")
    if sfx:
        parts.append(f"[{sfx}]aformat=fltp:44100:stereo,atrim=0:{adur}[sfx]")
        mix.append("[sfx]")
    if len(mix) == 1:
        parts[0] = parts[0].replace("[voice]", "[a]")
        return ";".join(parts)
    parts.append("".join(mix) + f"amix=inputs={len(mix)}:duration=first:normalize=0[a]")
    return ";".join(parts)
