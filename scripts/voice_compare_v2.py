"""
Voice shoot-out v2 (MAIC.1b, "more realistic"). Runs in a SEPARATE venv that has torch
(chatterbox-tts, faster-whisper, edge-tts); the daily run never imports this file.

Stages, ONE model in memory at a time (the PC is short of RAM):
  gen-edge     edge-tts baselines                         (no model)
  gen-kokoro   Kokoro v1 best voices (kokoro-onnx)        (82M, onnx)
  gen-cb       Chatterbox (original, 0.5B) on CPU         (torch)
  gen-turbo    Chatterbox Turbo (350M) on CPU             (torch)
  score        UTMOS22 MOS + whisper WER + pitch + pauses  (torch, whisper)

Proxies (nobody can listen here):
  utmos        predicted MOS 1-5 (UTMOS22 strong, VoiceMOS 2022 winner)
  wer          whisper-small word error rate on the passage (tech words)
  tech_ok      how many of ChatGPT / Gemini / API / Claude whisper heard right (of 4)
  pitch_st     std of F0 in semitones (flat read < ~2.5)
  pause_share  share of 20 ms frames that are silence (phrasing / breaths)
  rtf          seconds of compute per second of audio on this PC's CPU

Usage:  <venv python> scripts/voice_compare_v2.py gen-edge|gen-kokoro|gen-cb|gen-turbo|score
Output: output/voice_compare_v2/<id>.wav + report.json
"""
from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output" / "voice_compare_v2"
TIMES = OUT / "gen_times.json"

# One passage, written like a real AI Pulse script: tech words, a number, a question,
# a list, a contrast. About 30 s at the target pace.
PASSAGE = ("Here is a trick most people miss. When ChatGPT gives you a vague answer, do not "
           "just ask again. Ask it to list the three things it is least sure about. Suddenly, "
           "you can see exactly where it is guessing. And you fix only that part. "
           "It takes about ten seconds. It works in Gemini and Claude too, and if you use the "
           "API, you can put the same line in your system prompt. Try it on your next answer, "
           "and watch how much faster you get to the truth.")
TECH = ["chatgpt", "gemini", "api", "claude"]

# Kokoro v1.0's own voice grades (VOICES.md): af_heart A, af_bella A-, the rest lower.
KOKORO = {"kokoro_af_heart": ("af_heart", 1.12), "kokoro_af_bella": ("af_bella", 1.12),
          "kokoro_am_michael": ("am_michael", 1.12), "kokoro_bf_emma": ("bf_emma", 1.12)}
EDGE = {"edge_emma_+10": ("en-US-EmmaMultilingualNeural", "+10%"),
        "edge_andrew_+10": ("en-US-AndrewMultilingualNeural", "+10%"),
        "edge_ava_+10": ("en-US-AvaMultilingualNeural", "+10%")}


def _log_time(cid: str, seconds: float) -> None:
    t = json.loads(TIMES.read_text()) if TIMES.exists() else {}
    t[cid] = round(seconds, 2)
    TIMES.write_text(json.dumps(t, indent=2))


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def gen_edge() -> None:
    import edge_tts

    async def run(voice, rate, out):
        await edge_tts.Communicate(PASSAGE, voice, rate=rate).save(out)

    for cid, (voice, rate) in EDGE.items():
        mp3 = OUT / f"{cid}.mp3"
        t0 = time.time()
        asyncio.run(run(voice, rate, str(mp3)))
        _log_time(cid, time.time() - t0)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "24000",
                        "-ac", "1", str(OUT / f"{cid}.wav")], check=True)
        mp3.unlink()
        print(cid, "ok")


def gen_kokoro(model_dir: str) -> None:
    import soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro(str(Path(model_dir) / "kokoro-v1.0.onnx"), str(Path(model_dir) / "voices-v1.0.bin"))
    for cid, (voice, speed) in KOKORO.items():
        t0 = time.time()
        a, sr = k.create(PASSAGE, voice=voice, speed=speed, lang="en-us")
        _log_time(cid, time.time() - t0)
        sf.write(str(OUT / f"{cid}.wav"), a, sr)
        print(cid, "ok", sr)


def _cb_join(chunks: list, sr: int, gap: float = 0.16) -> np.ndarray:
    """Sentences are generated one by one (Chatterbox drifts on long inputs); a short
    breath-length pause between them is where a speaker would breathe."""
    sil = np.zeros(int(sr * gap), dtype=np.float32)
    out = []
    for c in chunks:
        out += [c, sil]
    return np.concatenate(out[:-1])


def gen_cb(turbo: bool, variants: dict) -> None:
    import torch
    import soundfile as sf
    torch.set_num_threads(max(1, (__import__("os").cpu_count() or 4)))
    if turbo:
        from chatterbox.tts_turbo import ChatterboxTurboTTS as M
    else:
        from chatterbox.tts import ChatterboxTTS as M
    model = M.from_pretrained(device="cpu")
    for cid, kw in variants.items():
        t0 = time.time()
        chunks = []
        for s in _sentences(PASSAGE):
            with torch.inference_mode():
                w = model.generate(s, **kw)
            chunks.append(w.squeeze(0).cpu().numpy().astype(np.float32))
        a = _cb_join(chunks, model.sr)
        _log_time(cid, time.time() - t0)
        sf.write(str(OUT / f"{cid}.wav"), a, model.sr)
        print(cid, "ok", round(len(a) / model.sr, 1), "s audio in", round(time.time() - t0, 1), "s")


# ------------------------------------------------------------------ scoring
def _load16(path: Path) -> np.ndarray:
    dst = path.with_suffix(".16k.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-ac", "1",
                    "-ar", "16000", str(dst)], check=True)
    with wave.open(str(dst)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    dst.unlink()
    return x


def pitch_track(x, sr=16000, frame=0.04):
    n = int(sr * frame)
    lo, hi = int(sr / 400), int(sr / 75)
    out = []
    for i in range(0, len(x) - n, n):
        f = x[i:i + n] - np.mean(x[i:i + n])
        if np.sqrt(np.mean(f * f)) < 0.02:
            continue
        ac = np.correlate(f, f, mode="full")[n - 1:]
        if ac[0] <= 0:
            continue
        k = int(np.argmax(ac[lo:hi])) + lo
        if ac[k] / ac[0] > 0.45:
            out.append(sr / k)
    return out


def semitone_std(f0):
    if len(f0) < 10:
        return 0.0
    st = 12 * np.log2(np.array(f0) / np.median(f0))
    st = st[np.abs(st) < 12]
    return round(float(np.std(st)), 2)


def pause_share(x, sr=16000):
    n = int(sr * 0.02)
    peak = np.max(np.abs(x)) or 1.0
    fr = [x[i:i + n] for i in range(0, len(x) - n, n)]
    return round(sum(1 for f in fr if np.sqrt(np.mean(f * f)) < 0.01 * peak / 0.5) / max(1, len(fr)), 3)


def energy_var(x, sr=16000):
    """std of the voiced frames' RMS in dB: a monotone read has a flat envelope."""
    n = int(sr * 0.05)
    db = [20 * np.log10(np.sqrt(np.mean(x[i:i + n] ** 2)) + 1e-9) for i in range(0, len(x) - n, n)]
    db = np.array([d for d in db if d > -40])
    return round(float(np.std(db)), 2) if len(db) else 0.0


def _norm(t):
    t = t.lower().replace("chat gpt", "chatgpt").replace("a p i", "api").replace("a.p.i.", "api")
    return re.sub(r"[^a-z0-9 ]", " ", t).split()


def wer(ref, hyp):
    r, h = _norm(ref), _norm(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return round(d[len(h)] / max(1, len(r)), 3)


def score() -> None:
    import torch
    from faster_whisper import WhisperModel
    times = json.loads(TIMES.read_text()) if TIMES.exists() else {}
    wavs = sorted(p for p in OUT.glob("*.wav") if not p.name.endswith(".16k.wav"))
    xs = {p.stem: _load16(p) for p in wavs}
    asr = WhisperModel("small", device="cpu", compute_type="int8")
    hyps = {k: " ".join(s.text for s in asr.transcribe(x, beam_size=5, language="en")[0])
            for k, x in xs.items()}
    del asr
    utmos = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)
    n_words = len(_norm(PASSAGE))
    rows = {}
    for k, x in xs.items():
        with torch.inference_mode():
            mos = float(utmos(torch.from_numpy(x).unsqueeze(0), 16000).item())
        dur = len(x) / 16000
        heard = _norm(hyps[k])
        rows[k] = {"utmos": round(mos, 3), "wer": wer(PASSAGE, hyps[k]),
                   "tech_ok": sum(1 for t in TECH if t in heard), "seconds": round(dur, 2),
                   "words_per_s": round(n_words / dur, 2),
                   "pitch_st": semitone_std(pitch_track(x)), "energy_db_std": energy_var(x),
                   "pause_share": pause_share(x),
                   "rtf": round(times[k] / dur, 2) if k in times else None,
                   "heard": hyps[k].strip()}
        print(k, json.dumps({a: b for a, b in rows[k].items() if a != "heard"}))
    (OUT / "report.json").write_text(json.dumps({"passage": PASSAGE, "voices": rows}, indent=2),
                                     encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    stage = sys.argv[1] if len(sys.argv) > 1 else ""
    if stage == "gen-edge":
        gen_edge()
    elif stage == "gen-kokoro":
        gen_kokoro(sys.argv[2])
    elif stage == "gen-cb":
        gen_cb(False, {
            "cb_default": {"exaggeration": 0.5, "cfg_weight": 0.5},
            "cb_lively": {"exaggeration": 0.65, "cfg_weight": 0.35},
        })
    elif stage == "gen-turbo":
        gen_cb(True, {"turbo_default": {}})
    elif stage == "score":
        score()
    else:
        print(__doc__)
