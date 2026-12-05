"""A2b: voice a sleep edition with Kokoro-82M on the GPU (one WAV per paragraph).

Runs in its OWN venv (C:/a2work/venv_kokoro: onnxruntime-gpu + kokoro-onnx), not system py -3:
the shared Python's onnxruntime is CPU-only and the live stream imports from it, so swapping
that package under a running service is not an option (owner rule: never stop his services).

    C:/a2work/venv_kokoro/Scripts/python.exe growth/sleep_kokoro.py \
        --script-dir C:/a2work/silk_road/script_v2 --out-dir C:/a2work/silk_road/audio_kokoro \
        --models C:/a2work/kokoro_models --voice af_heart --speed 0.85 [--sample "text"]

Why Kokoro: model and voices are Apache-2.0 (hexgrad/Kokoro-82M), so the voice carries no
commercial-use question (Edge-TTS has one). Paragraph WAVs are 24 kHz mono, the same format
sleep_edition.stage_audio concatenates.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

MAX_CHUNK = 300          # characters per Kokoro call; the model's window is 510 phonemes
SENTENCE_GAP_S = 0.45    # default pause between sentences (the news voice uses 0.18)


def chunks(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    return [s for s in sentences if any(ch.isalnum() for ch in s)]


def split_long(sentence: str) -> list[str]:
    """A sentence longer than the window is cut at commas/semicolons, never mid-word."""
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


MIN_FREE_COMMIT_GB = 3.0  # the live stream crashes with WinError 1455 when commit runs out


def free_commit_gb() -> float:
    """Free commit (RAM + page file) in GB, Windows only; inf elsewhere."""
    if sys.platform != "win32":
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


def guard_commit() -> None:
    free = free_commit_gb()
    if free < MIN_FREE_COMMIT_GB:
        raise SystemExit(f"free commit {free:.1f} GB < {MIN_FREE_COMMIT_GB} GB - stopping so the live keeps running")


def load(models: Path):
    import onnxruntime as ort
    try:
        ort.preload_dlls()          # CUDA/cuDNN from the nvidia-* wheels in this venv
    except Exception as exc:        # noqa: BLE001 - older ORT has no preload; report and go on
        print(f"preload_dlls: {exc}")
    from kokoro_onnx import Kokoro
    # lean memory: no CPU arena, GPU arena grows only by what is asked (A2b: an arena-default
    # run took the PC's commit to zero and crashed the live session with WinError 1455)
    so = ort.SessionOptions()
    so.enable_cpu_mem_arena = False
    so.enable_mem_pattern = False
    cuda = {"arena_extend_strategy": "kSameAsRequested", "gpu_mem_limit": str(1536 * 2**20),
            "cudnn_conv_algo_search": "HEURISTIC"}
    sess = ort.InferenceSession(str(models / "kokoro-v1.0.onnx"), sess_options=so,
                                providers=[("CUDAExecutionProvider", cuda), "CPUExecutionProvider"])
    print("providers:", sess.get_providers(), f"free commit {free_commit_gb():.1f} GB", flush=True)
    if "CUDAExecutionProvider" not in sess.get_providers():
        raise SystemExit("CUDA provider not active - refusing to voice an hour on the CPU")
    return Kokoro.from_session(sess, str(models / "voices-v1.0.bin"))


def voice_text(kokoro, text: str, voice: str, speed: float, gap: float = SENTENCE_GAP_S):
    import numpy as np
    pieces, rate = [], 24000
    for s in chunks(text):
        for part in split_long(s):
            samples, rate = kokoro.create(part, voice=voice, speed=speed, lang="en-us")
            pieces.append(samples.astype("float32"))
        pieces.append(np.zeros(int(gap * rate), dtype="float32"))
    if pieces:
        pieces.pop()                # no trailing gap: stage_audio adds the paragraph gap
    return (np.concatenate(pieces) if pieces else None), rate


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--script-dir", type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--models", required=True, type=Path)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=0.85)
    ap.add_argument("--gap", type=float, default=SENTENCE_GAP_S)
    ap.add_argument("--sample", default="")
    a = ap.parse_args(argv)
    import soundfile as sf
    a.out_dir.mkdir(parents=True, exist_ok=True)
    guard_commit()
    kokoro = load(a.models)
    if a.sample:
        audio, rate = voice_text(kokoro, a.sample, a.voice, a.speed, a.gap)
        out = a.out_dir / f"sample_{a.voice}_{a.speed}.wav"
        sf.write(out, audio, rate)
        print(f"sample {out} {len(audio) / rate:.1f}s")
        return 0
    t0 = time.time()
    for txt in sorted(a.script_dir.glob("[0-9][0-9].txt")):
        i = int(txt.stem)
        paras = [p for p in txt.read_text(encoding="utf-8").split("\n\n") if p.strip()]
        for j, para in enumerate(paras):
            out = a.out_dir / f"ch{i:02d}_{j:02d}.wav"
            if out.exists() and out.stat().st_size > 10_000:
                continue
            guard_commit()
            audio, rate = voice_text(kokoro, para, a.voice, a.speed, a.gap)
            if audio is None:
                continue
            sf.write(out, audio, rate)
        print(f"chapter {i}: {len(paras)} paragraphs, {time.time() - t0:.0f}s elapsed, "
              f"free commit {free_commit_gb():.1f} GB", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
