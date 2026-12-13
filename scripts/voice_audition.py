"""Audition Gemini voices for the ToolDojo narrator (2026-12-13), the way Sitara's were chosen
(SiteBlitz bots/sitara/voice-audition.mjs + voice-check.py + AUDITION.md).

Every voice reads the SAME words: one spoken rewrite of one ~30 s paragraph of a recent
script, with the same short style line, through the real narrator code (factverse/tts_gemini:
rewrite -> speak -> master). Each take is then measured:

  * the repo's own checks: integrated loudness against tts_gemini.TARGET_LUFS (ebur128) and
    the longest silence (silencedetect -40 dB), the measure behind every "dead air" gate here;
  * Sitara's liveliness proxies, with Whisper on the GPU: clarity (heard vs given words),
    words per second, how much the speed changes between phrases, pauses per 10 s and how
    uneven they are, pitch spread in semitones;
  * a listening mark from a second Gemini model (Sitara's judge, reworded for a narrator).

Score = Sitara's formula: a clarity gate, then 40 % listening mark, 20 % pitch spread,
15 % speed changes, 10 % uneven pauses, 15 % clarity. Proxies only: the owner's ear decides.

    py -3 scripts/voice_audition.py --out E:/House/E/Temp/voice1213/audition [--cuda-libs C:/wt/cuda-libs/lib]

Takes already on disk are not made again (the free key allows ~10 TTS calls per model a day).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import types
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factverse import config as fv  # noqa: E402
from factverse import spoken  # noqa: E402
from factverse import tts_gemini as tg  # noqa: E402

# The opening of the 2026-12-11 evergreen "AI Art vs. Human: The Skill Swap" (OHDBy3Zsc4A),
# taken from its published captions: about 30 s of narration with a number and a name in it.
TEXT = ("An AI can generate a thousand unique images in the time it takes a human artist to sketch "
        "one. But does speed equate to soul? You'll understand the fundamental differences between "
        "AI generated art and human artistic creation, and decide what truly defines art.\n\n"
        "AI image generators learn from vast datasets, remixing styles instantly. Think of it as a "
        "hyper-efficient student who has studied every art book ever written. This allows AI to "
        "produce detailed, complex images, often mimicking famous artists or creating new fusions "
        "with remarkable speed.")
# Three men and three women from the en-US library (GET /v1beta/voices), picked by their own
# descriptions for a relaxed, conversational explainer; en-us-assistant-3 is Sitara's en-US winner.
CANDIDATES = [
    ("en-us-techagent-10", "m", "30, tech support agent, relaxed"),
    ("en-us-brio", "m", "29, journalist, intimate talk show"),
    ("zubenelgenubi", "m", "casual, conversational, laid-back"),
    ("en-us-assistant-3", "f", "22, crisp and eager (Sitara en-US winner)"),
    ("callirrhoe", "f", "easy-going, relaxed, casual"),
    ("en-us-assistant-1", "f", "29, mentor, textured, resonant"),
]
SR = 16000
PAUSE = 0.2


def make(out: Path) -> list:
    out.mkdir(parents=True, exist_ok=True)
    say_file = out / "spoken.txt"
    if say_file.exists():
        say = say_file.read_text(encoding="utf-8")
    else:
        say, how = spoken.spoken(TEXT, "en", tg._ask)
        say_file.write_text(say, encoding="utf-8")
        (out / "spoken_how.txt").write_text(how, encoding="utf-8")
    takes = []
    for voice, gender, about in CANDIDATES:
        wav = out / f"{voice}.wav"
        if not wav.exists():
            stats = {"calls": 0}
            try:
                pcm = tg._speak(tg.paragraphs_to_parts(say, tg.STYLE), voice, stats)
            except RuntimeError as exc:
                print("FAIL", voice, exc)
                continue
            tg._write_wav(str(wav), pcm)
            tg.master(str(wav))
            (out / f"{voice}.model.txt").write_text(stats.get("model", ""), encoding="utf-8")
            print("made", voice, stats.get("model"))
        takes.append({"voice": voice, "gender": gender, "about": about, "file": str(wav),
                      "model": (out / f"{voice}.model.txt").read_text(encoding="utf-8")
                      if (out / f"{voice}.model.txt").exists() else ""})
    return takes


def decode(path: str):
    import numpy as np  # noqa: PLC0415
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path, "-f", "s16le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def pitch_semitones(a, gender):
    import numpy as np  # noqa: PLC0415
    n, hop = int(0.04 * SR), int(0.01 * SR)
    lo, hi = (SR // 300, SR // 70) if gender == "m" else (SR // 450, SR // 110)
    loud = np.sqrt(np.mean(a ** 2)) * 0.6
    f0 = []
    for i in range(0, len(a) - n, hop):
        x = a[i:i + n] - a[i:i + n].mean()
        if np.sqrt(np.mean(x ** 2)) < loud:
            continue
        spec = np.fft.rfft(x, 2 * n)
        ac = np.fft.irfft(spec * np.conj(spec))[:n]
        if ac[0] <= 0:
            continue
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] / ac[0] > 0.45:
            f0.append(SR / lag)
    if len(f0) < 20:
        return None, None
    f0 = np.array(f0)
    st = 12 * np.log2(f0 / np.median(f0))
    return float(np.median(f0)), float(np.percentile(st, 90) - np.percentile(st, 10))


def cv(values):
    import numpy as np  # noqa: PLC0415
    v = np.array(values, dtype=float)
    return float(v.std() / v.mean()) if len(v) > 1 and v.mean() > 0 else 0.0


def skeleton(text):
    t = re.sub(r"<[^>]*>", " ", text.lower())
    t = re.sub(r"[^a-z0-9 ]", "", t)
    return " ".join(t.split())


def ffmpeg_measures(path: str) -> dict:
    eb = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path, "-af", "ebur128", "-f", "null", "-"],
                        capture_output=True).stderr.decode("utf-8", "replace")
    sd = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path, "-af", "silencedetect=noise=-40dB:d=0.3",
                         "-f", "null", "-"], capture_output=True).stderr.decode("utf-8", "replace")
    gaps = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", sd)]
    return {"lufs": tg.loudness(eb), "longest_silence": round(max(gaps), 2) if gaps else 0.0}


def measure(takes: list, said: str) -> list:
    os.environ.setdefault("HF_HUB_OFFLINE", "0")
    try:
        import av  # noqa: F401
    except ImportError:
        sys.modules["av"] = types.ModuleType("av")
    from faster_whisper import WhisperModel  # noqa: PLC0415
    model = WhisperModel("small", device="cuda", compute_type="int8_float16")
    expected = skeleton(spoken.strip_tags(said))
    rows = []
    for t in takes:
        a = decode(t["file"])
        seconds = len(a) / SR
        segs, _ = model.transcribe(a, language="en", beam_size=5, word_timestamps=True)
        segs = list(segs)
        words = [w for s in segs for w in (s.words or [])]
        heard = " ".join(s.text.strip() for s in segs)
        gaps = [b.start - e.end for e, b in zip(words, words[1:])]
        pauses = [g for g in gaps if g >= PAUSE]
        phrases, cur = [], []
        for i, w in enumerate(words):
            cur.append(w)
            if i == len(words) - 1 or gaps[i] >= PAUSE:
                phrases.append(cur)
                cur = []
        rates = [sum(len(w.word.strip()) for w in p) / (p[-1].end - p[0].start)
                 for p in phrases if p[-1].end - p[0].start > 0.4]
        speaking = sum(p[-1].end - p[0].start for p in phrases) or seconds
        f0, span = pitch_semitones(a, t["gender"])
        rows.append({**t, **ffmpeg_measures(t["file"]),
                     "seconds": round(seconds, 1),
                     "words_per_s": round(len(words) / speaking, 2) if words else 0,
                     "rate_variation": round(cv(rates), 2),
                     "pauses_per_10s": round(10 * len(pauses) / seconds, 1) if seconds else 0,
                     "pause_unevenness": round(cv(pauses), 2),
                     "pitch_hz": round(f0) if f0 else None,
                     "pitch_span_st": round(span, 1) if span else None,
                     "clarity": round(SequenceMatcher(None, expected, skeleton(heard), autojunk=False).ratio(), 2),
                     "heard": heard.strip()})
        print("measured", t["voice"])
    return rows


JUDGE = ("You hear one voice-over. Judge ONLY the voice, not the words. Return JSON {\"human\": 1-10 "
         "(10 = surely a real person talking naturally to a friend about tech, 1 = obviously a machine), "
         "\"warm\": 1-10, \"robot_signs\": string (short, or empty)}.")


def judge(path: str):
    import requests  # noqa: PLC0415
    b64 = base64.b64encode(Path(path).read_bytes()).decode()
    for model in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
        for key in tg.keys():
            try:
                r = requests.post(f"{tg.BASE_URL}/{model}:generateContent", headers={"x-goog-api-key": key}, timeout=60,
                                  json={"contents": [{"parts": [{"inline_data": {"mime_type": "audio/wav", "data": b64}},
                                                                {"text": JUDGE}]}],
                                        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}})
                text = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
                return {**json.loads(text), "judge_model": model}
            except Exception:  # noqa: BLE001 - next model / key
                continue
    return None


def score(row, best):
    """Sitara's formula (voice-audition.mjs `score`)."""
    if row["clarity"] < best - 0.12:
        return 0
    cap = lambda v, full: min(1, (v or 0) / full)  # noqa: E731
    return round(100 * (0.4 * cap((row.get("judge") or {}).get("human"), 10) + 0.2 * cap(row["pitch_span_st"], 10)
                        + 0.15 * cap(row["rate_variation"], 0.35) + 0.1 * cap(row["pause_unevenness"], 0.6)
                        + 0.15 * cap(row["clarity"], best)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--cuda-libs", default="")
    a = ap.parse_args()
    if a.cuda_libs:
        os.add_dll_directory(a.cuda_libs)
        os.environ["PATH"] = a.cuda_libs + os.pathsep + os.environ["PATH"]
    out = Path(a.out)
    takes = make(out)
    said = (out / "spoken.txt").read_text(encoding="utf-8")
    rows = measure(takes, said)
    for r in rows:
        r["judge"] = judge(r["file"])
    best = max(r["clarity"] for r in rows)
    for r in rows:
        r["score"] = score(r, best)
    rows.sort(key=lambda r: -r["score"])
    (out / "report.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps([{k: r[k] for k in ("voice", "score", "words_per_s", "lufs", "longest_silence", "clarity")}
                      for r in rows]))


if __name__ == "__main__":
    main()
