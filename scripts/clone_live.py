"""
v3-CL / v3-CL.5: a clone's live stream (spec docs/spec/v3-CL.5-clone-schedule-live.md).

    python scripts/clone_live.py cl-space --preflight                  # local encode + checks
    python scripts/clone_live.py cl-space --stream --minutes 5 --privacy unlisted   # live test
    python scripts/clone_live.py cl-space --stream --hours 11.5 --privacy public    # board session
    python scripts/clone_live.py cl-history --marathon --hours 11.5 --privacy public # own-video replay

Sources: the space channel's data board (factverse/live_board.py), or a "marathon" that replays
the channel's OWN videos that are already public, labelled REPLAY.

--stream / --marathon use the channel's own token: they create or reuse its encoder stream and a
broadcast (auto-stop off, DVR on), restart the encoder if it dies, check the PUBLIC watch page,
and end the broadcast at the end so the archive exists. Sessions are capped below 12 h because
a longer stream may not be archived. The stream key stays in memory and is never printed.

--preflight encodes the board to a LOCAL .flv with the live settings and checks it. Nothing
connects to YouTube.
"""
import argparse
import collections
import datetime as dt
import json
import os
import pickle
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RENDER_S = 10                 # the ISS moves ~76 km in 10 s: the map visibly advances
MAX_HOURS = 11.5              # < 12 h so the archive exists
LIVE_KBPS = 6000              # spec v3-CL.5: the upload line is shared with ToolDojo's stream
CHECK_S = 300                 # spec v3-CL.5: public-page check interval
RESTART_WAIT_S = 15
FAST_DEATH_S = 120            # an encoder that dies sooner than this is not "running"
MAX_FAST_DEATHS = 5
MARATHON_MIN_HOURS = 3.0      # spec v3-CL.5: less than this is a short loop, not a marathon
# A quiet generated pad: three low sines with slow, unrelated swells. Generated, so it
# carries no licence; quiet, because the board is the content, not the music.
BED = ("aevalsrc='0.05*sin(2*PI*110*t)*(0.6+0.4*sin(2*PI*0.031*t))"
       "+0.04*sin(2*PI*164.81*t)*(0.6+0.4*sin(2*PI*0.047*t))"
       "+0.03*sin(2*PI*220*t)*(0.6+0.4*sin(2*PI*0.023*t))|"
       "0.05*sin(2*PI*110.5*t)*(0.6+0.4*sin(2*PI*0.029*t))"
       "+0.04*sin(2*PI*165.2*t)*(0.6+0.4*sin(2*PI*0.043*t))"
       "+0.03*sin(2*PI*220.4*t)*(0.6+0.4*sin(2*PI*0.021*t))':s=44100")


def stream_args(board: str, out: str, kbps: int, seconds: int | None, realtime: bool,
                ffmpeg: str = "ffmpeg", encoder: str = "libx264") -> list:
    """Pure: the encoder command (tests assert the ingest settings on it). "nvenc" keeps a
    12 h board off the CPU, which this PC shares with ToolDojo's live."""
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
    codec = (["-c:v", "h264_nvenc", "-rc", "cbr", "-no-scenecut", "1", "-forced-idr", "1"]
             if encoder == "nvenc" else
             ["-c:v", "libx264", "-preset", lp.X264_PRESET, "-sc_threshold", "0"])
    args += ["-map", "0:v", "-map", "1:a",
             "-vf", f"scale={p['w']}:{p['h']},format=yuv420p",
             *codec, "-profile:v", "high",
             "-pix_fmt", "yuv420p", "-r", str(p["fps"]),
             "-g", str(gop), "-keyint_min", str(gop),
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
    r = subprocess.run(stream_args(board, flv, kbps, seconds, realtime=True, ffmpeg=fv.FFMPEG or "ffmpeg",
                                   encoder=os.environ.get("FV_ENCODER", "")),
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


def marathon_args(playlist: str, out: str, kbps: int, seconds: int, encoder: str = "libx264",
                  label: str = "REPLAY", font: str = "assets/fonts/Inter-Black.ttf",
                  ffmpeg: str = "ffmpeg") -> list:
    """Pure: loop the channel's own videos with the live ingest settings and a REPLAY label."""
    k = f"{kbps}k"
    text = "".join(c for c in label if c.isalnum() or c in " .-")
    vf = ("scale=1920:1080:force_original_aspect_ratio=decrease,"
          "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p,"
          f"drawtext=fontfile={font}:text='{text}':x=w-tw-32:y=32:fontsize=30:"
          "fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=12")
    codec = (["-c:v", "h264_nvenc", "-rc", "cbr", "-no-scenecut", "1", "-forced-idr", "1"]
             if encoder == "nvenc" else
             ["-c:v", "libx264", "-preset", "veryfast", "-sc_threshold", "0"])
    return [ffmpeg, "-hide_banner", "-loglevel", "warning", "-nostats", "-y", "-re",
            "-stream_loop", "-1", "-f", "concat", "-safe", "0", "-i", playlist,
            "-t", str(seconds), "-map", "0:v:0", "-map", "0:a:0", "-vf", vf, *codec,
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "60", "-keyint_min", "60",
            "-b:v", k, "-maxrate", k, "-bufsize", k,
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-f", "flv", out]


def concat_list(paths: list) -> str:
    """ffmpeg concat-demuxer list. A quote in a path closes and reopens the quoted string."""
    return "".join("file '%s'\n" % str(p).replace("\\", "/").replace("'", "'\\''") for p in paths)


def public_library(log: list, statuses: dict, root: Path) -> list:
    """[(local file, title)] of the long videos that are PUBLIC on YouTube right now and still on
    disk. Pure. A private or scheduled upload is never replayed: going public is the owner's call."""
    out = []
    for e in log:
        url = str((e or {}).get("youtube_url") or "")
        vid = url.split("v=")[-1].split("&")[0] if "v=" in url else ""
        rel = str((e or {}).get("video") or "")
        if not vid or not rel or statuses.get(vid) != "public":
            continue
        path = Path(rel) if Path(rel).is_absolute() else root / rel
        if path.exists():
            out.append((path, str(e.get("title") or "")))
    return out


def keep_encoder(command: list, key: str, seconds: float, on_check=None, popen=subprocess.Popen,
                 clock=time.monotonic, sleep=time.sleep, check_s: float = CHECK_S,
                 rebuild=None) -> dict:
    """Run the encoder until `seconds` are up, restarting it if it dies. Gives up after
    MAX_FAST_DEATHS short lives in a row. `rebuild(left)` returns a command for the time left."""
    end = clock() + seconds
    starts, fast, tail = 0, 0, collections.deque(maxlen=40)
    while clock() < end - 5:
        proc = popen(rebuild(int(end - clock())) if rebuild else command,
                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                     errors="replace")
        starts += 1
        born, last_check = clock(), clock()
        if proc.stderr is not None:
            threading.Thread(target=lambda p=proc: tail.extend(redact(x.rstrip(), key) for x in p.stderr),
                             daemon=True).start()
        while proc.poll() is None:
            sleep(5)
            if clock() >= end + 60:          # -t should have ended it
                proc.kill()
                break
            if on_check and clock() - last_check >= check_s:
                last_check = clock()
                on_check()
        if clock() >= end - 5:
            return {"ok": True, "starts": starts, "tail": list(tail)}
        fast = fast + 1 if clock() - born < FAST_DEATH_S else 0
        print(f"  ⚠️ encoder stopped after {clock() - born:.0f} s (exit {proc.poll()})", flush=True)
        if fast >= MAX_FAST_DEATHS:
            return {"ok": False, "starts": starts, "tail": list(tail)}
        sleep(RESTART_WAIT_S)
    return {"ok": True, "starts": starts, "tail": list(tail)}


def _youtube(fv):
    """The channel's own API client (channels/<id>/youtube_token.pickle)."""
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    tok = fv.DATA / "youtube_token.pickle"
    creds = pickle.loads(tok.read_bytes())
    if not creds.valid and creds.refresh_token:
        creds.refresh(Request())
        tok.write_bytes(pickle.dumps(creds))
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _statuses(yt, log: list) -> dict:
    ids = [str(e.get("youtube_url") or "").split("v=")[-1] for e in log if "v=" in str(e.get("youtube_url") or "")]
    out = {}
    for i in range(0, len(ids), 50):
        r = yt.videos().list(part="status", id=",".join(ids[i:i + 50])).execute()
        out.update({v["id"]: (v.get("status") or {}).get("privacyStatus") for v in r.get("items", [])})
    return out


def _live_text(fv, kind: str) -> tuple:
    """(title, description) built from the channel's own fields. No claim a viewer could not check."""
    name, niche = fv.CHANNEL_NAME, str(fv.setting("niche", ""))
    if kind == "board":
        return (f"LIVE: ISS position, solar wind and next launches | {name}",
                f"A live data board about {niche}. ISS position from wheretheiss.at, space weather "
                "from NOAA SWPC, launches from Launch Library 2, asteroid close approaches from "
                "NASA JPL. Data only: no host, and chat is not watched during the stream.")
    return (f"REPLAY marathon: {niche} documentaries | {name}",
            f"Documentaries already published on {name}, replayed back to back. This is a replay, "
            "not a live recording. Image credits are in each video's own description.")


def session(cid: str, kind: str, minutes: float, privacy: str, kbps: int,
            min_hours: float = MARATHON_MIN_HOURS) -> int:
    """One live session. Exit codes: 0 done, 1 failed, 2 nothing to stream, 3 owner step."""
    from factverse import clone_broadcast as cb
    from factverse import config as fv
    sys.path.insert(0, str(ROOT / "scripts" / "ai_desk"))
    from nightly import memory_gb, ram_ok

    seconds = int(min(minutes, MAX_HOURS * 60) * 60)
    ok, why = ram_ok(memory_gb())
    if not ok:
        print(f"  ⛔ not starting a stream: {why}")
        return 1
    ff = fv.FFMPEG or "ffmpeg"
    out_dir = fv.TEMP / "live"
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        yt = _youtube(fv)
    except Exception as exc:  # noqa: BLE001
        print(f"  ⛔ no usable YouTube token for {cid}: {type(exc).__name__}")
        return 3

    stop = threading.Event()
    files: list = []
    if kind == "marathon":
        try:
            log = json.loads((fv.OUTPUT / "production_log.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            log = []
        files = public_library(log, _statuses(yt, log), ROOT)
        dur = sum(_duration(fv.FFPROBE or "ffprobe", p) for p, _ in files)
        if dur < min_hours * 3600:
            print(f"  ⛔ marathon needs {min_hours:g} h of PUBLIC videos; {cid} has "
                  f"{dur / 3600:.2f} h in {len(files)} video(s).")
            return 2

    title, desc = _live_text(fv, kind)
    try:
        stream_id, ingest = cb.ensure_stream(yt, fv.CHANNEL_NAME)
        bid = cb.open_broadcast(yt, stream_id, title, desc, privacy, dt.datetime.now(dt.timezone.utc))
    except Exception as exc:  # noqa: BLE001
        if cb.not_enabled(exc):
            print(f"  ⛔ OWNER STEP: YouTube refuses live streaming on {fv.CHANNEL_NAME}: "
                  f"{str(exc)[-220:]}")
            print("  Enable it in that channel's Studio (youtube.com/verify, then Go live) and "
                  "wait up to 24 h; if it still says blocked, read the notice on the Studio Live page.")
            return 3
        print(f"  ❌ could not open a broadcast: {type(exc).__name__}: {str(exc)[:200]}")
        return 1
    key = ingest.rsplit("/", 1)[-1]

    if kind == "marathon":
        playlist = out_dir / "marathon.txt"
        playlist.write_text(concat_list([p for p, _ in files]), encoding="utf-8")
        enc = os.environ.get("FV_ENCODER", "")

        def rebuild(left):
            return marathon_args(str(playlist), ingest, kbps, left, enc, f"REPLAY - {fv.CHANNEL_NAME}",
                                 ffmpeg=ff)
    else:
        from factverse import live_board as board_mod
        board = str(out_dir / "board.png")
        feeds = board_mod.Feeds()
        feeds.poll()
        board_mod.render(feeds, board)
        threading.Thread(target=_renderer, args=(board_mod, feeds, board, stop), daemon=True).start()

        def rebuild(left):
            return stream_args(board, ingest, kbps, left, True, ff, os.environ.get("FV_ENCODER", ""))

    seen = []

    def check():
        live = cb.public_is_live(bid)
        seen.append({"at": dt.datetime.now().isoformat(timespec="seconds"), "public_live": live})
        print(f"  👀 {seen[-1]['at']} public page says live: {live}", flush=True)

    print(f"  🔴 {fv.CHANNEL_NAME}: {kind} for {seconds / 60:g} min, {privacy}: {cb.watch_url(bid)}",
          flush=True)
    res = {"ok": False, "starts": 0, "tail": []}
    try:
        res = keep_encoder(None, key, seconds, on_check=check, rebuild=rebuild,
                           check_s=min(CHECK_S, max(45, seconds / 5)))
    finally:
        stop.set()
        ended = cb.close_broadcast(yt, bid)
        report = {"channel": cid, "kind": kind, "privacy": privacy, "watch_url": cb.watch_url(bid),
                  "seconds": seconds, "encoder_starts": res["starts"], "checks": seen,
                  "ever_public_live": any(c["public_live"] for c in seen), "ended": ended}
        fv.LOGS.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        (fv.LOGS / f"live_{stamp}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        (fv.LOGS / "clone_live.log").write_text("\n".join(res["tail"]), encoding="utf-8")
        print("  RESULT " + json.dumps({k: report[k] for k in
                                       ("watch_url", "encoder_starts", "ever_public_live", "ended")}))
    return 0 if res["ok"] and report["ever_public_live"] else 1


def _duration(ffprobe: str, path: Path) -> float:
    r = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of",
                        "csv=p=0", str(path)], capture_output=True, text=True, timeout=60)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


TEST_MINUTES = 5


def auto_session(cid: str, kind: str, hours: float, kbps: int, min_hours: float,
                 marker: Path, run=None) -> int:
    """v3-CL.6: what the scheduled live slot runs. Until one unlisted test has been seen live
    from outside, run only that; after it, the public session. Exit codes as session()."""
    run = run or session
    if not marker.exists():
        rc = run(cid, kind, TEST_MINUTES, "unlisted", kbps, min_hours)
        if rc != 0:
            return rc
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(json.dumps({"passed_at": dt.datetime.now().isoformat(timespec="seconds")}),
                          encoding="utf-8")
    return run(cid, kind, hours * 60, "public", kbps, min_hours)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="clone live stream")
    ap.add_argument("--auto", action="store_true",
                    help="the scheduled slot: first a 5-min unlisted test, then public")
    ap.add_argument("channel")
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--stream", action="store_true", help="the data board (space only)")
    ap.add_argument("--marathon", action="store_true", help="replay of the channel's public videos")
    ap.add_argument("--seconds", type=int, default=20, help="preflight length")
    ap.add_argument("--hours", type=float, default=MAX_HOURS)
    ap.add_argument("--minutes", type=float, default=None, help="overrides --hours (for tests)")
    # public is the owner's call, so it is never the default
    ap.add_argument("--privacy", choices=("unlisted", "private", "public"), default="unlisted")
    ap.add_argument("--min-hours", type=float, default=MARATHON_MIN_HOURS)
    ap.add_argument("--kbps", type=int, default=LIVE_KBPS)
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "scripts"))
    import clone_run
    if a.channel not in clone_run.CLONES:
        print(f"  ⛔ unknown clone {a.channel!r}")
        return 2
    # BEFORE any factverse import: the clone's own keys, ToolDojo's blanked
    env = clone_run.channel_env(a.channel, dict(os.environ), clone_run.own_keys(a.channel))
    if clone_run.nvenc_available():
        env.setdefault("FV_ENCODER", "nvenc")
    os.environ.update(env)
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    from factverse import config as fv
    board = str(fv.setting("live_board", "") or "") == "space"
    if a.auto:
        return auto_session(a.channel, "board" if board else "marathon", a.hours, a.kbps,
                            a.min_hours, fv.STATE / "live_tested.json")
    if (a.stream or a.preflight) and not board:
        print(f"  ⛔ {a.channel} has no live data board: use --marathon.")
        return 3
    if a.stream or a.marathon:
        minutes = a.minutes if a.minutes is not None else a.hours * 60
        return session(a.channel, "marathon" if a.marathon else "board", minutes, a.privacy,
                       a.kbps, a.min_hours)
    return preflight(a.channel, a.seconds, a.kbps)


if __name__ == "__main__":
    sys.exit(main())
