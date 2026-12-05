"""A3 / clone channels: a 9-11 minute search-led explainer, accuracy first.

    py growth/explainer_a3.py --clones E:/House/E/YOUTUBE/AI-PULSE-clones \
        --channel cl-space --work E:/a3work/<slug> [--stage all|prepare|audio|...]

Input: <work>/draft.json (script + per-claim evidence, two independent sources per factual
sentence, written by a research pass and re-read by an independent verifier before render).
Stages cache their artifacts in --work, so a rerun resumes:
  prepare  draft.json -> script/NN.txt + plan.json (channel profile merged)
  audio    Kokoro-82M on the GPU, one WAV per chapter + sentence timings (captions)
  images   Wikimedia Commons candidates per chapter (free licences only), a review sheet;
           a human writes reject.json before render (the automatic gate passed wrong pictures)
  render   per chapter: chapter card + panned stills with dissolves + burned captions (NVENC)
  mix      narration + a generated soft pad (no music rights), loudness-normalised, muxed
  meta     description: chapters, sources (two per claim), Commons credits, AI disclosure
  thumb    1280x720, text MEASURED with the font that draws it
  qa       loudness, black/silence detection, a contact sheet, an ASR read-back of the voice

Why this and not clone_run: the release gate held the clones' videos for false claims and
off-topic stills; this path puts a two-source evidence record and a human image review in
front of the render, and uses a licence-clean voice (Kokoro is Apache-2.0; Edge-TTS has a
commercial-use question). Encoding is h264_nvenc; every child runs at BelowNormal priority
so the live stream's encoder keeps the CPU.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

W, H, FPS = 1920, 1080, 30
CW, CH = int(W * 1.12), int(H * 1.12)      # canvas a still is panned across
STILL_S = 9.0                               # target seconds per still
XFADE_S = 0.7                               # dissolve between stills
CARD_S = 3.2                                # chapter card (silent; the pad carries it)
END_S = 5.0                                 # closing card
BELOW_NORMAL = 0x00004000
# E:, not C: - C: holds the page file and had ~4 GB free on 2026-12-06
KOKORO_PY = Path(os.environ.get("A3_KOKORO_PY", "E:/a3work/venv_kokoro/Scripts/python.exe"))
KOKORO_MODELS = Path(os.environ.get("A3_KOKORO_MODELS", "E:/a3work/kokoro_models"))
FONT_BLACK = "C:/Windows/Fonts/arialbd.ttf"
DESC_MAX_BYTES = 4900
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
DISCLOSURE = ("Narration: AI voice (Kokoro-82M, Apache-2.0). The script was researched and drafted "
              "with AI assistance; every factual sentence was checked against two independent "
              "sources (listed below) before recording, and claims we could not confirm were cut.")

# Channel profiles. Colours come from channels/<id>.json brand_colors (clones worktree).
PROFILES = {
    "cl-history": {"channel_id": "UCMiT1MkgcrsA0dPSnZFbIaA", "name": "Chronicle Lane",
                   "tagline": "History, told straight", "voice": "bm_george", "speed": 0.92,
                   "bg": (24, 18, 12), "accent": (212, 166, 82), "text": (230, 214, 180),
                   "title_font": "C:/Windows/Fonts/georgiab.ttf", "category": "27",
                   "hashtags": "#History #Documentary #AncientHistory"},
    "cl-space": {"channel_id": "UCj3pMK8M2gXRshETkmWAgmg", "name": "Starward Explained",
                 "tagline": "Space, explained", "voice": "am_michael", "speed": 0.92,
                 "bg": (6, 10, 28), "accent": (255, 196, 77), "text": (225, 232, 255),
                 "title_font": FONT_BLACK, "category": "28",
                 "hashtags": "#Space #Astronomy #Universe"},
    "cl-world": {"channel_id": "UCkOr1BfYUqdM45g-wtH-ZNQ", "name": "World Mechanisms",
                 "tagline": "How the world works", "voice": "af_heart", "speed": 0.92,
                 "bg": (8, 20, 26), "accent": (45, 212, 191), "text": (225, 245, 245),
                 "title_font": FONT_BLACK, "category": "27",
                 "hashtags": "#HowTheWorldWorks #Engineering #Infrastructure"},
}


# ------------------------------------------------------------------ helpers ---------------
def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


START_FREE_GB = 5.0    # a heavy job starts only with this much free commit (owner rule 2026-12-06)
STOP_FREE_GB = 3.0     # ...and is killed below this: at 00:00 IST on 12-06 a GPU TTS run took the
                       # PC's commit to zero and crashed the 24/7 live encoder (WinError 1455)
MIN_C_FREE_GB = 3.0    # C: holds the page file; a full C: takes everything down


def free_commit_gb() -> float:
    """Free commit (RAM + page file) in GB; inf off Windows. Same probe as growth/sleep_kokoro.py."""
    if os.name != "nt":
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


def c_free_gb() -> float:
    if os.name != "nt":
        return float("inf")
    import shutil
    return shutil.disk_usage("C:/").free / 2**30


def wait_for_headroom(wait_s: float = 900.0) -> None:
    """Block until free commit >= START_FREE_GB and C: >= MIN_C_FREE_GB, or give up (SystemExit)."""
    t0 = time.monotonic()
    while True:
        mem, cfree = free_commit_gb(), c_free_gb()
        if mem >= START_FREE_GB and cfree >= MIN_C_FREE_GB:
            return
        if time.monotonic() - t0 > wait_s:
            raise SystemExit(f"no headroom: free commit {mem:.1f} GB, C: {cfree:.1f} GB - not starting")
        log(f"waiting for headroom: free commit {mem:.1f} GB, C: {cfree:.1f} GB")
        time.sleep(20)


def run(cmd: list, heavy: bool | None = None, **kw) -> subprocess.CompletedProcess:
    """Run a child at BelowNormal. A heavy child (anything but ffprobe) waits for headroom first
    and is killed if free commit falls under STOP_FREE_GB while it runs."""
    cmd = [str(c) for c in cmd]
    if heavy is None:
        heavy = "ffprobe" not in Path(cmd[0]).name.lower()
    flags = BELOW_NORMAL if os.name == "nt" else 0
    if not heavy:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", creationflags=flags, **kw)
    wait_for_headroom()
    import threading
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace", creationflags=flags, **kw)
    low: list = []

    def watch():
        while p.poll() is None:
            mem = free_commit_gb()
            if mem < STOP_FREE_GB:
                low.append(mem)
                p.kill()
                return
            time.sleep(2)
    threading.Thread(target=watch, daemon=True).start()
    out, err = p.communicate()
    if low:
        raise SystemExit(f"stopped {Path(cmd[0]).name}: free commit {low[0]:.1f} GB < {STOP_FREE_GB} GB")
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def ffprobe_dur(path: Path) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
             "default=nw=1:nk=1", path])
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def load_json(p: Path, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


HANDLES = {"cl-history": "chroniclelanehistory", "cl-space": "starward.explained",
           "cl-world": "world.mechanisms"}


def user_agent(channel: str) -> str:
    """Wikimedia answers 429 to a User-Agent without contact details (measured 6 Dec with the
    clones' generic UA); its policy asks for a URL. The channel's public page is that URL."""
    return f"CloneExplainer/1.0 (https://www.youtube.com/@{HANDLES[channel]}; image credits)"


def setup_clones(clones: Path, channel: str) -> None:
    """Import the clone codebase as `factverse` for this channel (Commons helpers)."""
    os.environ.setdefault("FACTVERSE_HOME", str(clones))
    os.environ["FV_CHANNEL"] = channel
    sys.path.insert(0, str(clones))
    from factverse import sources
    sources.UA["User-Agent"] = user_agent(channel)   # the dict every sources request sends


def fit_font(draw, text: str, font_path: str, max_w: int, start: int, minimum: int):
    """Largest font size whose rendered text fits max_w (measured, never counted)."""
    from PIL import ImageFont
    size = start
    while size >= minimum:
        f = ImageFont.truetype(font_path, size)
        if draw.textbbox((0, 0), text, font=f, stroke_width=4)[2] <= max_w:
            return f
        size -= 2
    return None


def wrap_measured(draw, text: str, font, max_w: int) -> list[str]:
    """Greedy word wrap by MEASURED width. PURE apart from measuring."""
    lines, cur = [], ""
    for w in text.split():
        trial = f"{cur} {w}".strip()
        if cur and draw.textbbox((0, 0), trial, font=font)[2] > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def chapter_marks(starts: list[float], titles: list[str]) -> str:
    """YouTube chapter lines (first at 0:00). PURE."""
    out = []
    for i, (t, title) in enumerate(zip(starts, titles)):
        stamp = 0 if i == 0 else int(t)
        m, s = divmod(stamp, 60)
        out.append(f"{m}:{s:02d} {title}")
    return "\n".join(out)


def ass_time(t: float) -> str:
    cs = int(round(max(0.0, t) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def caption_chunks(text: str, max_chars: int = 74) -> list[str]:
    """A sentence -> display chunks of at most max_chars (two caption lines), split at
    punctuation first, then at word boundaries. PURE."""
    words = text.split()
    chunks, cur = [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if cur and len(trial) > max_chars:
            chunks.append(cur)
            cur = w
        else:
            cur = trial
            if len(cur) > max_chars * 0.55 and re.search(r"[,;:]$", w):
                chunks.append(cur)
                cur = ""
    if cur:
        chunks.append(cur)
    return chunks


def ass_events(timings: list[dict], offset: float) -> list[str]:
    """Sentence timings -> ASS Dialogue lines; a sentence's time is shared between its
    chunks by character count. PURE."""
    ev = []
    for s in timings:
        chunks = caption_chunks(s["text"])
        total = sum(len(c) for c in chunks) or 1
        t = s["start"]
        span = s["end"] - s["start"]
        for c in chunks:
            d = span * len(c) / total
            txt = c.replace("{", "(").replace("}", ")")
            ev.append(f"Dialogue: 0,{ass_time(offset + t)},{ass_time(offset + t + d)},Cap,,0,0,0,,{txt}")
            t += d
    return ev


# Captions sit in a semi-opaque dark box (BorderStyle 3: OutlineColour is the box, alpha 0x40 =
# about 75 percent opaque, Outline 12 = padding). A4's review: a white outline caption over a
# light grey or white still was only borderline readable even with the bottom gradient.
ASS_HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Arial,54,&H00FFFFFF,&H00FFFFFF,&H40000000,&H40000000,-1,0,0,0,100,100,0,0,3,12,0,2,220,220,64,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


# ------------------------------------------------------------------ stages ----------------
def stage_prepare(plan: dict, work: Path) -> None:
    sdir = work / "script"
    sdir.mkdir(parents=True, exist_ok=True)
    words = 0
    for i, ch in enumerate(plan["chapters"]):
        text = "\n\n".join(p.strip() for p in ch["text"].split("\n\n") if p.strip())
        p = sdir / f"{i:02d}.txt"
        if not p.exists() or p.read_text(encoding="utf-8") != text:
            p.write_text(text, encoding="utf-8")
            for stale in (work / "audio" / f"ch{i:02d}.wav", work / "audio" / f"ch{i:02d}.json",
                          work / "video" / f"ch{i:02d}.mp4"):
                if stale.exists():
                    stale.unlink()
        words += len(text.split())
    log(f"prepare: {len(plan['chapters'])} chapters, {words} words")


def stage_audio(plan: dict, work: Path) -> None:
    prof = plan["profile"]
    r = run([KOKORO_PY, Path(__file__).with_name("explainer_kokoro.py"),
             "--script-dir", work / "script", "--out-dir", work / "audio",
             "--models", KOKORO_MODELS, "--voice", plan.get("voice", prof["voice"]),
             "--speed", str(plan.get("speed", prof["speed"]))] + (["--allow-cpu"] if plan.get("allow_cpu") else [])
            + (["--say", json.dumps(plan["say"])] if plan.get("say") else [])
            + (["--only", ",".join(str(i) for i in plan["revoice"])] if plan.get("revoice") else []))
    log(r.stdout[-900:])
    if r.returncode:
        raise SystemExit(f"kokoro: {r.stderr[-1200:]}")
    total = sum(ffprobe_dur(work / "audio" / f"ch{i:02d}.wav") for i in range(len(plan["chapters"])))
    log(f"audio: {total / 60:.2f} min of speech")


def _canvas(src: Path, dst: Path) -> bool:
    """Any still -> a CWxCH canvas. Near-16:9 images cover the frame; others sit on a
    blurred, darkened copy of themselves (no stretched or chopped portraits)."""
    from PIL import Image, ImageFilter, ImageEnhance
    try:
        img = Image.open(src).convert("RGB")
    except Exception:  # noqa: BLE001 - a broken download is skipped, never fatal
        return False
    if img.width < 640 or img.height < 360:
        return False
    ar = img.width / img.height
    if 1.45 <= ar <= 2.1:
        s = max(CW / img.width, CH / img.height)
        im = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
        l, t = (im.width - CW) // 2, (im.height - CH) // 2
        out = im.crop((l, t, l + CW, t + CH))
    else:
        s = max(CW / img.width, CH / img.height)
        bg = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
        l, t = (bg.width - CW) // 2, (bg.height - CH) // 2
        bg = bg.crop((l, t, l + CW, t + CH)).filter(ImageFilter.GaussianBlur(40))
        bg = ImageEnhance.Brightness(bg).enhance(0.45)
        f = min(CW * 0.9 / img.width, CH * 0.94 / img.height)
        fg = img.resize((int(img.width * f), int(img.height * f)), Image.LANCZOS)
        bg.paste(fg, ((CW - fg.width) // 2, (CH - fg.height) // 2))
        out = bg
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst, quality=92)
    return True


def stage_images(plan: dict, work: Path) -> None:
    from factverse import sources
    idir, cdir = work / "images", work / "canvas"
    idir.mkdir(parents=True, exist_ok=True)
    manifest = load_json(work / "images.json", {}) or {}
    seen = {c["url"] for lst in manifest.values() for c in lst}
    only = plan.get("fetch_chapters")
    for i, ch in enumerate(plan["chapters"]):
        if len(manifest.get(str(i), [])) >= plan.get("images_per_chapter", 16):
            continue
        if only is not None and i not in only:
            continue
        cands = []
        for q in ch.get("image_queries", []):
            cands += sources.commons_images(q, n=10, topic=ch.get("topic_words"))
            time.sleep(1.0)          # gentle on the API (it rate-limits per agent)
        if ch.get("wiki"):
            cands += sources.article_images(ch["wiki"].replace("_", " "))
        got = list(manifest.get(str(i), []))
        for c in cands:
            if c["url"] in seen or len(got) >= plan.get("images_per_chapter", 16):
                continue
            name = hashlib.sha1(c["url"].encode()).hexdigest()[:12] + ".jpg"
            data = sources._get(c["url"], max_bytes=sources.IMAGE_MAX_BYTES, wall_s=60.0)
            if not data or len(data) < 30_000:
                continue
            (idir / name).write_bytes(data)
            if not _canvas(idir / name, cdir / name):
                continue
            seen.add(c["url"])
            got.append({**c, "file": name})
        manifest[str(i)] = got
        save_json(work / "images.json", manifest)
        log(f"images {i}: {len(got)}")
    review_sheet(plan, work)


def review_sheet(plan: dict, work: Path) -> None:
    """One labelled tile per candidate, per chapter: the human image review."""
    from PIL import Image, ImageDraw, ImageFont
    manifest = load_json(work / "images.json", {}) or {}
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 20)
    for i, ch in enumerate(plan["chapters"]):
        imgs = manifest.get(str(i)) or []
        cols, tw, th, lab = 6, 320, 180, 26
        rows = max(1, math.ceil(len(imgs) / cols))
        sheet = Image.new("RGB", (cols * tw, rows * (th + lab) + 30), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        d.text((6, 4), f"ch{i} {ch['title']}", font=font, fill=(255, 220, 120))
        for k, c in enumerate(imgs):
            x, y = (k % cols) * tw, 30 + (k // cols) * (th + lab)
            try:
                im = Image.open(work / "canvas" / c["file"]).resize((tw - 4, th - 4))
                sheet.paste(im, (x + 2, y + lab))
            except Exception:  # noqa: BLE001
                pass
            d.text((x + 4, y + 3), f"{k}: {c['file'][:8]}", font=font, fill=(255, 255, 255))
        sheet.save(work / f"review_ch{i}.jpg", quality=80)


def kept_images(plan: dict, work: Path, i: int) -> list[dict]:
    manifest = load_json(work / "images.json", {}) or {}
    reject = set(load_json(work / "reject.json", []) or [])
    order = (plan.get("image_order") or {}).get(str(i))
    if order:
        # a hand-picked list may borrow stills from other chapters (prefix match on the
        # file name, as the review sheet prints the first 8 characters). It is a SEQUENCE:
        # a repeat is kept on purpose, so a still can be placed under the sentence it shows
        # (de-duplicating made the list cycle and put pictures on the wrong sentences).
        every = [c for lst in manifest.values() for c in lst if c["file"] not in reject]
        out = []
        for f in order:
            hit = next((c for c in every if c["file"].startswith(f)), None)
            if hit:
                out.append(hit)
        return out
    return [c for c in (manifest.get(str(i)) or []) if c["file"] not in reject]


def _card(plan: dict, i: int, out: Path, end: bool = False) -> None:
    """Chapter card on a CWxCH canvas in the channel's colours, text MEASURED."""
    from PIL import Image, ImageDraw
    prof = plan["profile"]
    img = Image.new("RGB", (CW, CH), prof["bg"])
    d = ImageDraw.Draw(img)
    cx, cy = CW / 2, CH / 2
    if end:
        top, title = prof["name"], prof["tagline"]
    else:
        top, title = f"PART {i}", plan["chapters"][i]["title"]
    ft = fit_font(d, title, prof["title_font"], int(W * 0.78), 104, 44)
    fs = fit_font(d, top, FONT_BLACK, int(W * 0.5), 40, 24)
    if ft is None or fs is None:
        raise SystemExit(f"card does not fit: {title!r}")
    bt, bs = d.textbbox((0, 0), title, font=ft), d.textbbox((0, 0), top, font=fs)
    d.text((cx - bs[2] / 2, cy - bt[3] / 2 - bs[3] - 34), top, font=fs, fill=prof["accent"])
    d.text((cx - bt[2] / 2, cy - bt[3] / 2), title, font=ft, fill=prof["text"])
    d.line([(cx - 110, cy + bt[3] / 2 + 34), (cx + 110, cy + bt[3] / 2 + 34)], fill=prof["accent"], width=4)
    if not end:
        fn = fit_font(d, prof["name"], FONT_BLACK, int(W * 0.4), 26, 16)
        bn = d.textbbox((0, 0), prof["name"], font=fn)
        d.text((cx - bn[2] / 2, CH - 150), prof["name"], font=fn, fill=tuple(int(c * 0.7) for c in prof["text"]))
    img.save(out)


def _gradient(out: Path) -> None:
    """A fixed dark band behind the captions (bottom 30 percent)."""
    from PIL import Image
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = g.load()
    top = int(H * 0.70)
    for y in range(top, H):
        a = int(150 * ((y - top) / (H - top)) ** 1.3)
        for x in range(W):
            px[x, y] = (0, 0, 0, a)
    g.save(out)


def pan_filter(k: int, dur: float) -> str:
    """Crop path for still k across the CWxCH canvas over dur seconds. PURE."""
    v = k % 4
    if v == 0:
        x, y = f"(iw-ow)*t/{dur:.3f}", "(ih-oh)/2"
    elif v == 1:
        x, y = f"(iw-ow)*(1-t/{dur:.3f})", "(ih-oh)/2"
    elif v == 2:
        x, y = "(iw-ow)/2", f"(ih-oh)*t/{dur:.3f}"
    else:
        x, y = f"(iw-ow)*t/{dur:.3f}", f"(ih-oh)*(1-t/{dur:.3f})"
    return f"crop={W}:{H}:x='{x}':y='{y}'"


def segment_plan(speech: float, n_imgs: int, card: float) -> list[float]:
    """Chapter -> visible seconds per segment: [card?] + stills. PURE."""
    n = max(1, round(speech / STILL_S))
    if n_imgs and n > n_imgs * 2:
        n = n_imgs * 2          # never show one picture more than twice in a chapter
    per = speech / n
    return ([card] if card else []) + [per] * n


def chapter_cmd(inputs: list[Path], segs: list[float], grad: Path, ass: Path, out: Path) -> list:
    """ffmpeg args: panned stills + dissolves + caption band + burned captions. PURE."""
    args = ["ffmpeg", "-y", "-hide_banner"]
    n = len(segs)
    ins = []
    for k, (src, s) in enumerate(zip(inputs, segs)):
        d = s + (XFADE_S if k < n - 1 else 0.0)
        ins.append(d)
        args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{d:.3f}", "-i", src]
    args += ["-i", grad]
    fl = []
    for k, d in enumerate(ins):
        fl.append(f"[{k}:v]{pan_filter(k, d)},fps={FPS},format=yuv420p,setsar=1,settb=AVTB,"
                  f"setpts=PTS-STARTPTS[s{k}]")
    last, acc = "s0", 0.0
    for k in range(1, n):
        acc += segs[k - 1]
        fl.append(f"[{last}][s{k}]xfade=transition=fade:duration={XFADE_S}:offset={acc:.3f}[x{k}]")
        last = f"x{k}"
    ass_p = str(ass).replace("\\", "/").replace(":", "\\:")
    fl.append(f"[{last}][{n}:v]overlay=0:0:format=auto,subtitles='{ass_p}',format=yuv420p[out]")
    args += ["-filter_complex", ";".join(fl), "-map", "[out]", "-t", f"{sum(segs):.3f}",
             "-r", str(FPS), "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "20",
             "-b:v", "0", "-maxrate", "16M", "-bufsize", "32M", "-g", "60",
             "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-an", out]
    return args


def stage_render(plan: dict, work: Path) -> None:
    vdir = work / "video"
    vdir.mkdir(parents=True, exist_ok=True)
    grad = vdir / "grad.png"
    if not grad.exists():
        _gradient(grad)
    for i, ch in enumerate(plan["chapters"]):
        out = vdir / f"ch{i:02d}.mp4"
        if out.exists() and out.stat().st_size > 200_000:
            continue
        speech = ffprobe_dur(work / "audio" / f"ch{i:02d}.wav")
        timings = load_json(work / "audio" / f"ch{i:02d}.json", [])
        imgs = kept_images(plan, work, i)
        if len(imgs) < 3:
            raise SystemExit(f"render {i}: only {len(imgs)} usable images - add queries or un-reject")
        card = 0.0 if i == 0 else CARD_S
        segs = segment_plan(speech, len(imgs), card)
        inputs = []
        if card:
            cp = vdir / f"card{i:02d}.jpg"
            _card(plan, i, cp)
            inputs.append(cp)
        n_st = len(segs) - (1 if card else 0)
        for k in range(n_st):
            inputs.append(work / "canvas" / imgs[k % len(imgs)]["file"])
        ass = vdir / f"ch{i:02d}.ass"
        ass.write_text(ASS_HEAD + "\n".join(ass_events(timings, card)) + "\n", encoding="utf-8")
        r = run(chapter_cmd(inputs, segs, grad, ass, out))
        if r.returncode:
            raise SystemExit(f"render {i}: {r.stderr[-1500:]}")
        log(f"render {i}: {ffprobe_dur(out):.1f}s video for {card + speech:.1f}s (card {card}, {n_st} stills of {len(imgs)})")
    end = vdir / "end.mp4"
    if not end.exists():
        cp = vdir / "card_end.jpg"
        _card(plan, 0, cp, end=True)
        r = run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-t", f"{END_S}", "-i", cp,
                 "-vf", f"crop={W}:{H},fade=t=in:st=0:d=0.6,format=yuv420p,setsar=1", "-r", str(FPS),
                 "-c:v", "h264_nvenc", "-preset", "p5", "-cq", "20", "-b:v", "0", "-g", "60",
                 "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-an", end])
        if r.returncode:
            raise SystemExit(f"end card: {r.stderr[-600:]}")


def chapter_starts(plan: dict, work: Path) -> list[float]:
    starts, t = [], 0.0
    for i in range(len(plan["chapters"])):
        starts.append(t)
        t += (0.0 if i == 0 else CARD_S) + ffprobe_dur(work / "audio" / f"ch{i:02d}.wav")
    return starts


def pad_graph(total: float) -> str:
    """A soft generated pad (A-minor-ish drone, slow swell) far under the voice. PURE.
    Generated in ffmpeg, so no music licence or Content ID question exists."""
    tones = [(110.0, 0.30), (164.81, 0.22), (220.0, 0.16), (261.63, 0.10)]
    parts, labels = [], []
    for k, (f, a) in enumerate(tones):
        parts.append(f"sine=f={f}:sample_rate=48000:duration={total:.2f},volume={a},"
                     f"tremolo=f={0.10 + 0.04 * k:.2f}:d=0.5[t{k}]")
        labels.append(f"[t{k}]")
    parts.append(f"anoisesrc=color=pink:amplitude=0.05:sample_rate=48000:duration={total:.2f},"
                 f"lowpass=f=600[nz]")
    labels.append("[nz]")
    parts.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,lowpass=f=1400,"
                 f"aecho=0.8:0.7:120|240:0.25|0.15,afade=t=in:d=3,"
                 f"afade=t=out:st={max(0.0, total - 4):.2f}:d=4,volume=-31dB[bed]")
    return ";".join(parts)


def stage_mix(plan: dict, work: Path) -> Path:
    vdir, adir = work / "video", work / "audio"
    n = len(plan["chapters"])
    sil = adir / "card_sil.wav"
    end_sil = adir / "end_sil.wav"
    for p, d in ((sil, CARD_S), (end_sil, END_S)):
        if not p.exists():
            run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(d),
                 "-c:a", "pcm_s16le", p])
    alist = adir / "all.txt"
    parts = []
    for i in range(n):
        if i:
            parts.append(sil)
        parts.append(adir / f"ch{i:02d}.wav")
    parts.append(end_sil)
    alist.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    narr = adir / "narration.wav"
    r = run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", alist, "-c", "copy", narr])
    if r.returncode:
        raise SystemExit(f"narration concat: {r.stderr[-500:]}")
    vlist = vdir / "all.txt"
    vlist.write_text("".join(f"file '{(vdir / f'ch{i:02d}.mp4').as_posix()}'\n" for i in range(n))
                     + f"file '{(vdir / 'end.mp4').as_posix()}'\n", encoding="utf-8")
    total = ffprobe_dur(narr)
    final = work / f"{plan['slug']}.mp4"
    graph = (pad_graph(total) + ";"
             "[1:a]aresample=48000,highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=200,"
             "loudnorm=I=-16:TP=-1.5:LRA=9[v];"
             "[v][bed]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.89[a]")
    r = run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", vlist, "-i", narr,
             "-filter_complex", graph, "-map", "0:v", "-map", "[a]", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", final])
    if r.returncode:
        raise SystemExit(f"final mux: {r.stderr[-1200:]}")
    log(f"final {final}: video {ffprobe_dur(final):.1f}s, narration {total:.1f}s")
    return final


def used_images(plan: dict, work: Path) -> list[dict]:
    out = []
    for i in range(len(plan["chapters"])):
        imgs = kept_images(plan, work, i)
        speech = ffprobe_dur(work / "audio" / f"ch{i:02d}.wav")
        n = len(segment_plan(speech, len(imgs), 0.0))
        out += imgs[:min(n, len(imgs))]
    if plan.get("thumb", {}).get("image"):
        man = load_json(work / "images.json", {}) or {}
        out += [c for lst in man.values() for c in lst if c["file"] == plan["thumb"]["image"]]
    return out


def plan_channel(work: Path) -> str:
    return (load_json(work / "plan.json", {}) or {}).get("channel", "cl-history")


def commons_ids(pages: list[str], work: Path) -> dict:
    """File page URL -> Commons page id (cached); commons.wikimedia.org/?curid=<id> opens it."""
    import urllib.parse
    import requests
    cache_p = work / "curids.json"
    cache = load_json(cache_p, {}) or {}
    todo = [u for u in pages if u not in cache and "/wiki/" in u]
    for k in range(0, len(todo), 40):
        batch = todo[k:k + 40]
        titles = {urllib.parse.unquote(u.split("/wiki/", 1)[1]).replace("_", " "): u for u in batch}
        r = requests.get(COMMONS_API, params={"action": "query", "format": "json", "formatversion": 2,
                                              "titles": "|".join(titles)},
                         headers={"User-Agent": user_agent(plan_channel(work))}, timeout=30)
        data = r.json()["query"]
        norm = {nn["from"]: nn["to"] for nn in data.get("normalized", [])}
        back = {norm.get(t, t): u for t, u in titles.items()}
        for pg in data.get("pages", []):
            if pg.get("pageid") and pg["title"] in back:
                cache[back[pg["title"]]] = pg["pageid"]
    save_json(cache_p, cache)
    return cache


def credit_lines(images: list[dict], ids: dict) -> list[str]:
    """`Author (licence): id, id` grouped by author and licence. PURE."""
    groups: dict = {}
    for c in images:
        author = re.sub(r"\s*/\s*Wikimedia Commons\s*$", "", str(c.get("credit") or "")).strip() or "Unknown author"
        author = re.sub(r"[<>]", "", author)[:60]
        key = (author, c.get("licence", ""))
        pid = ids.get(c.get("page"))
        if pid and pid not in groups.setdefault(key, []):
            groups[key].append(pid)
    return [f"{a} ({lic}): {', '.join(str(x) for x in sorted(v))}" for (a, lic), v in sorted(groups.items()) if v]


def short_url(u: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", u).rstrip("/")


def source_lines(plan: dict) -> list[str]:
    """Unique sources the claims cite, Wikipedia first per article, then the independent
    ones, in first-use order. PURE."""
    seen, out = set(), []
    for c in plan.get("claims", []):
        for s in c.get("sources", []):
            u = short_url(str(s.get("url") or ""))
            if not u or u in seen:
                continue
            seen.add(u)
            out.append(f"- {str(s.get('name') or '').strip()[:70]}: {u}")
    return out


def build_description(plan: dict, starts: list[float], credits: list[str], max_sources: int = 99) -> str:
    titles = [c["title"] for c in plan["chapters"]]
    prof = plan["profile"]
    return "\n".join([
        plan["description_intro"], "",
        "Chapters", chapter_marks(starts, titles), "",
        DISCLOSURE, "",
        "Sources (every factual sentence was matched to two of these):",
        *source_lines(plan)[:max_sources], "",
        "Images: Wikimedia Commons, used under their free licences. Each number is a Commons file",
        "page: open commons.wikimedia.org/?curid=NUMBER.", *credits, "",
        f"{prof['name']} - {prof['tagline']}.", prof["hashtags"],
    ])


def stage_meta(plan: dict, work: Path) -> None:
    starts = chapter_starts(plan, work)
    imgs = used_images(plan, work)
    ids = commons_ids(sorted({c["page"] for c in imgs if c.get("page")}), work)
    credits = credit_lines(imgs, ids)
    desc = None
    for cap in (99, 30, 24, 18, 14):
        desc = build_description(plan, starts, credits, cap)
        if len(desc.encode("utf-8")) <= DESC_MAX_BYTES:
            break
    size = len(desc.encode("utf-8"))
    if size > DESC_MAX_BYTES:
        raise SystemExit(f"meta: description is {size} bytes (cap {DESC_MAX_BYTES})")
    if re.search(r"[<>]", desc):
        raise SystemExit("meta: YouTube refuses < and > in a description")
    save_json(work / "meta.json", {"title": plan["youtube_title"], "description": desc,
                                   "tags": plan.get("tags", []), "category": plan["profile"]["category"],
                                   "synthetic": False, "chapters_at": starts})
    (work / "description.txt").write_text(desc, encoding="utf-8")
    log(f"meta: {size} bytes, {len(imgs)} stills credited in {len(credits)} lines")


def stage_thumb(plan: dict, work: Path) -> None:
    """1280x720: one strong still, dark gradient on the left, 2 big lines MEASURED to fit."""
    from PIL import Image, ImageDraw, ImageEnhance
    prof, t = plan["profile"], plan["thumb"]
    img = Image.open(work / "images" / t["image"]).convert("RGB")
    tw, th = 1280, 720
    scale = max(tw / img.width, th / img.height)
    img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1), Image.LANCZOS)
    left = int((img.width - tw) * t.get("x", 0.5))
    top = int((img.height - th) * t.get("y", 0.5))
    img = img.crop((left, top, left + tw, top + th))
    img = ImageEnhance.Contrast(ImageEnhance.Brightness(img).enhance(t.get("brightness", 0.9))).enhance(1.12)
    shade = Image.new("L", (tw, th))
    sd = ImageDraw.Draw(shade)
    for x in range(tw):
        sd.line([(x, 0), (x, th)], fill=int(215 * max(0.0, 1 - x / (tw * 0.68)) ** 1.1))
    img = Image.composite(Image.new("RGB", (tw, th), (0, 0, 0)), img, shade)
    d = ImageDraw.Draw(img)
    lines = plan["thumb_text"]
    fills = [(255, 255, 255), prof["accent"], (255, 255, 255)]
    fonts = [fit_font(d, ln, FONT_BLACK, int(tw * 0.56), 150, 60) for ln in lines]
    if any(f is None for f in fonts):
        raise SystemExit(f"thumb: {lines} do not fit")
    size = min(f.size for f in fonts)          # one size for every line: a calm block
    from PIL import ImageFont
    f = ImageFont.truetype(FONT_BLACK, size)
    heights = [d.textbbox((0, 0), ln, font=f, stroke_width=6)[3] for ln in lines]
    y = (th - (sum(heights) + 18 * (len(lines) - 1))) // 2
    for k, ln in enumerate(lines):
        d.text((56, y), ln, font=f, fill=fills[k % 3], stroke_width=6, stroke_fill=(0, 0, 0))
        y += heights[k] + 18
    d.rectangle([(56, y + 4), (56 + 150, y + 14)], fill=prof["accent"])
    out = work / "thumb.jpg"
    img.save(out, quality=92)
    qdir = work / "qa"
    qdir.mkdir(parents=True, exist_ok=True)
    img.resize((320, 180), Image.LANCZOS).save(qdir / "thumb_320.png")
    img.resize((168, 94), Image.LANCZOS).save(qdir / "thumb_168.png")
    log(f"thumb: {out} ({size}px text)")


def asr_check(plan: dict, work: Path) -> dict:
    """Read the voice back with Whisper and compare to the script per chapter. A low ratio
    means Kokoro misread something (a number, a name) - listen there."""
    import difflib
    try:
        from faster_whisper import WhisperModel
    except Exception as exc:  # noqa: BLE001
        return {"error": f"faster_whisper: {exc}"}
    import numpy as np
    # CPU on purpose: this PC's system Python has no cuBLAS 12 for ctranslate2 (measured
    # 6 Dec: "cublas64_12.dll is not found"), and the GPU is shared with the live stream.
    model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=4)
    out = {"device": "cpu", "chapters": []}
    norm = lambda s: re.sub(r"[^a-z0-9 ]", " ", s.lower()).split()  # noqa: E731
    for i in range(len(plan["chapters"])):
        # decode with ffmpeg: faster_whisper's own decoder breaks on this PC's PyAV version
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(work / "audio" / f"ch{i:02d}.wav"),
                              "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True,
                             creationflags=BELOW_NORMAL if os.name == "nt" else 0).stdout
        segs, _ = model.transcribe(np.frombuffer(raw, dtype=np.float32), language="en", beam_size=1)
        heard = norm(" ".join(s.text for s in segs))
        want = norm((work / "script" / f"{i:02d}.txt").read_text(encoding="utf-8"))
        sm = difflib.SequenceMatcher(None, want, heard, autojunk=False)
        diffs = [(" ".join(want[a1:a2]), " ".join(heard[b1:b2])) for tag, a1, a2, b1, b2 in sm.get_opcodes()
                 if tag != "equal" and (a2 - a1 + b2 - b1) >= 2]
        out["chapters"].append({"ratio": round(sm.ratio(), 3), "diffs": diffs[:25]})
    return out


def stage_qa(plan: dict, work: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    final = work / f"{plan['slug']}.mp4"
    dur = ffprobe_dur(final)
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", final, "-filter_complex",
             "ebur128=peak=true", "-f", "null", "-"])
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    peak = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    r2 = run(["ffmpeg", "-hide_banner", "-nostats", "-i", final, "-af",
              "silencedetect=noise=-45dB:d=4", "-f", "null", "-"])
    silences = len(re.findall(r"silence_end", r2.stderr))
    r3 = run(["ffmpeg", "-hide_banner", "-nostats", "-hwaccel", "cuda", "-i", final, "-vf",
              "blackdetect=d=1:pic_th=0.98", "-an", "-f", "null", "-"])
    blacks = re.findall(r"black_start:(\S+) black_end:(\S+)", r3.stderr)
    qdir = work / "qa"
    qdir.mkdir(parents=True, exist_ok=True)
    n = 16
    tiles = []
    for k in range(n):
        ts = 2.0 + (dur - 8.0) * k / (n - 1)
        f = qdir / f"c{k:02d}.jpg"
        run(["ffmpeg", "-y", "-ss", f"{ts:.1f}", "-i", final, "-frames:v", "1", "-vf", "scale=640:-2", f])
        tiles.append((f"{int(ts) // 60}:{int(ts) % 60:02d}", f))
    cols, tw, th, lab = 4, 640, 360, 30
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + lab)), (0, 0, 0))
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 22)
    dd = ImageDraw.Draw(sheet)
    for k, (label, f) in enumerate(tiles):
        x, y = (k % cols) * tw, (k // cols) * (th + lab)
        if f.exists():
            sheet.paste(Image.open(f).resize((tw, th)), (x, y + lab))
        dd.text((x + 8, y + 4), label, font=font, fill=(255, 255, 255))
    sheet_p = qdir / "contact_sheet.jpg"
    sheet.save(sheet_p, quality=85)
    qa = {"duration_min": round(dur / 60, 2), "integrated_lufs": lufs[-1] if lufs else None,
          "true_peak_dbfs": peak[-1] if peak else None, "silences_over_4s": silences,
          "black_segments_over_1s": blacks, "contact_sheet": str(sheet_p)}
    if not plan.get("skip_asr"):
        qa["asr"] = asr_check(plan, work)
    save_json(work / "qa.json", qa)
    log(f"qa: { {k: v for k, v in qa.items() if k != 'asr'} }")
    if "asr" in qa:
        log("asr ratios: " + str([c.get("ratio") for c in qa["asr"].get("chapters", [])]))


def make_plan(work: Path, channel: str) -> dict:
    draft = load_json(work / "draft.json")
    if not draft:
        raise SystemExit(f"no draft.json in {work}")
    over = load_json(work / "overrides.json", {}) or {}
    plan = {**draft, **over, "channel": channel, "profile": PROFILES[channel]}
    for k, patch in (over.get("chapters_patch") or {}).items():   # e.g. better image queries
        plan["chapters"][int(k)].update(patch)
    for ch in plan["chapters"]:      # sources.commons_images matches topic words in lower case
        ch["topic_words"] = [str(w).lower() for w in ch.get("topic_words") or []]
    save_json(work / "plan.json", plan)
    return plan


STAGES = ("prepare", "audio", "images", "render", "mix", "meta", "thumb", "qa")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clones", required=True, type=Path)
    ap.add_argument("--channel", required=True, choices=sorted(PROFILES))
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--stage", default="all", help="all, one stage, or a comma list")
    a = ap.parse_args(argv)
    setup_clones(a.clones, a.channel)
    plan = make_plan(a.work, a.channel)
    todo = STAGES if a.stage == "all" else tuple(s.strip() for s in a.stage.split(","))
    fns = {"prepare": stage_prepare, "audio": stage_audio, "images": stage_images,
           "render": stage_render, "mix": stage_mix, "meta": stage_meta, "thumb": stage_thumb,
           "qa": stage_qa}
    for s in todo:
        log(f"== {s}")
        fns[s](plan, a.work)
    return 0


if __name__ == "__main__":
    sys.exit(main())
