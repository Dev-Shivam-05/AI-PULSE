"""Cinematic look for a clone channel (opt-in per channel, off everywhere else).

Ported from growth/cinematic.py (branch feat/cinematic-history) into the pipeline the scheduled
clone task actually runs. The idea comes from Moh4696/cinematic-skill (MIT): a camera that always
moves with intent (pull back to open, push in to land), a film finish (grade, vignette, grain) and
a designed title. No code from that repo is copied. The two-layer "parallax" shot is NOT ported:
in review it ghosted text (doubled map labels).

A channel turns it on with `"cinematic": {...}` in channels/<id>.json. Without the key every
helper here answers None / "" and the render builds exactly the same ffmpeg commands as before.

Numbers are the ones proposed in the cinematic phase (docs/CINEMATIC.md).
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

from factverse import config as fv

W, H = fv.VIDEO_W, fv.VIDEO_H
FPS = 30

DEFAULT = {
    "letterbox": True,        # 2.39:1 picture, captions sit in the bottom bar
    "ratio": 2.39,
    "grade": "warm_film",     # a key of GRADES, or "none"
    "grain": 6,               # noise strength, 0 = off
    "vignette": True,
    "xfade_s": 0.9,           # scene dissolve (the plain build uses 0.5 s)
    "shots": True,            # eased shot grammar (False = keep the plain stills, finish only)
    "title_card_s": 3.2,      # 0 = no title card
    "title_font": "C:/Windows/Fonts/georgiab.ttf",
}

# Warm history: lifted blacks, a touch less saturation, amber highlights, slightly cool shadows.
GRADES = {
    "warm_film": ("eq=contrast=1.07:saturation=0.88:gamma=0.97,"
                  "colorbalance=rs=-0.02:bs=0.03:rm=0.02:bm=-0.02:rh=0.06:gh=0.02:bh=-0.07,"
                  "curves=r='0/0.02 0.25/0.22 0.75/0.80 1/0.98':b='0/0.05 0.5/0.47 1/0.90'"),
    "cold_steel": ("eq=contrast=1.08:saturation=0.85,"
                   "colorbalance=rs=-0.04:bs=0.06:rh=-0.02:bh=0.04,"
                   "curves=all='0/0.02 0.5/0.5 1/0.97'"),
    "none": "",
}

SHOT_KINDS = ("establish", "push", "drift", "reveal")
# Rule-of-thirds anchors for the hero point: no saliency model, so alternate sides of the frame.
THIRDS = [(0.62, 0.42), (0.38, 0.46), (0.60, 0.55), (0.40, 0.38)]
ZOOM_MAX = 1.22

# Karaoke captions in captions.LAYOUT space (1280x720): 31 -> 46 px and 23 -> 34 px on the 1080p
# frame, small and low enough to sit inside the 138 px bottom bar.
CAPTION_STYLE = {"fontsize": 31, "margin_v": 23, "outline": 2}

# The same untagged limited-range tail sources.still_clip_args writes: one clip whose colour tags
# differ makes the dissolve join stop early.
_TAGS = ("scale=out_range=tv,format=yuv420p,"
         "setparams=range=unknown:colorspace=unknown:color_primaries=unknown:color_trc=unknown")


# ------------------------------------------------------------------ the gate -----------------
def settings(profile: dict | None) -> dict | None:
    """Merged settings, or None when the profile has not opted in. {} means all defaults. PURE."""
    cfg = (profile or {}).get("cinematic")
    if cfg is None or cfg is False:
        return None
    return {**DEFAULT, **(cfg if isinstance(cfg, dict) else {})}


def current() -> dict | None:
    """The running channel's settings. Only a clone (FV_CHANNEL) can opt in; a setting a render
    cannot honour turns the look OFF rather than costing the day. Never raises."""
    try:
        if not fv.CHANNEL_ID:
            return None
        cine = settings(fv.CONFIG)
        if cine is None:
            return None
        bad = clamp_check(cine)
        if bad:
            print(f"  ⚠️ cinematic settings ignored ({'; '.join(bad)}) — plain look")
            return None
        return cine
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ cinematic settings unreadable ({type(e).__name__}) — plain look")
        return None


def clamp_check(cine: dict) -> list[str]:
    """Settings a render cannot honour. PURE."""
    bad = []
    if not 0.3 <= float(cine["xfade_s"]) <= 1.5:
        bad.append("xfade_s outside 0.3-1.5")
    if cine["letterbox"] and not 1.85 <= float(cine["ratio"]) <= 2.6:
        bad.append("ratio outside 1.85-2.6")
    if not math.isfinite(float(cine["grain"])) or not 0 <= float(cine["grain"]) <= 20:
        bad.append("grain outside 0-20")
    if not 0 <= float(cine["title_card_s"]) <= 6:
        bad.append("title_card_s outside 0-6")
    return bad


# ------------------------------------------------------------------ shot grammar -------------
def shot_plan(n: int, first: str = "establish", last: str = "push") -> list[dict]:
    """The camera for n stills: open on the place (pull back), land on the hero (push in), never
    the same move twice in a row, travel direction and hero side alternate. PURE, deterministic."""
    if n <= 0:
        return []
    cycle = ["drift", "reveal", "push", "drift", "establish"]
    kinds, ci = [], 0
    for k in range(n):
        if k == 0:
            kind = first
        elif k == n - 1:
            kinds.append(last)          # fixed; a clash with the one before is repaired below
            continue
        else:
            kind = cycle[ci % len(cycle)]
            ci += 1
        while kinds and kind == kinds[-1]:
            kind = cycle[ci % len(cycle)]
            ci += 1
        kinds.append(kind)
    # the fixed last move must not repeat the one before it
    if n > 2 and kinds[-2] == kinds[-1]:
        kinds[-2] = next(c for c in cycle if c not in (kinds[-1], kinds[-3]))
    return [{"kind": kind, "dir": 1 if k % 2 == 0 else -1,
             "fx": THIRDS[k % len(THIRDS)][0], "fy": THIRDS[k % len(THIRDS)][1]}
            for k, kind in enumerate(kinds)]


def _ease(var: str, n: str) -> str:
    """smoothstep of var/n as an ffmpeg expression (no commas, so no escaping)."""
    p = f"({var}/{n})"
    return f"({p}*{p}*(3-2*{p}))"


def zoompan_filter(shot: dict, dur: float, fps: int = FPS, out_w: int = W, out_h: int = H) -> str:
    """Eased Ken Burns on a SINGLE-frame input. The input is doubled first: zoompan rounds its
    crop to whole pixels, which shows as a shimmer on a slow move unless the source is larger. PURE."""
    n = max(2, int(round(dur * fps)))
    e = _ease("on", str(n - 1))
    kind, d, fx, fy = shot["kind"], shot.get("dir", 1), shot.get("fx", 0.5), shot.get("fy", 0.5)
    if kind == "establish":              # start close on the hero, pull back to the whole place
        z0, z1, fx0, fy0, fx1, fy1 = 1.20, 1.02, fx, fy, 0.5, 0.5
    elif kind == "push":                 # start wide, push in and land on the hero
        z0, z1, fx0, fy0, fx1, fy1 = 1.02, ZOOM_MAX, 0.5, 0.5, fx, fy
    elif kind == "reveal":               # tilt: bottom to top (or back) at a steady zoom
        z0 = z1 = 1.14
        fx0 = fx1 = 0.5
        fy0, fy1 = (1.0, 0.0) if d > 0 else (0.0, 1.0)
    else:                                # drift: side to side
        z0 = z1 = 1.12
        fy0 = fy1 = 0.5
        fx0, fx1 = (0.0, 1.0) if d > 0 else (1.0, 0.0)
    z = f"{z0:.3f}+({z1 - z0:.3f})*{e}"
    cx = f"({fx0:.3f}+({fx1 - fx0:.3f})*{e})"
    cy = f"({fy0:.3f}+({fy1 - fy0:.3f})*{e})"
    x = f"min(max(0,{cx}*iw-iw/zoom/2),iw-iw/zoom)"
    y = f"min(max(0,{cy}*ih-ih/zoom/2),ih-ih/zoom)"
    return (f"scale=iw*2:ih*2:flags=bicubic,"
            f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={out_w}x{out_h}:fps={fps}")


# ------------------------------------------------------------------ the clips ----------------
def picture_height(cine: dict) -> int:
    """Rows of the frame the picture keeps (1920/2.39 -> 804). PURE."""
    if not cine.get("letterbox"):
        return H
    return int(round(W / float(cine["ratio"]) / 2)) * 2


def _encode_tail(frames_or_none: int | None, out: str) -> list:
    frames = ["-frames:v", str(frames_or_none)] if frames_or_none else []
    return [*frames, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-an", out]


def shot_clip_args(still: str, out: str, shot: dict, seconds: float) -> list:
    """One still -> one eased shot, exactly as long as its slot. PURE."""
    n = max(2, int(round(seconds * FPS)))
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},"
          f"{zoompan_filter(shot, n / FPS)},{_TAGS}")
    return [fv.FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-i", str(still), "-vf", vf,
            *_encode_tail(n, str(out))]


def fit_clip_args(clip: str, out: str, cine: dict) -> list:
    """A clip with no still behind it (the explainer board) is text to its edges: shrink it into
    the letterboxed picture so the bars do not cut it. PURE."""
    ph = picture_height(cine)
    vf = (f"scale={W}:{ph}:force_original_aspect_ratio=decrease:flags=lanczos,"
          f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps={FPS},{_TAGS}")
    return [fv.FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-i", str(clip), "-vf", vf,
            *_encode_tail(None, str(out))]


def still_of(clip: str) -> Path | None:
    """The photo a Ken Burns clip was made from (sources.image_clips writes them side by side)."""
    for ext in (".jpg", ".png"):
        s = Path(clip).with_suffix(ext)
        if s.exists():
            return s
    return None


def _run(args: list, out: str) -> bool:
    try:
        r = subprocess.run(fv.gpu_args(args), capture_output=True, text=True, timeout=600)
    except Exception:  # noqa: BLE001
        return False
    return r.returncode == 0 and Path(out).exists() and Path(out).stat().st_size > 5_000


def restage(scene_clips: list, shares: list, cine: dict, run=_run) -> list:
    """Re-shoot every scene's stills with the shot grammar, each to its exact slot share (a
    scene's time is split equally between its clips). Returns a NEW list with the same shape; a
    clip that cannot be re-shot is kept as it was. Never raises."""
    try:
        stills = [[still_of(c) for c in clips] for clips in scene_clips]
        shots = shot_plan(sum(1 for row in stills for s in row if s)) if cine.get("shots", True) else []
        out, si, made, failed = [], 0, 0, 0
        for i, clips in enumerate(scene_clips):
            share = float(shares[i]) / max(1, len(clips)) if i < len(shares) else 8.0
            row = []
            for j, clip in enumerate(clips):
                new = str(Path(clip).with_name(f"{Path(clip).stem}_cine{i:03d}_{j}.mp4"))
                args = None
                if stills[i][j]:
                    if si < len(shots):
                        # a few frames over the share, so step5_build never loops the clip
                        args = shot_clip_args(str(stills[i][j]), new, shots[si], share + 0.15)
                        si += 1
                elif cine.get("letterbox"):
                    args = fit_clip_args(clip, new, cine)
                if args is None:
                    row.append(clip)
                elif run(args, new):
                    row.append(new)
                    made += 1
                else:
                    row.append(clip)
                    failed += 1
            out.append(row)
        print(f"  🎞️ cinematic shots: {made} re-shot" + (f", {failed} kept as before" if failed else ""))
        return out
    except Exception as e:  # noqa: BLE001 — the look is never worth the day's video
        print(f"  ⚠️ cinematic shots skipped ({type(e).__name__}) — plain stills")
        return scene_clips


# ------------------------------------------------------------------ the finish ---------------
def finish_chain(cine: dict) -> str:
    """grade -> vignette -> grain -> letterbox. Each part is optional. PURE."""
    parts = [GRADES.get(cine.get("grade", "warm_film"), "")]
    if cine.get("vignette"):
        parts.append("vignette=PI/5")
    if cine.get("grain"):
        # temporal + uniform: the grain changes every frame, as film does
        parts.append(f"noise=alls={int(cine['grain'])}:allf=t+u")
    if cine.get("letterbox"):
        ph = picture_height(cine)
        bar = (H - ph) // 2
        parts.append(f"crop={W}:{ph}:0:{bar},pad={W}:{H}:0:{bar}:color=black")
    return ",".join(p for p in parts if p)


def short_look(cine: dict | None) -> str:
    """The 9:16 finish: grade, vignette, grain and NEVER a letterbox. "" when off. PURE."""
    return finish_chain({**cine, "letterbox": False}) if cine else ""


def burn_args(ff: str, video: str, ass_name: str, citations: str, out: str,
              finish: str, card: str = "", card_s: float = 0.0, fade_s: float = 0.9) -> list:
    """The long video's caption pass with the finish under the captions (so the words and the
    source chip stay clean on the bars) and, optionally, the title card dissolving off the first
    seconds. The timeline does not move: the narration runs under the card. PURE."""
    inputs = ["-i", str(video)]
    graph, src = "", "[0:v]"
    if card and card_s > 0:
        inputs += ["-i", card]
        fade = min(fade_s, card_s)
        push = zoompan_filter({"kind": "push", "dir": 1, "fx": 0.5, "fy": 0.5}, card_s)
        graph = (f"[1:v]{push},format=yuva420p,setsar=1,"
                 f"fade=t=out:st={card_s - fade:.3f}:d={fade:.3f}:alpha=1[card];"
                 f"[0:v][card]overlay=0:0:eof_action=pass[titled];")
        src = "[titled]"
    chain = ",".join(p for p in (finish, f"ass={ass_name}") if p) + citations
    graph += f"{src}{chain},format=yuv420p[v]"
    return [ff, "-y", *inputs, "-filter_complex", graph, "-map", "[v]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "fast", "-crf", "21",
            "-maxrate", "12M", "-bufsize", "24M",      # grain would otherwise balloon the file
            "-c:a", "copy", "-movflags", "+faststart", str(out)]


# ------------------------------------------------------------------ the title card -----------
def _spaced_width(draw, text: str, font, gap: int) -> int:
    return sum(draw.textlength(c, font=font) + gap for c in text) - gap


def title_card(profile: dict, top: str, title: str, out, size: tuple[int, int] = (W, H),
               font_black: str = "") -> None:
    """A designed title: a soft light pooled behind the text, a letter-spaced kicker, a serif
    title measured to fit, a rule and the channel name. Text is MEASURED, never sized by
    character count; a title that cannot fit raises."""
    from PIL import Image, ImageDraw, ImageFont
    font_black = font_black or str(fv.ASSETS / "fonts" / "short.ttf")
    if not Path(font_black).exists():
        font_black = "C:/Windows/Fonts/arialbd.ttf"
    title_font = profile["title_font"] if Path(profile["title_font"]).exists() else font_black
    cw, ch = size
    bg, acc, txt = tuple(profile["bg"]), tuple(profile["accent"]), tuple(profile["text"])
    img = Image.new("RGB", (cw, ch), bg)
    glow = Image.radial_gradient("L").resize((cw, ch))          # 0 at the centre, 255 at the edge
    glow = glow.point(lambda v: int(max(0, 255 - v * 1.5) * 0.22))
    img = Image.composite(Image.new("RGB", (cw, ch), tuple(min(255, int(c * 1.9 + 20)) for c in bg)),
                          img, glow)
    d = ImageDraw.Draw(img)
    max_w = int(W * 0.74)
    size_t = 112
    while size_t > 44:
        ft = ImageFont.truetype(title_font, size_t)
        words, lines, cur = title.split(), [], ""
        for w in words:                                          # wrap to two lines at most
            trial = (cur + " " + w).strip()
            if d.textlength(trial, font=ft) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        if len(lines) <= 2 and all(d.textlength(ln, font=ft) <= max_w for ln in lines):
            break
        size_t -= 4
    else:
        raise ValueError(f"title does not fit: {title!r}")
    fk = ImageFont.truetype(font_black, 34)
    gap = 14
    line_h = int(size_t * 1.12)
    block = line_h * len(lines)
    cy = ch / 2 - block / 2 + 10
    x = cw / 2 - _spaced_width(d, top, fk, gap) / 2
    for c in top:
        d.text((x, cy - 78), c, font=fk, fill=acc)
        x += d.textlength(c, font=fk) + gap
    for i, ln in enumerate(lines):
        d.text((cw / 2 - d.textlength(ln, font=ft) / 2, cy + i * line_h), ln, font=ft, fill=txt)
    ry = cy + block + 26
    d.line([(cw / 2 - 90, ry), (cw / 2 + 90, ry)], fill=acc, width=3)
    fn = ImageFont.truetype(font_black, 24)
    name = profile["name"].upper()
    x = cw / 2 - _spaced_width(d, name, fn, 8) / 2
    for c in name:               # under the rule, inside the 2.39:1 picture
        d.text((x, ry + 70), c, font=fn, fill=tuple(int(v * 0.62) for v in txt))
        x += d.textlength(c, font=fn) + 8
    img.save(out)


def make_title_card(title: str, cine: dict, out: str) -> str:
    """The running channel's title card for this video, or "" (off, or it cannot be drawn)."""
    try:
        if float(cine.get("title_card_s", 0)) <= 0 or not str(title or "").strip():
            return ""
        colors = fv.CONFIG.get("brand_colors") or {}
        profile = {"bg": colors.get("bg", (24, 18, 12)), "accent": colors.get("accent", (212, 166, 82)),
                   "text": colors.get("accent3", (230, 214, 180)), "title_font": cine["title_font"],
                   "name": str(fv.CHANNEL_NAME)}
        title_card(profile, str(fv.TAGLINE), str(title).strip(), out)
        return str(out)
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ no title card ({type(e).__name__}: {str(e)[:120]})")
        return ""
