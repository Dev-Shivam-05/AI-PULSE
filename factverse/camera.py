"""
v3-MAIC.1b camera moves on page stills (spec ai-pulse-maic.md, section "Realism").

The readable-stills footage (screencap._shoot_pages, spec v3-R D9) used to be a slide
show: each still sat frozen for STILL_SECONDS, then a hard cut. Here every still gets
  * a slow eased push-in (PUSH_END) toward the block on screen that matters most
    (a code block, then a heading, a table, an image - FOCUS_PRIORITY),
  * a screen-recording style cursor that glides from where it stopped on the previous
    still to that block, then a click ring where it lands,
rendered frame by frame with Pillow (sub-pixel EXTENT crops, so text does not shimmer
the way ffmpeg's integer zoompan does) and piped into ffmpeg.

Pure planners (pick_focus, ease, move_plan) are tested; render_moves is the process seam
and fails soft (returns None) so screencap falls back to the old still-to-still video.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from factverse import config as fv

W, H, FPS = 1920, 1080, 30
PUSH_END = 1.10            # zoom at the end of a still (1.0 = full page view)
GLIDE_START = 0.30         # s into a still when the cursor starts to move
GLIDE_S = 0.90             # s the cursor takes to reach its target
CLICK_S = 0.35             # s the click ring takes to expand and fade
CURSOR_H = 54              # px, arrow height: the page is drawn at 3x, so is the pointer
THREADS, BATCH = 4, 8      # frame-render threads, frames in flight per batch
FOCUS_PRIORITY = ("pre", "h2", "h3", "table", "img", "h1")

# Visible blocks in the viewport, in CSS px. Run by screencap before each screenshot.
FOCUS_JS = """() => {
  const sel = 'pre, h1, h2, h3, table, img';
  const out = [];
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    const x0 = Math.max(0, r.left), y0 = Math.max(0, r.top);
    const x1 = Math.min(innerWidth, r.right), y1 = Math.min(innerHeight, r.bottom);
    if (x1 - x0 < 40 || y1 - y0 < 12) continue;
    out.push({tag: el.tagName.toLowerCase(), x: x0, y: y0, w: x1 - x0, h: y1 - y0});
  }
  return out;
}"""


# ------------------------------------------------------------------ pure planners
def pick_focus(rects: list, scale: float = 1.0) -> dict | None:
    """The block the camera moves to: the first FOCUS_PRIORITY tag present, largest
    visible area among those. `rects` are CSS px; `scale` maps them to canvas px. PURE."""
    for tag in FOCUS_PRIORITY:
        cands = [r for r in rects or [] if isinstance(r, dict) and r.get("tag") == tag]
        if cands:
            r = max(cands, key=lambda c: float(c.get("w", 0)) * float(c.get("h", 0)))
            return {k: float(r[k]) * scale for k in ("x", "y", "w", "h")} | {"tag": tag}
    return None


def ease(t: float) -> float:
    """Smoothstep-like cubic ease in-out on 0..1. PURE."""
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def cursor_target(focus: dict | None) -> tuple[float, float]:
    """Where the cursor rests: at the block's left edge, the way a person points at
    what they are reading. Centre of the frame when there is no block. PURE."""
    if not focus:
        return W * 0.5, H * 0.5
    # tip in the block's left margin, low on its first lines: it points AT the text
    # without sitting on a letter
    x = focus["x"] + min(focus["w"] * 0.04, 24)
    y = focus["y"] + min(focus["h"] * 0.75, 90)
    return min(W - 60, max(40, x)), min(H - 60, max(40, y))


def zoom_centre(focus: dict | None) -> tuple[float, float]:
    if not focus:
        return W * 0.5, H * 0.5
    return focus["x"] + focus["w"] * 0.5, focus["y"] + min(focus["h"], H * 0.6) * 0.5


def move_plan(n_frames: int, focus: dict | None, start_cursor: tuple[float, float],
              push_end: float = PUSH_END, fps: int = FPS) -> list[dict]:
    """Per frame: the crop box (x0, y0, x1, y1) in source px, the cursor position in
    OUTPUT px, and the click ring's progress (None when not shown). The crop always
    stays inside the frame. PURE."""
    cx_t, cy_t = zoom_centre(focus)
    tx, ty = cursor_target(focus)
    sx, sy = start_cursor
    frames = []
    for i in range(max(1, n_frames)):
        u = i / max(1, n_frames - 1)
        k = ease(u)
        z = 1.0 + (push_end - 1.0) * k
        cw, ch = W / z, H / z
        cx = W * 0.5 + (cx_t - W * 0.5) * k
        cy = H * 0.5 + (cy_t - H * 0.5) * k
        x0 = min(W - cw, max(0.0, cx - cw / 2))
        y0 = min(H - ch, max(0.0, cy - ch / 2))
        t = i / fps
        g = ease((t - GLIDE_START) / GLIDE_S)
        px, py = sx + (tx - sx) * g, sy + (ty - sy) * g          # source px
        ox, oy = (px - x0) * z, (py - y0) * z                    # output px
        tc = t - (GLIDE_START + GLIDE_S)
        ring = tc / CLICK_S if 0 <= tc <= CLICK_S else None
        frames.append({"box": (x0, y0, x0 + cw, y0 + ch), "cursor": (ox, oy), "ring": ring,
                       "rest": (px, py)})
    return frames


# ------------------------------------------------------------------ drawing
def _cursor_sprite():
    """A plain arrow pointer (white, dark outline, soft shadow) drawn in code."""
    from PIL import Image, ImageDraw, ImageFilter
    s = CURSOR_H / 24.0
    pts = [(0, 0), (0, 19), (4.5, 15), (7.5, 22), (10.5, 20.8), (7.6, 14), (13.5, 14)]
    pts = [(2 + x * s, 2 + y * s) for x, y in pts]
    size = (int(18 * s) + 8, int(26 * s) + 8)
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).polygon([(x + 2, y + 3) for x, y in pts], fill=(0, 0, 0, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(2))
    arrow = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(arrow)
    d.polygon(pts, fill=(255, 255, 255, 255), outline=(20, 20, 24, 255))
    d.line(pts + [pts[0]], fill=(20, 20, 24, 255), width=max(2, int(s * 1.2)))
    shadow.alpha_composite(arrow)
    return shadow


def _ring(img, x: float, y: float, p: float) -> None:
    from PIL import ImageDraw
    r = 10 + 34 * p
    a = int(200 * (1 - p))
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse((x - r, y - r, x + r, y + r), outline=(0, 212, 255, a), width=4)


def _ffmpeg_pipe_args(dst: str, fps: int = FPS) -> list[str]:
    return [fv.FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
            "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
            "-pix_fmt", "yuv420p", dst]


def render_moves(stills: list[str], seconds: float, dst: str) -> str | None:
    """All stills -> one 1920x1080 recording with camera moves. A still's focus comes
    from its sidecar `<still>.json` (FOCUS_JS output x the device scale). None on any
    failure, so the caller keeps the plain stills video."""
    try:
        from PIL import Image
        sprite = _cursor_sprite()
        n = max(1, int(round(seconds * FPS)))
        proc = subprocess.Popen(_ffmpeg_pipe_args(dst), stdin=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
        cursor = (W * 0.62, H * 0.78)
        from concurrent.futures import ThreadPoolExecutor
        pool = ThreadPoolExecutor(max_workers=THREADS)
        for png in stills:
            img = Image.open(png).convert("RGB")
            if img.size != (W, H):
                img = img.resize((W, H), Image.LANCZOS)
            side = Path(png).with_suffix(".json")
            meta = json.loads(side.read_text(encoding="utf-8")) if side.exists() else {}
            focus = pick_focus(meta.get("rects") or [], float(meta.get("scale", 1.0)))
            plan = move_plan(n, focus, cursor)

            def _frame(f, img=img):
                # resize(box=floats) keeps the sub-pixel crop and is ~3x faster than
                # transform(EXTENT); RGB all the way, the cursor pasted through its alpha.
                fr = img.resize((W, H), Image.BICUBIC, box=f["box"])
                cx, cy = f["cursor"]
                if f["ring"] is not None:
                    _ring(fr, cx, cy, f["ring"])
                fr.paste(sprite, (int(round(cx)) - 2, int(round(cy)) - 2), sprite)
                return fr.tobytes()

            # Pillow releases the GIL in resize, so a few threads render frames in
            # parallel; batches keep at most BATCH frames (~6 MB each) in memory.
            for b in range(0, len(plan), BATCH):
                for raw in pool.map(_frame, plan[b:b + BATCH]):
                    proc.stdin.write(raw)
            cursor = plan[-1]["rest"]
        pool.shutdown()
        proc.stdin.close()
        rc = proc.wait(timeout=900)
        ok = rc == 0 and Path(dst).exists() and Path(dst).stat().st_size > 1000
        return dst if ok else None
    except Exception as e:  # noqa: BLE001 - fail soft: plain stills instead
        print(f"   ⚠️ camera moves failed ({str(e)[:100]}) — plain stills.")
        try:
            proc.kill()  # type: ignore[name-defined]
        except Exception:
            pass
        return None


def focus_meta(rects: list, scale: float) -> str:
    """Sidecar text for one still. PURE."""
    return json.dumps({"rects": [r for r in rects or [] if isinstance(r, dict)][:40],
                       "scale": scale})


# A rough per-frame cost guard for tests and the log line (not a limit).
def frames_for(n_stills: int, seconds: float) -> int:
    return n_stills * max(1, int(round(seconds * FPS)))



# ------------------------------------------------------------------ finishing grade
# One look over every source (screen stills, stock, cards, the board): a touch more
# contrast and colour, a slight teal-shadow / warm-highlight split, a soft vignette and
# a light temporal film grain. Kept mild so README text stays as readable as before.
GRADE_VF = ("eq=contrast=1.05:saturation=1.08:gamma=0.98,"
            "colorbalance=rs=-0.02:bs=0.03:rh=0.02:bh=-0.02,"
            "vignette=angle=PI/7,noise=alls=3:allf=t,format=yuv420p")
