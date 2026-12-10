"""Gemini speech: the human-sounding narrator (owner 2026-12-10). OFF unless `gemini_voice`.

Switch on:  "gemini_voice": true  in config.json   (or env GEMINI_VOICE=1)

Method accepted by the owner for the Sitara voice: a spoken rewrite (factverse/spoken.py),
then Gemini TTS with a SHORT style and one chosen voice per channel and language. Gemini 3.8
TTS reads `text` word for word, so the style travels in `speech_metadata`, never in the text.

Contract (like every provider seam here): `synth` returns None on ANY failure — no key, 429,
timeout, truncated audio — and the caller runs the current engine. A video is never half one
voice and half another: one failed chunk fails the whole call. Finished chunks are cached by
a hash of their text, so a retry only pays for what is missing.

CLI (any script file, no pipeline):
    py -3 -m factverse.tts_gemini --text-file story.txt --lang hi --out out.wav
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import wave
from datetime import datetime, timezone

from factverse import captions
from factverse import config as fv
from factverse import llm
from factverse import spoken

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
REWRITE_MODELS = ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite")
RATE_HZ = 24000
GAP_S = 0.35                       # silence between two chunks
MAX_BYTES = 60 * 1024 * 1024       # one chunk is ~4 MB of base64 per 1.5 min
DEADLINE_S = 180.0                 # wall clock per call: requests' timeout is not a deadline
CHUNK_CHARS = 2500                 # ~2.5 min of speech; long takes drift
CACHE_VERSION = "3.5"              # bump when the rewrite or the request shape changes
# one delivery per paragraph, so the energy moves the way a person's does. Short on purpose:
# long director's notes make the voice drift (Google's TTS guide).
MOODS = {
    "hook": "smiling, bright and quick, like telling a friend something surprising",
    "chat": "relaxed, fast conversation with one friend, thinking out loud",
    "key": "leaning in, a little slower, stressing the important part",
    "wrap": "warm and light, smiling, wrapping up",
}
# high-pass, gentle compression and a breath of room tone under the digital silence; loudness is
# then set with one fixed gain (loudnorm's one-pass mode flattened the voice: range 1.7 LU).
# amix normalize=0: the default would halve the voice.
MASTER = ("[0:a]highpass=f=70,acompressor=threshold=-16dB:ratio=1.6:attack=15:release=250{tempo}[v];"
          "[v][1:a]amix=inputs=2:duration=first:normalize=0[a]")
ROOM = "anoisesrc=color=pink:amplitude=0.0008:sample_rate=24000"
TARGET_LUFS = -14.0
LIMITER_LOSS = 0.7  # the limiter shaves about this much off the gain (measured -14.7)
TEMPO = 1.1        # measured: human narrators 192-198 words/min, this voice about 163 untouched
_STYLE = "natural and unscripted"
# Voice per channel (English), keeping each channel's current gender and accent. en-us-assistant-3
# and Callirrhoe come from the 2026-12-08 audition (SiteBlitz AUDITION.md); the two male narrators
# are library picks that nobody has auditioned yet.
CHANNEL_VOICES = {
    "": ("en-us-assistant-3", _STYLE),                                  # ToolDojo (was af_heart)
    "cl-world": ("Callirrhoe", _STYLE),                                 # World Mechanisms (was Ava)
    "cl-space": ("en-us-riko", "curious, natural and unscripted"),
    "cl-history": ("en-gb-storyteller-4", "a history buff telling a story, natural and unscripted"),
}
LANGUAGE_VOICES = {
    "hi": ("Leda", "everyday Hinglish, casual and unscripted"),
    "gu": ("gu-in-techagent-1", "everyday Gujarati, casual and unscripted"),
}

_exhausted: set = set()            # (model, key index) that answered 429 in this process
_last: dict = {}


def enabled() -> bool:
    return fv.flag("gemini_voice", False)


def keys() -> list:
    many = [k.strip() for k in os.environ.get("GEMINI_API_KEYS", "").split(",") if k.strip()]
    return many or ([fv.GEMINI_KEY] if fv.GEMINI_KEY and "PASTE" not in fv.GEMINI_KEY else [])


def language() -> str:
    lang = str(fv.setting("voice_language", "en") or "en").lower()[:2]
    return lang if lang in ("en", "hi", "gu") else "en"


def profile(lang: str) -> tuple:
    """(voice, style). `gemini_voice_name` / `gemini_voice_style` override per channel config."""
    voice, style = (LANGUAGE_VOICES.get(lang)
                    or CHANNEL_VOICES.get(str(getattr(fv, "CHANNEL_ID", "") or ""), CHANNEL_VOICES[""]))
    return (str(fv.setting("gemini_voice_name", "") or voice),
            str(fv.setting("gemini_voice_style", "") or style))


def request_body(parts: list, voice: str) -> dict:
    """`parts` = [(words, style)]. The style travels in metadata, never in the words."""
    out = []
    for text, style in parts:
        part = {"text": text}
        if style:
            part["speech_metadata"] = {"style": style}
        out.append(part)
    return {"contents": [{"parts": out}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"voice": voice}}}}


def directed(say: str, base: str, first: bool, last: bool) -> list:
    """[(paragraph, style)]: the hook smiles, the paragraph with the most figures slows down,
    the end warms up, the rest is plain talk."""
    paras = [p.strip() for p in say.split("\n\n") if p.strip()] or [say]
    figures = [len(re.findall(r"\d+|percent|million|billion|प्रतिशत", p)) for p in paras]
    start = 1 if first and len(paras) > 1 else 0
    key = max(range(start, len(paras)), key=lambda i: (figures[i], -i))
    out = []
    for i, p in enumerate(paras):
        mood = ("hook" if first and i == 0 else "wrap" if last and i == len(paras) - 1 and len(paras) > 2
                else "key" if i == key and figures[i] else "chat")
        if i < len(paras) - 1 and not p.endswith(">"):
            p += " <short pause>"                       # a beat between two thoughts
        out.append((p, f"{MOODS[mood]}, {base}" if base else MOODS[mood]))
    return out


def master_args(src: str, dst: str, tempo: float = 1.0) -> list:
    """High-pass, compression, tempo and room tone. PURE."""
    speed = f",atempo={tempo:.3f}" if abs(tempo - 1.0) > 0.001 else ""
    return [fv.FFMPEG or "ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", src, "-f", "lavfi", "-i", ROOM,
            "-filter_complex", MASTER.format(tempo=speed), "-map", "[a]", "-ac", "1", "-c:a", "pcm_s16le", dst]


def level_args(src: str, dst: str, gain_db: float) -> list:
    """One fixed gain to the target, with a limiter at -1.5 dBFS. PURE."""
    return [fv.FFMPEG or "ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", src, "-af",
            f"volume={gain_db:.2f}dB,alimiter=limit=0.84:level=false", "-ar", str(RATE_HZ), "-ac", "1",
            "-c:a", "pcm_s16le", dst]


def loudness(report: str) -> float:
    """Integrated LUFS from an ebur128 report. PURE."""
    return float(re.findall(r"^\s*I:\s*(-?[\d.]+) LUFS", report, re.M)[-1])


def master(wav: str) -> bool:
    """Master in place. False keeps the raw take: a finish filter must never cost the video."""
    mid, out = f"{wav}.mid.wav", f"{wav}.master.wav"
    try:
        tempo = min(1.25, max(0.9, float(fv.setting("gemini_tempo", TEMPO))))
        subprocess.run(master_args(wav, mid, tempo), capture_output=True, check=True, timeout=600)
        report = subprocess.run([fv.FFMPEG or "ffmpeg", "-nostdin", "-hide_banner", "-i", mid, "-af", "ebur128",
                                 "-f", "null", "-"], capture_output=True, check=True, timeout=600).stderr
        gain = TARGET_LUFS + LIMITER_LOSS - loudness(report.decode("utf-8", "replace"))
        subprocess.run(level_args(mid, out, gain), capture_output=True, check=True, timeout=600)
        os.replace(out, wav)
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"   ⚠️ voice mastering skipped ({type(exc).__name__})")
        return False
    finally:
        for p in (mid, out):
            if os.path.exists(p):
                os.remove(p)


def pcm_from(audio: bytes) -> bytes:
    """24 kHz mono s16 frames from a WAV answer or from bare L16."""
    if audio[:4] != b"RIFF":
        return audio
    with wave.open(io.BytesIO(audio)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE_HZ, 1, 2):
            raise ValueError("unexpected audio format")
        return w.readframes(w.getnframes())


def _post(parts: list, voice: str, model: str, key: str) -> tuple:
    """(status, pcm | None). The key goes in a header, never in the URL."""
    import requests  # noqa: PLC0415

    t0 = time.monotonic()
    with requests.post(f"{BASE_URL}/{model}:generateContent", json=request_body(parts, voice),
                       headers={"x-goog-api-key": key}, timeout=60 + DEADLINE_S / 2, stream=True) as r:
        buf = bytearray()
        for block in r.iter_content(65536):
            buf += block
            if len(buf) > MAX_BYTES or time.monotonic() - t0 > DEADLINE_S:
                return 0, None
        if r.status_code != 200:
            return r.status_code, None
    cand = (json.loads(bytes(buf)).get("candidates") or [{}])[0]
    if cand.get("finishReason") not in (None, "STOP"):
        return 200, None
    for part in (cand.get("content") or {}).get("parts") or []:
        data = (part.get("inlineData") or {}).get("data")
        if data:
            return 200, pcm_from(base64.b64decode(data))
    return 200, None


def _speak(parts: list, voice: str, stats: dict) -> bytes:
    """One chunk: every model on every key until one answers with believable audio."""
    words = sum(len(text.split()) for text, _ in parts)
    errors = []
    for model in MODELS:
        for i, key in enumerate(keys()):
            if (model, i) in _exhausted:
                errors.append(f"{model} 429")
                continue
            stats["calls"] += 1
            try:
                status, pcm = _post(parts, voice, model, key)
            except Exception as exc:  # noqa: BLE001 - never print the exception text: it quotes the request
                errors.append(f"{model} {type(exc).__name__}")
                continue
            if status == 429:
                _exhausted.add((model, i))
            # a cut-off answer is still a 200: under a fifth of a second per word is not speech
            if pcm and len(pcm) / (2 * RATE_HZ) >= words / 5:
                stats["model"] = model
                return pcm
            errors.append(f"{model} {status if status != 200 else 'no or short audio'}")
    raise RuntimeError(", ".join(errors[-4:]) or "no Gemini key")


def _write_wav(path: str, pcm: bytes) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE_HZ)
        w.writeframes(pcm)


def _ask(prompt: str):
    for model in REWRITE_MODELS:
        out = llm.generate_exact(prompt, model, temperature=0.6, max_tokens=4096, retries=1)
        if out:
            return out
    return None


def cache_path(text: str, lang: str, voice: str, style: str, where: str = ""):
    raw = "\x1f".join((CACHE_VERSION, lang, voice, style, where, text))
    return fv.TEMP / "tts_cache" / f"{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:32]}.wav"


def synth(text: str, out_wav: str, lang: str | None = None, voice: str | None = None):
    """Path of a WAV that speaks `text`, or None (the caller then uses the current engine).
    `last()` says what happened either way."""
    lang = lang or language()
    name, style = profile(lang)
    name = voice or name
    stats = {"engine": "gemini", "voice": name, "lang": lang, "model": "", "calls": 0,
             "rewrite_calls": 0, "cached": 0, "chunks": 0, "rewrite": [], "reason": ""}
    _last.clear()
    _last.update(stats)
    try:
        parts = spoken.chunks(text, int(fv.setting("gemini_chunk_chars", CHUNK_CHARS)))
        if not parts:
            raise RuntimeError("empty script")
        if not keys():
            raise RuntimeError("no Gemini key")
        frames = []
        for n, part in enumerate(parts):
            first, final = n == 0, n == len(parts) - 1
            cached = cache_path(part, lang, name, style, f"{int(first)}{int(final)}")
            if cached.exists() and cached.stat().st_size > 1000:
                frames.append(pcm_from(cached.read_bytes()))
                stats["cached"] += 1
                continue

            def ask(prompt):
                stats["rewrite_calls"] += 1
                return _ask(prompt)

            say, how = spoken.spoken(part, lang, ask)
            stats["rewrite"].append(how)
            pcm = _speak(directed(say, style, first, final), name, stats)
            # a Hindi/Gujarati take whose rewrite failed (Latin script) is not kept: next run retries
            if how == "model" or lang == "en":
                cached.parent.mkdir(parents=True, exist_ok=True)
                tmp = f"{cached}.tmp"
                _write_wav(tmp, pcm)
                os.replace(tmp, cached)
                cached.with_suffix(".txt").write_text(say, encoding="utf-8")
            frames.append(pcm)
        stats["chunks"] = len(frames)
        _write_wav(str(out_wav), (b"\x00\x00" * int(RATE_HZ * GAP_S)).join(frames))
        stats["mastered"] = master(str(out_wav))
        _last.update(stats)
        return str(out_wav)
    except Exception as exc:  # noqa: BLE001 - fail soft: the daily run is unattended
        stats["engine"] = "fallback"
        stats["reason"] = str(exc)[:200] if isinstance(exc, RuntimeError) else type(exc).__name__
        _last.update(stats)
        print(f"   ⚠️ Gemini voice unavailable ({stats['reason']}) — using the current engine.")
        return None


def _decode(wav: str):
    import numpy as np  # noqa: PLC0415

    raw = subprocess.run([fv.FFMPEG or "ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(wav), "-ac", "1",
                          "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True, timeout=300).stdout
    return np.frombuffer(raw, dtype=np.float32)


def word_timings(wav: str) -> list:
    """[(start, end, word)] heard in the audio. Gemini sends no timings, and captions cannot be
    built without them, so [] means: use the current engine, which brings its own.
    Second try on decoded samples: where PyAV is newer than faster-whisper (this PC, av 19),
    opening the file fails and only the samples work."""
    if _last.get("lang", "en") != "en":
        # whisper `base` returns Urdu script for Hindi and garbles Gujarati (checked 2026-12-10)
        print("   ⚠️ no caption timing for Hindi/Gujarati yet — using the current engine.")
        _last["spoke"] = False
        return []
    words = captions.transcribe_words(wav)
    if not words:
        try:
            words = captions.transcribe_words(_decode(wav))
        except Exception as exc:  # noqa: BLE001 - fail soft
            print(f"   ⚠️ could not time the Gemini audio ({type(exc).__name__})")
    _last["spoke"] = bool(words)           # False: the video goes out with the current engine
    return words


def last() -> dict:
    return dict(_last)


def log_engine(engine: str, kind: str = "long", **detail) -> None:
    """One line per voiced video in logs/voice_engine.jsonl: which engine spoke it."""
    row = {"ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": kind,
           "channel": str(getattr(fv, "CHANNEL_ID", "") or "") or "tooldojo", "engine": engine, **detail}
    print(f"   voice engine: {engine} ({kind})")   # plain ASCII: runs on a cp1252 console too
    try:
        fv.LOGS.mkdir(parents=True, exist_ok=True)
        with open(fv.LOGS / "voice_engine.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001 - a log line must never cost the video
        print(f"   ⚠️ voice log not written ({type(exc).__name__})")


def main(argv=None) -> int:
    import argparse  # noqa: PLC0415

    ap = argparse.ArgumentParser(description="Speak a text file with the Gemini narrator.")
    ap.add_argument("--text-file", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--lang", default=None, choices=["en", "hi", "gu"])
    ap.add_argument("--voice", default=None)
    a = ap.parse_args(argv)
    with open(a.text_file, encoding="utf-8-sig") as f:
        ok = synth(f.read(), a.out, lang=a.lang, voice=a.voice)
    print(json.dumps(last(), ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
