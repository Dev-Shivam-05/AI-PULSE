"""
Chatterbox narration worker (spec ai-pulse-maic.md, "Voice v2"). Runs in its OWN Python
(the one in `chatterbox_python`, which has torch + chatterbox-tts), never imported by
the pipeline: factverse/tts_chatterbox.py calls it as a subprocess, so torch's ~2 GB
lives only as long as one narration and the daily run's Python stays torch-free.

    <chatterbox python> scripts/tts_chatterbox_worker.py job.json out.wav

job.json: {"text", "model": "turbo"|"original", "exaggeration", "cfg_weight",
           "speed", "sentence_gap", "scene_gap", "ffmpeg"}
Scenes are separated by " . . . " (ai_pipeline's narration join). Each sentence is
generated on its own (long inputs drift), its leading/trailing silence trimmed, and a
breath-length pause put back: `sentence_gap` between sentences, `scene_gap` between
scenes. Then one time-stretch to `speed` (pitch kept) and loudness to -18 LUFS.
Exit code 0 = out.wav written.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time

import numpy as np


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 1]


def scenes(text: str) -> list[str]:
    return [s.strip() for s in text.split(" . . . ") if s.strip()]


def trim(x: np.ndarray, sr: int, floor_db: float = -42.0, keep: float = 0.04) -> np.ndarray:
    """Drop leading/trailing silence below floor_db (relative to the peak), keeping
    `keep` s so word onsets/decays are not clipped."""
    if not len(x):
        return x
    peak = float(np.max(np.abs(x))) or 1.0
    n = int(sr * 0.01)
    lvl = [20 * np.log10(np.sqrt(np.mean(x[i:i + n] ** 2)) / peak + 1e-9) for i in range(0, len(x), n)]
    on = [i for i, v in enumerate(lvl) if v > floor_db]
    if not on:
        return x
    a = max(0, on[0] * n - int(keep * sr))
    b = min(len(x), (on[-1] + 1) * n + int(keep * sr))
    return x[a:b]


def main() -> int:
    job = json.loads(open(sys.argv[1], encoding="utf-8").read())
    out = sys.argv[2]
    import torch
    torch.set_num_threads(max(1, os.cpu_count() or 4))
    if job.get("model", "turbo") == "turbo":
        from chatterbox.tts_turbo import ChatterboxTurboTTS as M
        kw = {}
    else:
        from chatterbox.tts import ChatterboxTTS as M
        kw = {"exaggeration": float(job.get("exaggeration", 0.5)),
              "cfg_weight": float(job.get("cfg_weight", 0.5))}
    t0 = time.time()
    model = M.from_pretrained(device="cuda" if torch.cuda.is_available() and job.get("gpu") else "cpu")
    sr = model.sr
    sgap = np.zeros(int(sr * float(job.get("sentence_gap", 0.16))), dtype=np.float32)
    cgap = np.zeros(int(sr * float(job.get("scene_gap", 0.45))), dtype=np.float32)
    parts = []
    for si, sc in enumerate(scenes(job["text"])):
        if si:
            parts.append(cgap)
        for k, s in enumerate(sentences(sc) or [sc]):
            if k:
                parts.append(sgap)
            with torch.inference_mode():
                w = model.generate(s, **kw)
            parts.append(trim(w.squeeze(0).cpu().numpy().astype(np.float32), sr))
    audio = np.concatenate(parts) if parts else np.zeros(sr, dtype=np.float32)
    raw = out + ".raw.wav"
    import soundfile as sf
    sf.write(raw, audio, sr)
    speed = float(job.get("speed", 1.0))
    af = (f"atempo={speed:.3f}," if abs(speed - 1.0) > 1e-3 else "") + "loudnorm=I=-18:TP=-1.5:LRA=11"
    r = subprocess.run([job.get("ffmpeg") or "ffmpeg", "-y", "-loglevel", "error", "-i", raw,
                        "-af", af, "-ar", "24000", "-ac", "1", out])
    os.remove(raw)
    print(json.dumps({"seconds": round(len(audio) / sr / speed, 2),
                      "compute_s": round(time.time() - t0, 1)}))
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
