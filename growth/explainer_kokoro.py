"""A3: voice an explainer with Kokoro-82M on the GPU, one WAV per chapter + sentence timings.

Runs in its own venv (E:/a3work/venv_kokoro: onnxruntime-gpu + kokoro-onnx). The shared
Python's onnxruntime is CPU-only and the live stream imports from it, so that package is
never swapped under a running service.

    E:/a3work/venv_kokoro/Scripts/python.exe growth/explainer_kokoro.py \
        --script-dir E:/a3work/<slug>/script --out-dir E:/a3work/<slug>/audio \
        --models E:/a3work/kokoro_models --voice af_heart --speed 0.92

Why sentence timings: the burned captions are cut from them, so a caption can never drift
from the voice (no ASR guess of what was said, which mangles names: CLAUDE.md "Whisper word
timestamps are not caption text"). Model and voices are Apache-2.0 (hexgrad/Kokoro-82M).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

MAX_CHUNK = 300          # characters per Kokoro call; the model's window is 510 phonemes
SENTENCE_GAP_S = 0.30    # calm explainer pause between sentences
PARA_GAP_S = 0.70        # a breath between paragraphs
LEAD_S = 0.25            # silence before the first word of a chapter
TAIL_S = 0.60            # silence after the last word of a chapter
RATE = 24000


START_FREE_GB, STOP_FREE_GB = 5.0, 3.0   # owner rule 2026-12-06: a GPU TTS run took the PC's commit
# to zero at 00:00 IST and crashed the 24/7 live encoder (WinError 1455). Same probe as sleep_kokoro.py.


def free_commit_gb() -> float:
    import os
    if os.name != "nt":
        return float("inf")
    import ctypes

    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = MS()
    m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPageFile / 2**30


def guard(minimum: float = STOP_FREE_GB) -> None:
    free = free_commit_gb()
    if free < minimum:
        raise SystemExit(f"free commit {free:.1f} GB < {minimum} GB - stopping so the live keeps running")


def sentences(text: str) -> list[str]:
    """Paragraph -> sentences. PURE."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", " ".join(text.split()))
    return [s for s in parts if any(ch.isalnum() for ch in s)]


def spoken(text: str, say: dict) -> str:
    """Respell whole words for the VOICE only (e.g. pinyin "Qin" -> "Chin"); the caption timings
    keep the written word. Kokoro's English G2P reads pinyin letters as English ("Qin" -> "kin").
    Case-sensitive whole-word match, longest key first. PURE."""
    for k in sorted(say, key=len, reverse=True):
        text = re.sub(rf"(?<![\w-]){re.escape(k)}(?![\w-])", say[k], text)
    return text


def split_long(sentence: str) -> list[str]:
    """A sentence longer than the window is cut at commas/semicolons, never mid-word. PURE."""
    if len(sentence) <= MAX_CHUNK:
        return [sentence]
    out, cur = [], ""
    for part in re.split(r"(?<=[,;:])\s+", sentence):
        if cur and len(cur) + len(part) + 1 > MAX_CHUNK:
            out.append(cur)
            cur = part
        else:
            cur = f"{cur} {part}".strip()
    if cur:
        out.append(cur)
    return out


def load(models: Path, allow_cpu: bool):
    import onnxruntime as ort
    try:
        ort.preload_dlls()          # CUDA/cuDNN from the nvidia-* wheels in this venv
    except Exception as exc:        # noqa: BLE001 - older ORT has no preload; report and go on
        print(f"preload_dlls: {exc}")
    from kokoro_onnx import Kokoro
    # lean memory, copied from growth/sleep_kokoro.py (A2b): no CPU arena, GPU arena grows only
    # by what is asked - an arena-default run took the PC's commit to zero (WinError 1455)
    so = ort.SessionOptions()
    so.enable_cpu_mem_arena = False
    so.enable_mem_pattern = False
    cuda = {"arena_extend_strategy": "kSameAsRequested", "gpu_mem_limit": str(1536 * 2**20),
            "cudnn_conv_algo_search": "HEURISTIC"}
    sess = ort.InferenceSession(str(models / "kokoro-v1.0.onnx"), sess_options=so,
                                providers=[("CUDAExecutionProvider", cuda), "CPUExecutionProvider"])
    print("providers:", sess.get_providers(), f"free commit {free_commit_gb():.1f} GB", flush=True)
    if "CUDAExecutionProvider" not in sess.get_providers() and not allow_cpu:
        raise SystemExit("CUDA provider not active - owner rule: GPU when it works")
    return Kokoro.from_session(sess, str(models / "voices-v1.0.bin"))


def voice_chapter(kokoro, text: str, voice: str, speed: float, say: dict | None = None):
    """-> (float32 samples, [{"text", "start", "end"}]) for one chapter."""
    import numpy as np
    pieces = [np.zeros(int(LEAD_S * RATE), dtype="float32")]
    t = LEAD_S
    timings = []
    paras = [p for p in text.split("\n\n") if p.strip()]
    for j, para in enumerate(paras):
        sents = sentences(para)
        for k, s in enumerate(sents):
            start = t
            guard()
            for part in split_long(spoken(s, say or {})):
                samples, rate = kokoro.create(part, voice=voice, speed=speed, lang="en-us")
                assert rate == RATE, rate
                pieces.append(samples.astype("float32"))
                t += len(samples) / RATE
            timings.append({"text": s, "start": round(start, 3), "end": round(t, 3), "para": j})
            gap = SENTENCE_GAP_S if k < len(sents) - 1 else (PARA_GAP_S if j < len(paras) - 1 else TAIL_S)
            pieces.append(np.zeros(int(gap * RATE), dtype="float32"))
            t += int(gap * RATE) / RATE
    return np.concatenate(pieces), timings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--script-dir", type=Path, required=True)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--models", required=True, type=Path)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=0.92)
    ap.add_argument("--allow-cpu", action="store_true")
    ap.add_argument("--only", default="", help="comma list of chapter numbers to (re)voice")
    ap.add_argument("--say", default="", help="JSON object: written word -> spoken respelling (voice only)")
    a = ap.parse_args(argv)
    import soundfile as sf
    a.out_dir.mkdir(parents=True, exist_ok=True)
    guard(START_FREE_GB)
    kokoro = load(a.models, a.allow_cpu)
    only = {int(x) for x in a.only.split(",") if x.strip()}
    say = json.loads(a.say) if a.say else {}
    t0 = time.time()
    for txt in sorted(a.script_dir.glob("[0-9][0-9].txt")):
        i = int(txt.stem)
        wav, js = a.out_dir / f"ch{i:02d}.wav", a.out_dir / f"ch{i:02d}.json"
        if (only and i not in only) or (not only and wav.exists() and js.exists()):
            continue
        guard(START_FREE_GB)          # one chapter at a time, each with headroom
        audio, timings = voice_chapter(kokoro, txt.read_text(encoding="utf-8"), a.voice, a.speed, say)
        sf.write(wav, audio, RATE, subtype="PCM_16")
        js.write_text(json.dumps(timings, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"chapter {i}: {len(timings)} sentences, {len(audio) / RATE:.1f}s audio, "
              f"{time.time() - t0:.0f}s elapsed", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
