"""
Voice shoot-out for the human-voice default (spec ai-pulse-maic.md, section "Voice").

Speaks ONE fixed passage with each candidate voice and measures what can be measured
without ears:
  * words per second      - the "a bit faster" target (owner: faster than today)
  * clarity at speed      - word error rate of local whisper on the voice's own audio
  * pitch movement        - std of F0 in semitones; a flat read (< ~2 st) is the
                            "robotic" quality the owner hears in today's voices
  * pause share           - share of the file that is silence (breath / phrasing)

Run:  py -3 scripts/voice_compare.py   ->  output/voice_compare/<id>.mp3 + report.json

Nothing here is used by the daily run; the pick is written to config.json by hand.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factverse import captions                     # noqa: E402
from factverse import config as fv                 # noqa: E402

OUT = fv.OUTPUT / "voice_compare"

PASSAGE = ("Here is a trick most people miss. When a chatbot gives you a vague answer, "
           "do not ask it again. Ask it to list the three things it is least sure about. "
           "Suddenly you can see exactly where it is guessing, and you fix only that part. "
           "It takes ten seconds, and it works in ChatGPT, Gemini and Claude.")

# id -> (engine, voice, rate). Rates follow the brief: +8..+15 %.
CANDIDATES = {
    "baseline_guy":        ("edge", "en-US-GuyNeural", "+5%"),
    "neerja_expressive":   ("edge", "en-IN-NeerjaExpressiveNeural", "+10%"),
    "ava_multilingual":    ("edge", "en-US-AvaMultilingualNeural", "+10%"),
    "andrew_multilingual": ("edge", "en-US-AndrewMultilingualNeural", "+10%"),
    "emma_multilingual":   ("edge", "en-US-EmmaMultilingualNeural", "+10%"),
    "kokoro_af_heart":     ("kokoro", "af_heart", "1.10"),
    "kokoro_af_heart_1.0": ("kokoro", "af_heart", "1.0"),   # the configured speed (voice_speed)
}


def _wav16(src: str) -> str:
    dst = str(Path(src).with_suffix(".16k.wav"))
    subprocess.run([fv.FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-i", src,
                    "-ac", "1", "-ar", "16000", dst], check=True)
    return dst


def _samples(wav16: str) -> np.ndarray:
    with wave.open(wav16) as w:
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def pitch_track(x: np.ndarray, sr: int = 16000, frame: float = 0.04) -> list[float]:
    """Plain autocorrelation F0 per 40 ms frame, voiced frames only (75-400 Hz)."""
    n = int(sr * frame)
    lo, hi = int(sr / 400), int(sr / 75)
    out = []
    for i in range(0, len(x) - n, n):
        f = x[i:i + n] - np.mean(x[i:i + n])
        if np.sqrt(np.mean(f * f)) < 0.02:          # silence / unvoiced
            continue
        ac = np.correlate(f, f, mode="full")[n - 1:]
        if ac[0] <= 0:
            continue
        seg = ac[lo:hi]
        k = int(np.argmax(seg)) + lo
        if ac[k] / ac[0] > 0.45:                     # clearly periodic -> voiced
            out.append(sr / k)
    return out


def semitone_std(f0: list[float]) -> float:
    if len(f0) < 10:
        return 0.0
    st = 12 * np.log2(np.array(f0) / np.median(f0))
    st = st[np.abs(st) < 12]                         # drop octave errors
    return round(float(np.std(st)), 2)


def silence_share(x: np.ndarray, sr: int = 16000) -> float:
    n = int(sr * 0.02)
    frames = [x[i:i + n] for i in range(0, len(x) - n, n)]
    quiet = sum(1 for f in frames if np.sqrt(np.mean(f * f)) < 0.01)
    return round(quiet / max(1, len(frames)), 3)


def _norm(t: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]", " ", t.lower()).split()


def wer(ref: str, hyp: str) -> float:
    r, h = _norm(ref), _norm(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return round(d[len(h)] / max(1, len(r)), 3)


_WM = None


def _transcribe(x: np.ndarray) -> str:
    """Whisper on the raw 16 kHz samples: this PC's PyAV is older than faster-whisper's
    file decoder expects (`metadata_errors`), and an array skips the decoder."""
    global _WM
    if _WM is None:
        from faster_whisper import WhisperModel
        _WM = WhisperModel("base", device="cpu", compute_type="int8")
    segs, _ = _WM.transcribe(x, beam_size=1)
    return " ".join(s.text for s in segs)


def speak(cid: str, engine: str, voice: str, rate: str) -> str | None:
    OUT.mkdir(parents=True, exist_ok=True)
    if engine == "edge":
        out = str(OUT / f"{cid}.mp3")
        return out if captions.synth_with_words(PASSAGE, voice, rate, out) else None
    from factverse import tts_kokoro
    if not tts_kokoro.available():
        return None
    out = str(OUT / f"{cid}.wav")
    return tts_kokoro.synth(PASSAGE, out, voice=voice, speed=float(rate))


def main() -> int:
    rows = {}
    n_words = len(_norm(PASSAGE))
    for cid, (engine, voice, rate) in CANDIDATES.items():
        try:
            ext = ".wav" if engine == "kokoro" else ".mp3"
            have = OUT / f"{cid}{ext}"
            path = str(have) if have.exists() and "--fresh" not in sys.argv else speak(cid, engine, voice, rate)
        except Exception as e:  # noqa: BLE001
            print(f"  {cid}: failed {type(e).__name__}: {e}")
            path = None
        if not path:
            rows[cid] = {"engine": engine, "voice": voice, "rate": rate, "ok": False}
            continue
        w16 = _wav16(path)
        x = _samples(w16)
        dur = len(x) / 16000
        hyp = _transcribe(x)
        rows[cid] = {"engine": engine, "voice": voice, "rate": rate, "ok": True, "file": path,
                     "seconds": round(dur, 2), "words_per_s": round(n_words / dur, 2),
                     "wer": wer(PASSAGE, hyp), "pitch_std_st": semitone_std(pitch_track(x)),
                     "silence_share": silence_share(x)}
        Path(w16).unlink(missing_ok=True)
        print(cid, json.dumps(rows[cid]))
    (OUT / "report.json").write_text(json.dumps({"passage": PASSAGE, "voices": rows}, indent=2),
                                     encoding="utf-8")
    print("report:", OUT / "report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
