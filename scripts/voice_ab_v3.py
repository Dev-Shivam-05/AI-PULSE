"""
Blind A/B for the quality-v3 voice (spec docs/spec/ai-pulse-quality-v3.md, "Voice").

Four takes of the SAME passage (output/voice_compare_v2): Chatterbox and edge Emma, each
raw and polished (factverse/voicepolish.py). The "raw" takes are loudness-matched to the
same -16 LUFS first, so louder never wins. Labels A-D are shuffled with a fixed seed; the
key is written to a separate file so a listener can judge before opening it.

  py -3 scripts/voice_ab_v3.py            -> output/quality_v3/voice_ab/{A,B,C,D}.wav,
                                             key.json, metrics.json
  <voice-lab python> scripts/voice_ab_v3.py utmos   -> adds predicted MOS to metrics.json

Measured per take: integrated LUFS, true peak, sibilance share (energy 5-9 kHz over the
whole band), noise floor in the quietest 3 % of 50 ms windows (the gaps; 10 % reached into quiet speech).
"""
from __future__ import annotations

import json
import random
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SRC = ROOT / "output" / "voice_compare_v2"
OUT = ROOT / "output" / "quality_v3" / "voice_ab"
TAKES = {"chatterbox_raw": "chatterbox_final.wav", "chatterbox_polished": "chatterbox_final.wav",
         "emma_raw": "edge_emma_+10.wav", "emma_polished": "edge_emma_+10.wav"}


def _ff(args: list[str]) -> str:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args], capture_output=True, text=True)
    return r.stderr


def loudness(path: Path) -> tuple[float, float]:
    e = _ff(["-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"])
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", e)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e)
    return float(i[-1]), float(tp[-1])


def band_rms(path: Path, lo: int | None, hi: int | None) -> float:
    f = []
    if lo:
        f.append(f"highpass=f={lo}:poles=2")
    if hi:
        f.append(f"lowpass=f={hi}:poles=2")
    e = _ff(["-i", str(path), "-af", ",".join(f + ["astats=metadata=0:measure_overall=RMS_level"]),
             "-f", "null", "-"])
    v = re.findall(r"RMS level dB:\s+(-?[\d.inf]+)", e)
    return float(v[-1]) if v and v[-1] not in ("-inf", "inf") else -120.0


def noise_floor(path: Path) -> float:
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar",
                          "16000", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    n = 800
    rms = np.sqrt(np.array([np.mean(x[i:i + n] ** 2) for i in range(0, len(x) - n, n)]) + 1e-12)
    q = np.sort(rms)[: max(1, len(rms) // 33)]   # quietest 3 %: the sentence gaps
    return round(float(20 * np.log10(np.mean(q))), 1)


def build() -> int:
    from factverse import voicepolish as vp
    OUT.mkdir(parents=True, exist_ok=True)
    names = list(TAKES)
    random.Random(20261205).shuffle(names)
    key, metrics = {}, {}
    for label, name in zip("ABCD", names):
        src, dst = SRC / TAKES[name], OUT / f"{label}.wav"
        if name.endswith("_polished"):
            if not vp.polish(str(src), str(dst)):
                return 1
        else:
            _ff(["-y", "-i", str(src), "-af", f"loudnorm=I={vp.TARGET_LUFS}:TP={vp.TARGET_TP}:LRA=11,"
                 f"aresample={vp.SAMPLE_RATE}", "-ac", "1", "-c:a", "pcm_s16le", str(dst)])
        key[label] = name
        lufs, tp = loudness(dst)
        full, sib = band_rms(dst, None, None), band_rms(dst, 5000, 9000)
        metrics[label] = {"lufs": round(lufs, 1), "true_peak_db": round(tp, 1),
                          "sibilance_db_vs_full": round(sib - full, 1), "noise_floor_db": noise_floor(dst)}
    (OUT / "key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")
    print(json.dumps(metrics, indent=1))
    return 0


def utmos() -> int:
    import numpy as np
    import torch
    m = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)
    metrics = json.loads((OUT / "metrics.json").read_text(encoding="utf-8"))
    for label in metrics:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(OUT / f"{label}.wav"), "-f", "f32le",
                              "-ac", "1", "-ar", "16000", "-"], capture_output=True).stdout
        x = np.frombuffer(raw, dtype=np.float32).copy()
        with torch.no_grad():
            metrics[label]["utmos"] = round(float(m(torch.from_numpy(x).unsqueeze(0), 16000).item()), 3)
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")
    print(json.dumps(metrics, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(utmos() if (sys.argv[1:] or [""])[0] == "utmos" else build())
