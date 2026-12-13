"""Gemini speech: the human-sounding narrator (owner 2026-12-10, rebuilt 2026-12-13).

Switch:  "gemini_voice": true  in config.json   (env GEMINI_VOICE=0/1 overrides)

The method is Sitara's (SiteBlitz bots/sitara/voice-gemini.mjs), the one voice the owner
accepted: the text is first rewritten into spoken words (factverse/spoken.py), then Gemini
3.8 TTS reads it WORD FOR WORD with ONE short style line in `speech_metadata.style`
(Google's guide: long director's notes make the voice drift), in a voice picked by audition
(scripts/voice_audition.py, docs/voice/AUDITION-1213.md). No tempo change, no per-paragraph
"moods": those were the 12-10 branch's ideas and Sitara has neither.

A two-voice news script is spoken in Gemini's two-speaker mode: one request per chunk, each
turn a part with its own `speaker`, so the two narrators keep their own voices.

Contract (like every provider seam here): `synth` / `synth_dialogue` return None on ANY
failure -- no key, 429, timeout, truncated audio -- and the caller runs Kokoro. A video is
never half one voice and half another: one failed chunk fails the whole call. Finished
chunks are cached by a hash of their text, so a retry only pays for what is missing.

CLI:  py -3 -m factverse.tts_gemini --text-file story.txt --out out.wav [--voice NAME]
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
# Sitara's order: the full model first, the lite model when it fails or is out of quota.
MODELS = ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
# Sitara's rewrite models (3.1 first: it answered in 1.1 s on 2026-12-08).
REWRITE_MODELS = ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite")
RATE_HZ = 24000
GAP_S = 0.45                       # silence between two chunks (= between two scenes)
MAX_BYTES = 60 * 1024 * 1024       # one chunk is ~4 MB of base64 per 1.5 min
DEADLINE_S = 180.0                 # wall clock per call: requests' timeout is not a deadline
CHUNK_CHARS = 2500                 # ~2.5 min of speech; long takes drift
RATE_WAIT_S = 35.0                 # one wait after a 429 (per-minute limit) before the next model
CACHE_VERSION = "1213.2"           # bump when the rewrite or the request shape changes
# Whisper must hear at least this share of the words the narrator was given, or the take was
# cut off mid-chunk (review 12-13: _speak's 0.2 s/word floor alone passes a 56 % take).
HEARD_SHARE = 0.8

# ONE short style line, the same for every paragraph (Sitara: "a SHORT style line").
STYLE = "relaxed and warm, a little quick, natural uneven pauses, like explaining tech to a friend"
# Chosen by audition on 2026-12-13 (docs/voice/AUDITION-1213.md). B is the second narrator
# of a two-voice news script; it is the other gender, as Kokoro's af_heart / am_michael were.
VOICE_A = "en-us-techagent-10"
VOICE_B = "en-us-assistant-1"
LANGUAGE_VOICES = {
    "hi": ("Leda", "everyday Hinglish, relaxed and warm, natural uneven pauses"),
}

# The word budget (ai_pipeline.word_budget) is a RUNTIME written at Kokoro's nominal 2.5 words/s.
# Measured 2026-12-13 on the same 619-word script through the real render: Kokoro narrated it
# in 267.8 s, this narrator (spoken rewrite included) in 237.1 s, i.e. 1.13x as fast. In
# Kokoro's terms that is 2.5 * 267.8 / 237.1 = 2.82 written words a second, so a video keeps
# its length when the narrator changes (CLAUDE.md: word budgets are a property of the voice).
WORDS_PER_S = 2.82
KOKORO_WORDS_PER_S = 2.5

# high-pass and gentle compression, then ONE fixed gain to the target with a limiter
# (loudnorm's one-pass mode flattened the voice: range 1.7 LU, 12-10).
MASTER = "highpass=f=70,acompressor=threshold=-16dB:ratio=1.6:attack=15:release=250"
# The repo's long-form speech target: factverse/l2.py loudnorms the insight clip that is
# spliced into the same video to I=-16, so the narrator is mastered to the same level.
TARGET_LUFS = -16.0
LIMITER_LOSS = 0.4                 # the limiter shaves about this much off the gain
MAX_GAIN_DB = 20.0                 # a near-silent or garbled take must not be blown up to -16

_exhausted: set = set()            # (model, key index) that answered 429 in this process
_last: dict = {}


def enabled() -> bool:
    return fv.flag("gemini_voice", False)


def keys() -> list:
    """GEMINI_API_KEYS (comma list, Sitara's name) first, else the pipeline's GEMINI_API_KEY."""
    many = [k.strip() for k in os.environ.get("GEMINI_API_KEYS", "").split(",") if k.strip()]
    return many or ([fv.GEMINI_KEY] if fv.GEMINI_KEY and "PASTE" not in fv.GEMINI_KEY else [])


def language() -> str:
    lang = str(fv.setting("voice_language", "en") or "en").lower()[:2]
    return lang if lang in ("en", "hi") else "en"


def profile(lang: str = "en") -> tuple:
    """(voice, style). `gemini_voice_name` / `gemini_voice_style` override in config."""
    voice, style = LANGUAGE_VOICES.get(lang) or (VOICE_A, STYLE)
    return (str(fv.setting("gemini_voice_name", "") or voice),
            str(fv.setting("gemini_voice_style", "") or style))


def voice_b() -> str:
    return str(fv.setting("gemini_voice_b", "") or VOICE_B)


def words_per_s() -> float:
    """Speaking rate of the narrator the run will use (for the word budget)."""
    return WORDS_PER_S if enabled() and keys() else KOKORO_WORDS_PER_S


def request_body(parts: list, voice: str, voices: dict | None = None) -> dict:
    """`parts` = [(words, style, speaker)]. The style travels in metadata, never in the
    words. `voices` ({speaker: voice}) switches to two-speaker mode."""
    out = []
    for text, style, speaker in parts:
        meta = {}
        if voices:
            meta["speaker"] = speaker
        if style:
            meta["style"] = style
        part = {"text": text}
        if meta:
            part["speech_metadata"] = meta
        out.append(part)
    if voices:
        # generateContent's two-speaker shape (probed 2026-12-13: the Interactions API's
        # `speakers` list is refused here with "Unknown name speakers").
        speech = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
            {"speaker": s, "voiceConfig": {"voice": v}} for s, v in voices.items()]}}
    else:
        speech = {"voiceConfig": {"voice": voice}}
    return {"contents": [{"parts": out}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech}}


def paragraphs_to_parts(say: str, style: str) -> list:
    """One text part for a single narrator: the paragraphs with a beat between them."""
    paras = [p.strip() for p in say.split("\n\n") if p.strip()]
    text = "\n\n".join(p if (i == len(paras) - 1 or p.endswith(">")) else f"{p} <short pause>"
                       for i, p in enumerate(paras))
    return [(text, style, "")]


def turns_to_parts(say: str, style: str) -> list:
    """Two-speaker chunk: every paragraph is "A: ..." or "B: ..."; each becomes a part."""
    out = []
    for p in (x.strip() for x in say.split("\n\n")):
        m = re.match(r"^([AB]):\s*(.*)$", p, re.S)
        if m and m.group(2).strip():
            out.append((m.group(2).strip(), style, m.group(1)))
    return out


def master_args(src: str, dst: str) -> list:
    """High-pass and compression. PURE."""
    return [fv.FFMPEG or "ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", src,
            "-af", MASTER, "-ac", "1", "-c:a", "pcm_s16le", dst]


def level_args(src: str, dst: str, gain_db: float) -> list:
    """One fixed gain to the target, with a limiter at -1.5 dBFS. PURE."""
    return [fv.FFMPEG or "ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", src, "-af",
            f"volume={gain_db:.2f}dB,alimiter=limit=0.84:level=false", "-ar", str(RATE_HZ), "-ac", "1",
            "-c:a", "pcm_s16le", dst]


def loudness(report: str) -> float:
    """Integrated LUFS from an ebur128 report. PURE."""
    return float(re.findall(r"^\s*I:\s*(-?[\d.]+) LUFS", report, re.M)[-1])


def gain_to_target(lufs: float) -> float:
    """dB that brings a take measured at `lufs` to the target, never more than +/-MAX_GAIN_DB. PURE."""
    return max(-MAX_GAIN_DB, min(MAX_GAIN_DB, TARGET_LUFS + LIMITER_LOSS - lufs))


def master(wav: str) -> bool:
    """Master in place. False keeps the raw take: a finish filter must never cost the video."""
    mid, out = f"{wav}.mid.wav", f"{wav}.master.wav"
    try:
        subprocess.run(master_args(wav, mid), capture_output=True, check=True, timeout=600)
        report = subprocess.run([fv.FFMPEG or "ffmpeg", "-nostdin", "-hide_banner", "-i", mid, "-af", "ebur128",
                                 "-f", "null", "-"], capture_output=True, check=True, timeout=600).stderr
        gain = gain_to_target(loudness(report.decode("utf-8", "replace")))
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


def pcm_from(audio: bytes, mime: str = "") -> bytes:
    """24 kHz mono s16 frames from a WAV answer or from bare L16. Anything else (an mp3, a
    JSON error body, a torn frame) raises, so it is never joined into the narration as noise."""
    if audio[:4] != b"RIFF":
        m = str(mime or "").lower()
        if not ("audio/l16" in m or "pcm" in m):
            raise ValueError("unexpected audio type")
        if len(audio) % 2:
            raise ValueError("odd byte count for 16-bit audio")
        return audio
    with wave.open(io.BytesIO(audio)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE_HZ, 1, 2):
            raise ValueError("unexpected audio format")
        return w.readframes(w.getnframes())


def _post(parts: list, voice: str, model: str, key: str, voices: dict | None = None) -> tuple:
    """(status, pcm | None). The key goes in a header, never in the URL."""
    import requests  # noqa: PLC0415

    t0 = time.monotonic()
    with requests.post(f"{BASE_URL}/{model}:generateContent", json=request_body(parts, voice, voices),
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
        inline = part.get("inlineData") or {}
        if inline.get("data"):
            return 200, pcm_from(base64.b64decode(inline["data"]), inline.get("mimeType", ""))
    return 200, None


def _speak(parts: list, voice: str, stats: dict, voices: dict | None = None, models=None) -> bytes:
    """One chunk: every model in `models` (default MODELS) on every key until one answers
    with believable audio."""
    words = sum(len(text.split()) for text, _, _ in parts)
    errors = []
    for model in models or MODELS:
        for i, key in enumerate(keys()):
            if (model, i) in _exhausted:
                errors.append(f"{model} 429")
                continue
            stats["calls"] += 1
            try:
                status, pcm = _post(parts, voice, model, key, voices)
                if status == 429:
                    # free keys allow only a few calls a MINUTE (12-13 audition: the 5th call in a
                    # row went to the lite model, the next minute the full model answered). One
                    # wait, then the same model again, so a video is not half one model's voice.
                    time.sleep(RATE_WAIT_S)
                    stats["calls"] += 1
                    status, pcm = _post(parts, voice, model, key, voices)
            except Exception as exc:  # noqa: BLE001 - never print the exception text: it quotes the request
                errors.append(f"{model} {type(exc).__name__}")
                continue
            if status == 429:
                _exhausted.add((model, i))
            # a cut-off answer is still a 200: under a fifth of a second per word is not speech
            if pcm and len(pcm) / (2 * RATE_HZ) >= words / 5:
                stats["model"] = model
                stats.setdefault("models", []).append(model)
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


def _run(pieces: list, out_wav: str, lang: str, voice: str, style: str, stats: dict,
         voices: dict | None = None):
    """Rewrite, speak and join `pieces` (chunks of paragraphs). Fills stats["scenes"] with
    the spoken text of every paragraph, in order, so the caller can time scenes and spell
    captions from the words actually said.
    The whole video is spoken by ONE model: if a later chunk fails on the model that spoke the
    first ones (a 5xx, a cut-off, a 429 after the wait), the video starts again on the next
    model instead of finishing with a second model's voice halfway through."""
    if not pieces:
        raise RuntimeError("empty script")
    if not keys():
        raise RuntimeError("no Gemini key")
    rewritten: dict = {}                  # piece -> (say, how): a redo does not ask the rewrite again
    errors = []
    for model in MODELS:
        try:
            return _run_on(model, pieces, out_wav, lang, voice, style, stats, voices, rewritten)
        except RuntimeError as exc:
            errors.append(str(exc))
            stats.setdefault("redo", []).append(model)
    raise RuntimeError("; ".join(errors)[-200:])


def _run_on(model: str, pieces: list, out_wav: str, lang: str, voice: str, style: str, stats: dict,
            voices: dict | None, rewritten: dict):
    frames, said = [], []
    stats["models"] = []
    where = ("2v" if voices else "1v") + "|" + model      # a cached chunk belongs to its model
    for piece in pieces:
        cached = cache_path(piece, lang, voice + "|" + voice_b() if voices else voice, style, where)
        if cached.exists() and cached.stat().st_size > 1000 and cached.with_suffix(".txt").exists():
            frames.append(pcm_from(cached.read_bytes()))
            said.append(cached.with_suffix(".txt").read_text(encoding="utf-8"))
            stats["cached"] += 1
            stats["model"] = model
            stats["models"].append(model)
            continue

        def ask(prompt):
            stats["rewrite_calls"] += 1
            return _ask(prompt)

        if piece not in rewritten:
            rewritten[piece] = spoken.spoken(piece, lang, ask)
            stats["rewrite"].append(rewritten[piece][1])
        say, how = rewritten[piece]
        parts = turns_to_parts(say, style) if voices else paragraphs_to_parts(say, style)
        pcm = _speak(parts, voice, stats, voices, models=(model,))
        if how == "model" or lang == "en":
            cached.parent.mkdir(parents=True, exist_ok=True)
            tmp = f"{cached}.tmp"
            _write_wav(tmp, pcm)
            os.replace(tmp, cached)
            cached.with_suffix(".txt").write_text(say, encoding="utf-8")
        frames.append(pcm)
        said.append(say)
    stats["chunks"] = len(frames)
    _write_wav(str(out_wav), (b"\x00\x00" * int(RATE_HZ * GAP_S)).join(frames))
    stats["mastered"] = master(str(out_wav))
    paras = [p.strip() for s in said for p in s.split("\n\n") if p.strip()]
    stats["scenes"] = [re.sub(r"^[AB]:\s*", "", spoken.strip_tags(p)) for p in paras]
    _last.update(stats)
    return str(out_wav)


def _start(lang: str, voice: str, engine: str) -> dict:
    stats = {"engine": engine, "voice": voice, "lang": lang, "model": "", "calls": 0,
             "rewrite_calls": 0, "cached": 0, "chunks": 0, "rewrite": [], "reason": "", "scenes": []}
    _last.clear()
    _last.update(stats)
    return stats


def _failed(stats: dict, exc: Exception) -> None:
    stats["engine"] = "fallback"
    stats["reason"] = str(exc)[:200] if isinstance(exc, RuntimeError) else type(exc).__name__
    _last.update(stats)
    print(f"   ⚠️ Gemini voice unavailable ({stats['reason']}) — using Kokoro.")


def synth(text: str, out_wav: str, lang: str | None = None, voice: str | None = None):
    """Path of a WAV that speaks `text` (paragraphs = scenes), or None (caller uses Kokoro).
    `last()` says what happened either way."""
    lang = lang or language()
    name, style = profile(lang)
    name = voice or name
    stats = _start(lang, name, "gemini")
    try:
        pieces = spoken.chunks(text, int(fv.setting("gemini_chunk_chars", CHUNK_CHARS)))
        return _run(pieces, out_wav, lang, name, style, stats)
    except Exception as exc:  # noqa: BLE001 - fail soft: the daily run is unattended
        _failed(stats, exc)
        return None


def synth_dialogue(turns: list, out_wav: str):
    """`turns` = [("a"|"b", text)] one per scene. Two narrators in Gemini's two-speaker
    mode, or None (caller uses Kokoro's two voices)."""
    _, style = profile("en")
    a = str(fv.setting("gemini_voice_name", "") or VOICE_A)
    stats = _start("en", f"{a}+{voice_b()}", "gemini")
    try:
        paras = [f"{'B' if str(s).lower() in ('b', 'analyst') else 'A'}: {spoken.clean(t)}"
                 for s, t in turns if spoken.clean(t)]
        pieces = spoken.pack(paras, int(fv.setting("gemini_chunk_chars", CHUNK_CHARS)))
        return _run(pieces, out_wav, "en", a, style, stats, voices={"A": a, "B": voice_b()})
    except Exception as exc:  # noqa: BLE001 - fail soft
        _failed(stats, exc)
        return None


def _decode(wav: str):
    import numpy as np  # noqa: PLC0415

    raw = subprocess.run([fv.FFMPEG or "ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(wav), "-ac", "1",
                          "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True, timeout=300).stdout
    return np.frombuffer(raw, dtype=np.float32)


def word_timings(wav: str) -> list:
    """[(start, end, word)] heard in the audio. Gemini sends no timings, and captions cannot be
    built without them, so [] means: use Kokoro, which brings its own.
    Second try on decoded samples: where PyAV is newer than faster-whisper (this PC, av 19),
    opening the file fails and only the samples work."""
    if _last.get("lang", "en") != "en":
        # whisper `base` returns Urdu script for Hindi (checked 2026-12-10)
        print("   ⚠️ no caption timing for Hindi yet — using Kokoro.")
        _last["spoke"] = False
        return []
    words = captions.transcribe_words(wav)
    if not words:
        try:
            words = captions.transcribe_words(_decode(wav))
        except Exception as exc:  # noqa: BLE001 - fail soft
            print(f"   ⚠️ could not time the Gemini audio ({type(exc).__name__})")
    expected = sum(len(s.split()) for s in _last.get("scenes") or [])
    if words and expected and len(words) < HEARD_SHARE * expected:
        # a 200/STOP answer can still stop mid-chunk. _speak's 0.2 s/word floor lets a take
        # through at 56 % of its length (real speech is ~0.36 s/word); the scenes would then be
        # timed on missing words and the video would end early. Count what was actually said.
        _last["reason"] = f"cut-off take: heard {len(words)} of {expected} words"
        print(f"   ⚠️ {_last['reason']} — using Kokoro.")
        words = []
    _last["spoke"] = bool(words)           # False: the video goes out with Kokoro
    return words


def last() -> dict:
    return dict(_last)


def log_engine(engine: str, kind: str = "long", **detail) -> None:
    """One line per voiced video in logs/voice_engine.jsonl: which engine and voice spoke it."""
    row = {"ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": kind,
           "channel": str(getattr(fv, "CHANNEL_ID", "") or "") or "tooldojo", "engine": engine, **detail}
    voice = detail.get("voice")
    print(f"   voice engine: {engine}{f' / {voice}' if voice else ''} ({kind})")   # ASCII: cp1252 console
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
    ap.add_argument("--lang", default=None, choices=["en", "hi"])
    ap.add_argument("--voice", default=None)
    a = ap.parse_args(argv)
    with open(a.text_file, encoding="utf-8-sig") as f:
        ok = synth(f.read(), a.out, lang=a.lang, voice=a.voice)
    print(json.dumps({k: v for k, v in last().items() if k != "scenes"}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
