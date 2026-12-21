"""v3-CL.5: render ONE clone video on this PC and upload it with that channel's own token.

    py -3 scripts/clone_run.py cl-space                 # long-form + the channel's Shorts
    py -3 scripts/clone_run.py cl-space --shorts 1      # long-form + one Short
    py -3 scripts/clone_run.py cl-space --check         # preconditions only, renders nothing

Every upload is PRIVATE. When channels/<id>.json says "upload_privacy": "schedule", the release
gate (scripts/clone_release.py) then gives what passed its fact and frame checks a publish time
(spec docs/spec/v3-CL.6-release-gate.md).

What it guards, because this PC also carries a live stream and other work:
  - one clone render at a time (a lock file outside the repo);
  - the AI desk's own RAM rule (3 GB free RAM, 4 GB free commit): it waits, then gives up;
  - the channel's keys come from channels/<id>/.env and ToolDojo's keys in <repo>/.env are
    blanked, so a clone can never spend ToolDojo's quota or see its stream key.

Exit codes: 0 done, 1 the pipeline produced nothing, 2 bad usage, 3 the channel is not ready
(an owner step), 4 the machine was too busy.
"""
import argparse
import ctypes
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "ai_desk"))
from nightly import memory_gb, ram_ok  # noqa: E402 — one RAM rule for the whole desk

CLONES = ("cl-space", "cl-history", "cl-world")
STATE_DIR = Path.home() / "AI-PULSE-desk"
LOCK = STATE_DIR / "render.lock"
SHARED_OLLAMA = Path.home() / ".claude-os" / "secrets" / "aaziko-ollama.env"
# ToolDojo's secrets in <repo>/.env: config.py only fills what is missing, so an empty value
# set first is what keeps them out of a clone's process
TOOLDOJO_ONLY = ("GEMINI_API_KEY", "PEXELS_API_KEY", "YT_STREAM_KEY", "YT_STREAM_URL")


def read_env_file(path: Path) -> dict:
    out = {}
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def channel_env(cid: str, base: dict, own: dict) -> dict:
    """Pure: the environment a clone's process runs in. Its own file wins over everything."""
    env = dict(base)
    for k in TOOLDOJO_ONLY:
        env[k] = ""
    env.update({k: v for k, v in own.items() if v})
    env["FV_CHANNEL"] = cid
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def uses_ollama(cid: str, root: Path = ROOT) -> bool:
    try:
        cfg = json.loads((root / "channels" / f"{cid}.json").read_text(encoding="utf-8"))
        chain = [cfg.get("llm_provider")] + list(cfg.get("llm_fallback") or [])
    except (OSError, ValueError, TypeError, AttributeError):
        return cid == "cl-world"
    return "ollama" in chain


def own_keys(cid: str, root: Path = ROOT, shared: Path = SHARED_OLLAMA) -> dict:
    """The channel's keys. A channel that writes with the shared Ollama server (first or as a
    fallback) needs its address and key from the secrets file: they are not in the Windows
    environment a scheduled task gets."""
    keys = read_env_file(shared) if uses_ollama(cid, root) else {}
    keys.update(read_env_file(root / "channels" / cid / ".env"))
    return keys


def missing_steps(cid: str, root: Path = ROOT) -> list:
    """The owner/setup steps still open for this channel (empty = ready to render+upload)."""
    d = root / "channels" / cid
    out = []
    if not (d / "client_secret.json").exists():
        out.append(f"channels/{cid}/client_secret.json (Cloud project + Desktop OAuth client)")
    if not (d / "youtube_token.pickle").exists():
        out.append(f"channels/{cid}/youtube_token.pickle (run the token step)")
    return out


def _pid_alive(pid: int) -> bool:
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)   # QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return code.value == 259                                     # STILL_ACTIVE


def take_lock(path: Path = LOCK, alive=_pid_alive) -> bool:
    """One render at a time. A lock whose process is gone (power cut) is taken over."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                pid = int(path.read_text().strip() or "0")
            except (OSError, ValueError):
                pid = 0
            if pid and alive(pid):
                return False
            path.unlink(missing_ok=True)
    return False


def wait_until(ready, minutes: float, every_s: int = 300, sleep=time.sleep, clock=time.monotonic):
    """Call ready() -> (ok, why) until it is ok or the minutes are spent."""
    end = clock() + minutes * 60
    while True:
        ok, why = ready()
        if ok or clock() >= end:
            return ok, why
        print(f"  ⏳ waiting: {why}", flush=True)
        sleep(every_s)


def heal_temp(cid: str, root: Path = ROOT) -> None:
    """temp/<id> may be a junction to a faster disk whose target was cleaned away
    (WinError 183 in config.py on 2026-12-04): recreate the target."""
    p = root / "temp" / cid
    try:
        if not p.exists() and os.path.lexists(p):
            target = os.readlink(p)
            os.makedirs(target.removeprefix("\\\\?\\"), exist_ok=True)
    except OSError as exc:
        print(f"  ⚠️ temp/{cid}: {exc}")


def nvenc_available() -> bool:
    try:
        r = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=20)
        return r.returncode == 0 and "GPU" in r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


MAX_ATTEMPTS = 3        # the pipeline's own MAX_DAY_ATTEMPTS


# each of these is decided before anything is rendered or uploaded, so a retry costs a few
# model calls and can never publish a second copy
RETRY_STATUSES = ("FACTCHECK_BLOCKED", "POLICY_BLOCKED", "ADVICE_BLOCKED", "NO_SCRIPT")


def run_with_retries(run_once, last_status, attempts: int = MAX_ATTEMPTS):
    """A forced format has no fallback inside the pipeline, so one blocked script would cost the
    day."""
    for n in range(1, attempts + 1):
        res = run_once()
        status = None if res else last_status()
        if res or n == attempts or status not in RETRY_STATUSES:
            return res
        print(f"  ↪️  script stopped ({status}) — attempt {n + 1} of {attempts}", flush=True)
    return None


def release_after(gate_dir: Path, url) -> None:
    """Gate this run's uploads. A failure here leaves them private and is only printed."""
    vid = str(url or "").rsplit("v=", 1)[-1].split("&")[0].rsplit("/", 1)[-1]
    record = gate_dir / f"{vid}.json"
    if not url or not record.exists():
        print("  ⚠️ no gate record for this run — everything stays private")
        return
    try:
        import clone_release as release_cli
        release_cli.gate_and_release(record)
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ release step failed ({type(e).__name__}: {str(e)[:200]}) — private")


def remember() -> None:
    """Rewrite this channel's memory from its own records (switch `topic_supply`). Never raises."""
    try:
        from factverse import clone_memory
        clone_memory.main()
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ channel memory not updated ({type(e).__name__})")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="render + upload one clone video")
    ap.add_argument("channel", choices=CLONES)
    ap.add_argument("--shorts", type=int, default=None, help="Shorts to make (default: channel file)")
    ap.add_argument("--wait-minutes", type=float, default=90.0)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="render even if today's slot already has a scheduled video")
    a = ap.parse_args(argv)
    cid = a.channel

    gaps = missing_steps(cid)
    if gaps:
        print(f"  ⛔ {cid} is not ready. Missing:")
        for g in gaps:
            print(f"     - {g}")
        print("     See docs/CLONES-WORLD-RUNBOOK.md")
        return 3
    env = channel_env(cid, dict(os.environ), own_keys(cid))
    if a.shorts is not None:
        env["SHORTS_PER_DAY"] = str(max(0, a.shorts))
    if nvenc_available():
        env.setdefault("FV_ENCODER", "nvenc")
    ok, why = ram_ok(memory_gb())
    if a.check:
        print(f"  ✅ {cid} has its OAuth client and token. Memory: {why}. "
              f"Encoder: {env.get('FV_ENCODER', 'libx264')}.")
        return 0

    ok, why = wait_until(lambda: ram_ok(memory_gb()), a.wait_minutes)
    if not ok:
        print(f"  ⛔ not rendering: {why}")
        return 4
    ok, why = wait_until(lambda: (take_lock(), "another clone render holds the lock"), a.wait_minutes)
    if not ok:
        print(f"  ⛔ not rendering: {why}")
        return 4
    try:
        heal_temp(cid)
        os.environ.clear()
        os.environ.update(env)                      # BEFORE any factverse import
        sys.path.insert(0, str(ROOT))
        os.chdir(ROOT)
        from factverse import clone_ops, clone_release, scheduling
        from factverse import ai_pipeline as pipeline
        from factverse import config as fv
        mode = ("PRIVATE, then the release gate" if clone_ops.armed() else "PRIVATE")
        day = scheduling.long_slot()[:10]
        held = clone_release.scheduled_long(clone_release.read_log(), day)
        if held and not a.force:
            print(f"  ⏭️ {held} is already scheduled for {day} — nothing to render (--force to "
                  f"render anyway)")
            return 0
        print(f"  ▶ {cid} {dt.datetime.now():%Y-%m-%d %H:%M} — uploads will be {mode}", flush=True)
        res = run_with_retries(
            lambda: pipeline.run(publish=True, force_format="evergreen"),
            lambda: (pipeline.learn.read_runs(pipeline.RUNS_LOG) or [{}])[-1].get("status"))
        if not res:
            remember()
            return 1
        print("  RESULT " + json.dumps(
            {"channel": cid, "mode": mode, "status": res.get("status"),
             "youtube_url": res.get("youtube_url"), "shorts": res.get("youtube_shorts")},
            ensure_ascii=False, default=str))
        release_after(fv.OUTPUT / "gate", res.get("youtube_url"))
        remember()
        return 0
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
