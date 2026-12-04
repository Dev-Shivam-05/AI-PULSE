"""
v3-CL: a clone's live stream — the live board (factverse/live_board.py) as a 1080p30 feed.

    python scripts/clone_live.py cl-space --preflight            # 20 s local encode + checks
    python scripts/clone_live.py cl-space --stream --hours 8      # goes LIVE (needs the key)

--preflight renders the board from the real feeds, encodes N seconds to a LOCAL .flv with
the exact live settings (live_preflight.py: 2 s GOP, CBR, AAC 44.1 kHz stereo), re-renders
the board half-way, and checks: the encoder keeps up, the YouTube ingest settings hold, and
the frame really CHANGES when the board file is replaced (a frozen board is a dead stream).
Nothing connects to YouTube. Report: output/<id>/live/preflight.json + board.png + frames.

--stream polls the feeds on their own intervals, re-renders the board every RENDER_S, and
streams it with a generated ambient bed (no third-party music) to
$YT_STREAM_URL/$<ID>_STREAM_KEY (e.g. CL_SPACE_STREAM_KEY). Sessions are capped below 12 h
because YouTube may not archive a longer stream (debate 2026-12-04, row 3). The key is never
printed. A clone without a live board (live_board = "") refuses to start.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RENDER_S = 10                 # the ISS moves ~76 km in 10 s: the map visibly advances
MAX_HOURS = 11.5              # < 12 h so the archive exists
INGEST = "rtmp://a.rtmp.youtube.com/live2"
# A quiet generated pad: three low sines with slow, unrelated swells. Generated, so it
# carries no licence; quiet, because the board is the content, not the music.
BED = ("aevalsrc='0.05*sin(2*PI*110*t)*(0.6+0.4*sin(2*PI*0.031*t))"
       "+0.04*sin(2*PI*164.81*t)*(0.6+0.4*sin(2*PI*0.047*t))"
       "+0.03*sin(2*PI*220*t)*(0.6+0.4*sin(2*PI*0.023*t))|"
       "0.05*sin(2*PI*110.5*t)*(0.6+0.4*sin(2*PI*0.029*t))"
       "+0.04*sin(2*PI*165.2*t)*(0.6+0.4*sin(2*PI*0.043*t))"
       "+0.03*sin(2*PI*220.4*t)*(0.6+0.4*sin(2*PI*0.021*t))':s=44100")


def stream_args(board: str, out: str, kbps: int, seconds: int | None, realtime: bool,
                ffmpeg: str = "ffmpeg") -> list:
    """Pure: the encoder command (tests assert the ingest settings on it)."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import live_preflight as lp
    p = lp.PROFILES["1080p30"]
    gop = p["fps"] * lp.KEYFRAME_S
    k = f"{kbps}k"
    args = [ffmpeg, "-hide_banner", "-nostats", "-y"]
    if realtime:
        args += ["-re"]
    # image2 + loop re-opens the file for every frame, so a replaced board.png is
    # picked up without restarting the encoder
    args += ["-f", "image2", "-loop", "1", "-framerate", str(p["fps"]), "-i", board,
             "-f", "lavfi", "-i", BED]
    if seconds:
        args += ["-t", str(seconds)]
    args += ["-map", "0:v", "-map", "1:a",
             "-vf", f"scale={p['w']}:{p['h']},format=yuv420p",
             "-c:v", "libx264", "-preset", lp.X264_PRESET, "-profile:v", "high",
             "-pix_fmt", "yuv420p", "-r", str(p["fps"]),
             "-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0",
             "-b:v", k, "-minrate", k, "-maxrate", k, "-bufsize", k,
             "-c:a", "aac", "-b:a", f"{lp.AUDIO_KBPS}k", "-ar", str(lp.AUDIO_HZ), "-ac", "2",
             "-progress", "pipe:1", "-f", "flv", out]
    return args


def redact(text: str, key: str) -> str:
    return text.replace(key, "***") if key else text


def _renderer(lb, feeds, board: str, stop: threading.Event, every: float = RENDER_S):
    while not stop.is_set():
        try:
            feeds.poll()
            lb.render(feeds, board)
        except Exception as exc:          # a bad frame must never end the stream
            print(f"  ⚠️ board render: {type(exc).__name__}")
        stop.wait(every)


def preflight(cid: str, seconds: int, kbps: int) -> int:
    from factverse import config as fv
    from factverse import live_board as lb
    sys.path.insert(0, str(ROOT / "scripts"))
    import live_preflight as lp
    out_dir = fv.OUTPUT / "live"
    out_dir.mkdir(parents=True, exist_ok=True)
    board = str(out_dir / "board.png")
    feeds = lb.Feeds()
    got = feeds.poll()
    lb.render(feeds, board)
    flv = str(fv.TEMP / "live_preflight.flv")
    stop = threading.Event()
    # re-render on a timer DURING the encode: the check below needs two different frames
    t = threading.Thread(target=_renderer, args=(lb, feeds, board, stop, max(2, seconds // 3)),
                         daemon=True)
    t.start()
    t0 = time.monotonic()
    r = subprocess.run(stream_args(board, flv, kbps, seconds, realtime=True, ffmpeg=fv.FFMPEG or "ffmpeg"),
                       capture_output=True, text=True, timeout=seconds * 6 + 60)
    stop.set()
    wall = time.monotonic() - t0
    progress = lp.parse_progress(r.stdout or "")
    pr = subprocess.run(lp.probe_args(flv, fv.FFPROBE or "ffprobe"), capture_output=True, text=True,
                        timeout=120)
    try:
        probe = json.loads(pr.stdout or "{}")
    except ValueError:
        probe = {}
    checks = [c for c in lp.evaluate(probe, progress, "1080p30", "pattern") if c[0] != "encoder speed >= 1.0x"]
    # -re clamps to real time: keeping up = the encode took no longer than its length
    checks.append(("keeps real time", wall <= seconds * 1.15 + 3, f"{wall:.1f} s for {seconds} s"))
    # two frames, early and late, must differ: the board file was replaced mid-stream
    fa, fb = str(out_dir / "frame_early.png"), str(out_dir / "frame_late.png")
    for ts, f in ((1, fa), (seconds - 1, fb)):
        subprocess.run([fv.FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-ss", str(ts), "-i", flv,
                        "-frames:v", "1", f], capture_output=True, timeout=60)
    changed = Path(fa).exists() and Path(fb).exists() and _differs(fa, fb)
    checks.append(("board updates while streaming", changed, "early vs late frame"))
    res = {"channel": cid, "feeds_ok": got, "feeds_total": len(lb.FEEDS), "seconds": seconds,
           "kbps": kbps, "checks": [{"check": c, "ok": bool(ok), "observed": str(obs)} for c, ok, obs in checks],
           "ok": all(ok for _, ok, _ in checks) and r.returncode == 0}
    (out_dir / "preflight.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    for c in res["checks"]:
        print(f"  {'PASS' if c['ok'] else 'FAIL'}  {c['check']:<32} {c['observed']}")
    print(f"  feeds fetched: {len(got)}/{len(lb.FEEDS)} {got}")
    print(f"  {'✅ preflight passed' if res['ok'] else '❌ preflight failed'} -> {out_dir / 'preflight.json'}")
    return 0 if res["ok"] else 1


def _differs(a: str, b: str) -> bool:
    from PIL import Image, ImageChops
    with Image.open(a) as x, Image.open(b) as y:
        return ImageChops.difference(x.convert("RGB"), y.convert("RGB")).getbbox() is not None


def stream(cid: str, hours: float, kbps: int) -> int:
    from factverse import config as fv
    from factverse import live_board as lb
    key_env = re.sub(r"[^A-Z0-9]", "_", cid.upper()) + "_STREAM_KEY"
    key = os.environ.get(key_env, "").strip()
    if not key:
        print(f"  ❌ {key_env} is not set — nothing to stream to.")
        return 2
    url = os.environ.get("YT_STREAM_URL", INGEST).rstrip("/")
    hours = min(float(hours), MAX_HOURS)
    out_dir = fv.TEMP / "live"
    out_dir.mkdir(parents=True, exist_ok=True)
    board = str(out_dir / "board.png")
    feeds = lb.Feeds()
    feeds.poll()
    lb.render(feeds, board)
    stop = threading.Event()
    threading.Thread(target=_renderer, args=(lb, feeds, board, stop), daemon=True).start()
    print(f"  🔴 {fv.CHANNEL_NAME}: streaming the board for {hours:g} h")
    try:
        r = subprocess.run(stream_args(board, f"{url}/{key}", kbps, int(hours * 3600), True,
                                       fv.FFMPEG or "ffmpeg"),
                           capture_output=True, text=True, timeout=int(hours * 3600) + 600)
        tail = redact((r.stderr or "")[-1500:], key)
        (fv.LOGS / "clone_live.log").write_text(tail, encoding="utf-8")
        print(f"  ffmpeg exit {r.returncode}")
        return r.returncode
    except subprocess.TimeoutExpired:
        return 1
    finally:
        stop.set()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="clone live board")
    ap.add_argument("channel")
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--stream", action="store_true")
    ap.add_argument("--seconds", type=int, default=20)
    ap.add_argument("--hours", type=float, default=8.0)
    # default = the spec §5 number in live_preflight.PROFILES (14 Mbps at 1080p30)
    ap.add_argument("--kbps", type=int, default=14000)
    a = ap.parse_args(argv)
    os.environ["FV_CHANNEL"] = a.channel          # BEFORE any factverse import
    sys.path.insert(0, str(ROOT))
    from factverse import config as fv
    if str(fv.setting("live_board", "") or "") != "space":
        print(f"  ⛔ {a.channel} has no live board (debate 2026-12-04: live for space only).")
        return 3
    if a.stream:
        return stream(a.channel, a.hours, a.kbps)
    return preflight(a.channel, a.seconds, a.kbps)


if __name__ == "__main__":
    sys.exit(main())
