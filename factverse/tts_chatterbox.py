"""
Chatterbox voice (Resemble AI, MIT licence) for `tts_provider: chatterbox`
(spec ai-pulse-maic.md, "Voice v2").

torch is NOT a pipeline dependency: the model runs in its own interpreter, named by the
`chatterbox_python` setting (env CHATTERBOX_PYTHON), through
scripts/tts_chatterbox_worker.py. No interpreter, a crash, or a timeout -> None, and
ai_pipeline.synthesize_voice falls through to edge-tts (the free fallback).
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from factverse import config as fv

WORKER = Path(__file__).resolve().parent.parent / "scripts" / "tts_chatterbox_worker.py"
# Wall clock for one narration: CPU Chatterbox is slower than real time (see the spec's
# RTF column), so the cap is generous; the edge fallback still has time inside the job.
TIMEOUT_S = 2400


def python() -> str:
    return str(fv.setting("chatterbox_python", "") or "").strip()


def available() -> bool:
    py = python()
    return bool(py) and Path(py).exists() and WORKER.exists()


def job(text: str) -> dict:
    """The worker's job file. PURE (reads settings only)."""
    return {"text": str(text),
            "model": str(fv.setting("chatterbox_model", "original") or "original"),
            "exaggeration": float(fv.setting("chatterbox_exaggeration", 0.5) or 0.5),
            "cfg_weight": float(fv.setting("chatterbox_cfg", 0.5) or 0.5),
            "speed": float(fv.setting("chatterbox_speed", 1.0) or 1.0),
            "sentence_gap": float(fv.setting("chatterbox_sentence_gap", 0.22) or 0.22),
            "scene_gap": float(fv.setting("chatterbox_scene_gap", 0.45) or 0.45),
            "ffmpeg": fv.FFMPEG or "ffmpeg"}


def synth(text: str, out_wav: str) -> str | None:
    if not available():
        return None
    try:
        jf = Path(out_wav).with_suffix(".job.json")
        jf.write_text(json.dumps(job(text)), encoding="utf-8")
        r = subprocess.run([python(), str(WORKER), str(jf), str(out_wav)],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=TIMEOUT_S)
        if r.returncode == 0 and Path(out_wav).exists() and Path(out_wav).stat().st_size > 10000:
            print(f"   chatterbox: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ''}")
            return str(out_wav)
        print(f"   ⚠️ chatterbox failed (rc {r.returncode}): {r.stderr.strip()[-200:]}")
    except Exception as e:  # noqa: BLE001 - fail soft into edge
        print(f"   ⚠️ chatterbox unavailable: {str(e)[:120]}")
    return None
