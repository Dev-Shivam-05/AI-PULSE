"""A4 (copy of C8 temp/c8_shorts/make_short.py; end line changed): cut one vertical Short (1080x1920) from a clone long video.

Layout: blurred, darkened full frame as the fill (no black bars); the long's picture cropped
ABOVE its burned-in caption band (y < 870 of 1080) and scaled up in the middle; a hook title
at the top from frame 0; word-by-word captions (gold active word, as in the long) under the
picture; a "Full video on the channel" line in the last 2.5 s.
Every burned line is MEASURED with the font that draws it (short.ttf = Arial Bold).

usage: make_short.py <name> <src.mp4> <words.json> <start_s> <end_s> "<hook>" <out.mp4>
"""
import json
import sys
from pathlib import Path

from PIL import ImageFont

sys.path.insert(0, "E:/House/E/YOUTUBE/AI-PULSE-a3/growth")
import explainer_a3 as ex  # noqa: E402  (the memory-gated, BelowNormal ffmpeg runner)

FONT_DIR = Path("E:/House/E/YOUTUBE/AI-PULSE-clones/assets/fonts")
FONT = FONT_DIR / "short.ttf"          # family "Arial", Bold
W, H = 1080, 1920
CAP_SIZE, CAP_MAX_W, CAP_Y = 84, 960, 1440      # caption >= 56 px; centre line y
HOOK_MAX, HOOK_MIN, HOOK_MAX_W = 96, 64, 980
import os
# crop height above the source's burned caption band; a 720p long burns it higher
FG_CROP = (1200, int(os.environ.get("C8_CROP_H", 870)), 360, 0)   # w, h, x, y (1920x1080)
FG_W = 1080
FG_H = round(FG_CROP[1] * FG_W / FG_CROP[0])    # 783
FG_Y = 470
END_CARD = 3.0
# Shorts pace (owner 2026-12-05, docs/spec/ai-pulse-v3-shorts-pace.md): 2% slower, applied after
# the burned text so captions move with their words.
PACE = 0.98


def width(text: str, size: int) -> int:
    f = ImageFont.truetype(str(FONT), size)
    l, t, r, b = f.getbbox(text)
    return r - l


def fit_hook(text: str) -> tuple[list, int]:
    """Largest size (96..64) at which the hook fits in <= 2 lines of HOOK_MAX_W."""
    words = text.split()
    for size in range(HOOK_MAX, HOOK_MIN - 1, -2):
        lines, cur = [], []
        for w in words:
            trial = " ".join(cur + [w])
            if cur and width(trial, size) > HOOK_MAX_W:
                lines.append(" ".join(cur))
                cur = [w]
            else:
                cur.append(w)
        lines.append(" ".join(cur))
        if len(lines) <= 2 and all(width(l, size) <= HOOK_MAX_W for l in lines):
            return lines, size
    raise SystemExit(f"hook does not fit at {HOOK_MIN}px: {text!r}")


def groups(words: list) -> list:
    """Caption cues: up to 4 words whose measured line fits CAP_MAX_W at CAP_SIZE."""
    out, cur = [], []
    for w in words:
        trial = " ".join(x["w"] for x in cur + [w])
        if cur and (len(cur) >= 4 or width(trial, CAP_SIZE) > CAP_MAX_W):
            out.append(cur)
            cur = [w]
        else:
            cur.append(w)
        if w["w"][-1:] in ".?!" and cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    for g in out:
        if width(" ".join(x["w"] for x in g), CAP_SIZE) > CAP_MAX_W:
            raise SystemExit(f"caption line too wide: {g}")
    return out


def ts(t: float) -> str:
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def esc(s: str) -> str:
    return s.replace("\\", "").replace("{", "(").replace("}", ")")


def build_ass(words: list, t0: float, dur: float, hook: str) -> str:
    lines, hsize = fit_hook(hook)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Arial,{CAP_SIZE},&H00FFFFFF,&H00FFFFFF,&H00101010,&H64000000,-1,0,0,0,100,100,0,0,1,0,0,5,60,60,0,1
Style: CapBox,Arial,{CAP_SIZE},&H00FFFFFF,&H00FFFFFF,&H40000000,&H40000000,-1,0,0,0,100,100,0,0,3,12,0,5,60,60,0,1
Style: Hook,Arial,{hsize},&H00FFFFFF,&H00FFFFFF,&H00101010,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,8,50,50,0,1
Style: End,Arial,64,&H0000D7FF,&H00FFFFFF,&H00101010,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    hook_txt = "\\N".join(esc(l) for l in lines)
    ev.append(f"Dialogue: 1,{ts(0)},{ts(dur)},Hook,,0,0,0,,{{\\pos({W // 2},{200})}}{hook_txt}")
    cues = groups(words)
    for gi, g in enumerate(cues):
        nxt = cues[gi + 1][0]["s"] - t0 if gi + 1 < len(cues) else dur
        for wi, w in enumerate(g):
            s = w["s"] - t0
            e = (g[wi + 1]["s"] - t0) if wi + 1 < len(g) else min(nxt, w["e"] - t0 + 0.6)
            parts = []
            for k, x in enumerate(g):
                t = esc(x["w"])
                parts.append("{\\c&H00D7FF&}" + t + "{\\c&HFFFFFF&}" if k == wi else t)
            # A5 dark box on its own layer (invisible text, one run): colouring a word on the
            # box layer would split it into overlapping, darker boxes
            plain = " ".join(esc(x["w"]) for x in g)
            ev.append(f"Dialogue: 0,{ts(s)},{ts(max(e, s + 0.05))},CapBox,,0,0,0,,"
                      f"{{\\pos({W // 2},{CAP_Y})\\1a&HFF&}}{plain}")
            ev.append(f"Dialogue: 1,{ts(s)},{ts(max(e, s + 0.05))},Cap,,0,0,0,,"
                      f"{{\\pos({W // 2},{CAP_Y})}}" + " ".join(parts))
    ev.append(f"Dialogue: 2,{ts(dur - END_CARD)},{ts(dur)},End,,0,0,0,,"
              f"{{\\pos({W // 2},{FG_Y + FG_H + 330})}}Full video: link below")
    return head + "\n".join(ev) + "\n"


def main():
    name, src, words_json, start, end, hook, out = sys.argv[1:8]
    start, end = float(start), float(end)
    allw = json.loads(Path(words_json).read_text(encoding="utf-8"))
    words = []
    for w in allw:
        if not (w["s"] >= start - 0.05 and w["e"] <= end + 0.05):
            continue
        # Whisper splits "$1.12" into "$1" + ".12" and "50%" into "50" + "%": rejoin
        if words and ((w["w"][:1] in ".,%" and (w["w"][1:2].isdigit() or w["w"] == "%"))
                      or (w["w"][:1] in "'-" and w["w"][1:2].isalpha())):
            words[-1] = {**words[-1], "w": words[-1]["w"] + w["w"], "e": w["e"]}
            continue
        words.append(dict(w))
    t0 = max(0.0, words[0]["s"] - 0.15)
    t1 = words[-1]["e"] + 0.45
    dur = round(t1 - t0, 3)
    work = Path(out).with_suffix("")
    ass = work.parent / f"{work.name}.ass"
    ass.write_text(build_ass(words, t0, dur, hook), encoding="utf-8")
    cw, ch, cx, cy = FG_CROP
    # ass path: forward slashes and an escaped drive colon for the filter parser
    ass_f = str(ass).replace("\\", "/").replace(":", "\\:")
    fdir = str(FONT_DIR).replace("\\", "/").replace(":", "\\:")
    # A4: a Short that starts on a chapter's first sentence would open on the long's fading
    # chapter card; A4_VSKIP holds the clean frame at +VSKIP s over the opening instead.
    vskip = float(os.environ.get("A4_VSKIP", "0"))
    VSKIP_F = (f"trim=start={vskip},setpts=PTS-STARTPTS,tpad=start_duration={vskip}:start_mode=clone,"
               if vskip else "")
    graph = (
        f"[0:v]{VSKIP_F}scale=1920:1080,setsar=1,split=2[a][b];"
        f"[a]crop={1920}:{ch}:0:0,scale=-2:{H},crop={W}:{H},boxblur=28:2,eq=brightness=-0.18[bg];"
        f"[b]crop={cw}:{ch}:{cx}:{cy},scale={FG_W}:{FG_H}[fg];"
        f"[bg][fg]overlay=0:{FG_Y},ass='{ass_f}':fontsdir='{fdir}',"
        f"fade=t=out:st={dur - 0.25}:d=0.25,format=yuv420p,settb=AVTB,setpts=PTS/{PACE}[v];"
        f"[0:a]afade=t=in:d=0.12,afade=t=out:st={dur - 0.3}:d=0.3,"
        f"atempo={PACE},loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[au]")
    cmd = ["ffmpeg", "-v", "error", "-y", "-hwaccel", "cuda", "-ss", f"{t0:.3f}", "-t", f"{dur:.3f}", "-i", src,
           "-filter_complex", graph, "-map", "[v]", "-map", "[au]",
           "-fps_mode", "passthrough", "-enc_time_base:v", "1/90000", "-video_track_timescale", "90000",
           "-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", "19", "-b:v", "0", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out]
    r = ex.run(cmd)
    if r.returncode:
        raise SystemExit(r.stderr[-1500:])
    print(json.dumps({"name": name, "out": out, "start": round(t0, 2), "dur": round(dur / PACE, 3),
                      "first_words": " ".join(w["w"] for w in words[:12])}))


if __name__ == "__main__":
    main()
