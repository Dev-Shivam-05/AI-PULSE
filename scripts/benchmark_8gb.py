"""A2 Track 2 ("Will It Run on 8GB?"): a measured, reproducible GPU test with a JSON evidence file.

    py -3 scripts/benchmark_8gb.py whisper --model large-v3 --compute float16 \
        --audio <file.wav> --reference <transcript.txt>
    py -3 scripts/benchmark_8gb.py preflight --need-vram-gb 5.5

Only TRUSTED runtimes run here (docs/strategy/MONETIZATION-1206.md section 4A): today
faster-whisper (CTranslate2 weights from its own publisher). llama.cpp joins once a pinned
release + SHA-256 is recorded. Never a trending repo, never pickle weights, never
trust_remote_code, never a model-written command.

Preflight refuses (and still writes the manifest, status REFUSED, with the reason) when:
- free VRAM is below what the model needs: this GPU is shared with the owner's other services,
  and a test on a crowded card measures the wrong thing;
- free commit memory is below COMMIT_MIN_GB: Radar Live dies when commit runs out (CLAUDE.md);
- the worker would inherit a credential: the worker is a child process started with a clean
  environment (no YT_/GEMINI/GROQ/... variables) in a scratch folder.
Every number the video shows comes from the manifest; a missing value is "Not measured".
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT_DIR = BASE / "state" / "benchmarks"
COMMIT_MIN_GB = 4.0
WARMUP, RUNS = 1, 3
SECRET_ENV = re.compile(r"(TOKEN|SECRET|KEY|PASSWORD|STREAM|OAUTH|CREDENTIAL|GEMINI|GROQ|PEXELS|YT_)", re.I)
ALLOWED_RUNTIMES = {"whisper": "faster_whisper"}


def gpu_state() -> dict:
    """nvidia-smi: name, driver, total/used/free MiB. {} when no NVIDIA GPU answers."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.used,memory.free",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=15)
        name, drv, tot, used, free = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
        return {"name": name, "driver": drv, "total_mib": int(tot), "used_mib": int(used), "free_mib": int(free)}
    except Exception:
        return {}


def free_commit_gb() -> float | None:
    """Windows free commit (FreeVirtualMemory) in GB; None elsewhere or on error."""
    if os.name != "nt":
        return None
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "(Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory"],
                           capture_output=True, text=True, timeout=30)
        return int(r.stdout.strip()) / 1024 / 1024
    except Exception:
        return None


def clean_env(env: dict) -> dict:
    """The worker's environment: everything except credential-looking variables. PURE."""
    return {k: v for k, v in env.items() if not SECRET_ENV.search(k)}


def preflight(need_vram_gb: float, gpu: dict, commit_gb: float | None) -> list[str]:
    """Reasons to refuse; [] = go. PURE."""
    reasons = []
    if not gpu:
        reasons.append("no NVIDIA GPU answered nvidia-smi")
    elif gpu["free_mib"] / 1024 < need_vram_gb:
        reasons.append(f"free VRAM {gpu['free_mib'] / 1024:.1f} GB < {need_vram_gb:.1f} GB needed "
                       f"({gpu['used_mib'] / 1024:.1f} GB in use by other processes)")
    if commit_gb is not None and commit_gb < COMMIT_MIN_GB:
        reasons.append(f"free commit {commit_gb:.1f} GB < {COMMIT_MIN_GB:.1f} GB")
    return reasons


def wer(ref: str, hyp: str) -> float:
    """Word error rate (Levenshtein over lower-cased words without punctuation). PURE."""
    norm = lambda t: re.sub(r"[^\w\s']", " ", t.lower()).split()  # noqa: E731
    r, h = norm(ref), norm(hyp)
    if not r:
        return 0.0 if not h else 1.0
    prev = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        cur = [i] + [0] * len(h)
        for j, hw in enumerate(h, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (rw != hw))
        prev = cur
    return prev[-1] / len(r)


def summarize(values: list[float]) -> dict:
    """Median / min / max of the measured runs. PURE."""
    v = sorted(values)
    if not v:
        return {"median": None, "min": None, "max": None}
    mid = v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2
    return {"median": round(mid, 3), "min": round(v[0], 3), "max": round(v[-1], 3)}


class VramPeak(threading.Thread):
    """Polls nvidia-smi every 0.5 s; peak used MiB above the baseline taken at start."""
    def __init__(self):
        super().__init__(daemon=True)
        self.base = gpu_state().get("used_mib", 0)
        self.peak = self.base
        self._stop = threading.Event()

    def run(self):
        while not self._stop.is_set():
            self.peak = max(self.peak, gpu_state().get("used_mib", 0))
            time.sleep(0.5)

    def stop(self) -> int:
        self._stop.set()
        self.join(timeout=5)
        return max(0, self.peak - self.base)


WHISPER_WORKER = r'''
import json, sys, time
from faster_whisper import WhisperModel
import faster_whisper, ctranslate2
a = json.loads(sys.argv[1])
t0 = time.perf_counter()
m = WhisperModel(a["model"], device="cuda", compute_type=a["compute"])
load_s = time.perf_counter() - t0
runs = []
for k in range(a["warmup"] + a["runs"]):
    t = time.perf_counter()
    segs, info = m.transcribe(a["audio"], beam_size=5, language="en")
    text = " ".join(s.text.strip() for s in segs)
    runs.append({"seconds": time.perf_counter() - t, "text": text, "duration": info.duration})
print(json.dumps({"load_s": load_s, "runs": runs, "faster_whisper": faster_whisper.__version__,
                  "ctranslate2": ctranslate2.__version__}))
'''


def bench_whisper(a) -> dict:
    run_id = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    gpu, commit = gpu_state(), free_commit_gb()
    man = {"series": "Will It Run on 8GB?", "kind": "whisper", "run_id": run_id,
           "model": a.model, "compute_type": a.compute, "beam_size": 5, "language": "en",
           "warmup": WARMUP, "measured_runs": RUNS, "gpu": gpu,
           "free_commit_gb_at_start": None if commit is None else round(commit, 2),
           "audio": Path(a.audio).name, "status": "REFUSED", "reasons": []}
    man["reasons"] = preflight(a.need_vram_gb, gpu, commit)
    if not man["reasons"]:
        args = json.dumps({"model": a.model, "compute": a.compute, "audio": str(Path(a.audio).resolve()),
                           "warmup": WARMUP, "runs": RUNS})
        peak = VramPeak()
        peak.start()
        with tempfile.TemporaryDirectory() as scratch:
            r = subprocess.run([sys.executable, "-I", "-c", WHISPER_WORKER, args], cwd=scratch,
                               env=clean_env(dict(os.environ)), capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=3600)
        man["vram_peak_mib_above_baseline"] = peak.stop()
        if r.returncode:
            man["status"], man["reasons"] = "FAILED", [r.stderr[-800:]]
        else:
            out = json.loads(r.stdout.strip().splitlines()[-1])
            ref = Path(a.reference).read_text(encoding="utf-8") if a.reference else ""
            measured = out["runs"][WARMUP:]
            dur = measured[0]["duration"] if measured else 0
            man.update({
                "status": "MEASURED", "load_s": round(out["load_s"], 2),
                "runtime": {"faster_whisper": out["faster_whisper"], "ctranslate2": out["ctranslate2"]},
                "audio_seconds": round(dur, 2),
                "transcribe_s": summarize([x["seconds"] for x in measured]),
                "real_time_factor": summarize([x["seconds"] / dur for x in measured]) if dur else None,
                "wer": round(wer(ref, measured[-1]["text"]), 4) if ref and measured else None,
                "sample_text": measured[-1]["text"][:400] if measured else "",
            })
    dest = OUT_DIR / f"whisper-{a.model}-{a.compute}" / f"{run_id}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(man, indent=2), encoding="utf-8")
    print(f"{man['status']}: {dest}" + (f" - {'; '.join(man['reasons'])}" if man["reasons"] else ""))
    return man


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("whisper")
    w.add_argument("--model", default="large-v3")
    w.add_argument("--compute", default="float16", choices=("float16", "int8_float16", "int8"))
    w.add_argument("--audio", required=True)
    w.add_argument("--reference", default="")
    w.add_argument("--need-vram-gb", type=float, default=5.5)
    p = sub.add_parser("preflight")
    p.add_argument("--need-vram-gb", type=float, default=7.0)
    a = ap.parse_args(argv)
    if a.cmd == "preflight":
        gpu, commit = gpu_state(), free_commit_gb()
        reasons = preflight(a.need_vram_gb, gpu, commit)
        print(json.dumps({"gpu": gpu, "free_commit_gb": commit, "go": not reasons, "reasons": reasons}, indent=2))
        return 0 if not reasons else 2
    man = bench_whisper(a)
    return 0 if man["status"] == "MEASURED" else 2


if __name__ == "__main__":
    sys.exit(main())
