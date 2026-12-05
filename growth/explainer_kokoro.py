"""A3: voice an explainer with Kokoro-82M on the GPU, one WAV per chapter + sentence timings.

Runs in its own venv (C:/a3work/venv_kokoro: onnxruntime-gpu + kokoro-onnx). The shared
Python's onnxruntime is CPU-only and the live stream imports from it, so that package is
never swapped under a running service.

    C:/a3work/venv_kokoro/Scripts/python.exe growth/explainer_kokoro.py \
        --script-dir C:/a3work/<slug>/script --out-dir C:/a3work/<slug>/audio \
        --models C:/a3work/kokoro_models --voice af_heart --speed 0.92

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


def sentences(text: str) -> list[str]:
    """Paragraph -> sentences. PURE."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", " ".join(text.split()))
    return [s for s in parts if any(ch.isalnum() for ch in s)]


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
    sess = ort.InferenceSession(str(models / "kokoro-v1.0.onnx"),
                                providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
    print("providers:", sess.get_providers(), flush=True)
    if "CUDAExecutionProvider" not in sess.get_providers() and not allow_cpu:
        raise SystemExit("CUDA provider not active - owner rule: GPU when it works")
    return Kokoro.from_session(sess, str(models / "voices-v1.0.bin"))


def voice_chapter(kokoro, text: str, voice: str, speed: float):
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
            for part in split_long(s):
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
    a = ap.parse_args(argv)
    import soundfile as sf
    a.out_dir.mkdir(parents=True, exist_ok=True)
    kokoro = load(a.models, a.allow_cpu)
    only = {int(x) for x in a.only.split(",") if x.strip()}
    t0 = time.time()
    for txt in sorted(a.script_dir.glob("[0-9][0-9].txt")):
        i = int(txt.stem)
        wav, js = a.out_dir / f"ch{i:02d}.wav", a.out_dir / f"ch{i:02d}.json"
        if (only and i not in only) or (not only and wav.exists() and js.exists()):
            continue
        audio, timings = voice_chapter(kokoro, txt.read_text(encoding="utf-8"), a.voice, a.speed)
        sf.write(wav, audio, RATE, subtype="PCM_16")
        js.write_text(json.dumps(timings, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"chapter {i}: {len(timings)} sentences, {len(audio) / RATE:.1f}s audio, "
              f"{time.time() - t0:.0f}s elapsed", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
