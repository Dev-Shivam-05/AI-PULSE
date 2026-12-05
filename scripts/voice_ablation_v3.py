"""
Ablation of the voice polish chain (spec docs/spec/ai-pulse-quality-v3.md, V5): which step
costs predicted MOS? Each variant removes one step from the first chain (which had a de-esser
and a compressor) and is scored with UTMOS-22.

  py -3 scripts/voice_ablation_v3.py make                 (system Python: ffmpeg only)
  <voice-lab python> scripts/voice_ablation_v3.py score   (needs torch; set TORCH_HOME to a
                                                            cache that already holds UTMOS)

Inputs are the two takes in output/voice_compare_v2/. Output: output/quality_v3/voice_ab/ablation/.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output" / "quality_v3" / "voice_ab" / "ablation"
SRC = {"emma": ROOT / "output" / "voice_compare_v2" / "edge_emma_+10.wav",
       "cb": ROOT / "output" / "voice_compare_v2" / "chatterbox_final.wav"}

# the first chain's two removed steps, kept here so the ablation can be re-run
FIRST_DEESS = "deesser=i=0.6:m=0.5:f=0.5:s=o"
FIRST_COMPRESS = "acompressor=threshold=-20dB:ratio=2.5:attack=8:release=150:makeup=1.5"
DENOISE = "afftdn=nr=12:nf=-50:tn=1"

VARIANTS = {
    "first": {"deess": FIRST_DEESS, "comp": FIRST_COMPRESS},
    "no_deess": {"comp": FIRST_COMPRESS},
    "no_comp": {"deess": FIRST_DEESS},
    "no_denoise": {"deess": FIRST_DEESS, "comp": FIRST_COMPRESS, "denoise": "anull"},
    "final": {},
}


def make() -> int:
    sys.path.insert(0, str(ROOT))
    from factverse import voicepolish as vp
    OUT.mkdir(parents=True, exist_ok=True)
    base_chain = vp.chain
    for vname, v in VARIANTS.items():
        extra = ",".join(x for x in (v.get("deess"), v.get("comp")) if x)
        den = v.get("denoise")

        def chain(_extra=extra, _den=den):
            c = base_chain()
            if _den:
                c = c.replace(DENOISE, _den)
            return c + ("," + _extra if _extra else "")
        vp.chain = chain
        for sname, src in SRC.items():
            dst = OUT / f"{sname}_{vname}.wav"
            if not vp.polish(str(src), str(dst)):
                print("failed:", dst)
                return 1
    vp.chain = base_chain
    return 0


def score() -> int:
    import numpy as np
    import torch
    m = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)
    res = {}
    for f in sorted(OUT.glob("*.wav")):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-f", "f32le", "-ac", "1",
                              "-ar", "16000", "-"], capture_output=True).stdout
        x = np.frombuffer(raw, dtype=np.float32).copy()
        with torch.no_grad():
            res[f.stem] = round(float(m(torch.from_numpy(x).unsqueeze(0), 16000).item()), 3)
    (OUT / "utmos.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(make() if (sys.argv[1:] or [""])[0] == "make" else score())
