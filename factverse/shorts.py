"""
9:16 Shorts builder.

Cuts each Short from the CLEAN content video (before long-form captions), reframes
to vertical, adds hook + CTA overlays, burns 9:16-SIZED live captions (so they fit
the vertical frame instead of being chopped), and wraps it with a short vertical
intro + outro.
"""
from __future__ import annotations

import difflib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

from PIL import Image, ImageDraw

from factverse import config as fv
from factverse import captions as cap
from factverse import cinematic
from factverse import branding as br
from factverse import pace
from factverse import storyboard as sb

sys.path.insert(0, str(fv.BASE / "scripts"))
import factverse_engine as eng  # noqa: E402

VW, VH = 1080, 1920


def _ff() -> str:
    return fv.FFMPEG or "ffmpeg"


def _ensure_font():
    """drawtext crashes without an explicit font on this ffmpeg (no fontconfig).
    Copy a Windows font once and reference it by relative name (cwd) to dodge the
    colon-escaping that breaks the filtergraph."""
    fdir = fv.ASSETS / "fonts"
    fdir.mkdir(parents=True, exist_ok=True)
    fp = fdir / "short.ttf"
    if not fp.exists():
        for src in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf",
                    "C:/Windows/Fonts/arial.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
            try:
                shutil.copy(src, str(fp))
                break
            except Exception:
                continue
    return fdir


def _overlay_font(size):
    """The font drawtext will ACTUALLY use, so the wrap measures what it burns.
    br._font prefers Segoe UI Bold while _ensure_font copies Arial Bold to
    short.ttf — measuring with the wrong face lets a fitted line still overflow.
    """
    from PIL import ImageFont
    fp = fv.ASSETS / "fonts" / "short.ttf"
    if fp.exists():
        try:
            return ImageFont.truetype(str(fp), size)
        except Exception:
            pass
    return br._font(size)


# --------------------------------------------------------------- vertical bumpers
def _make_vintro(out):
    dur, n = 1.3, int(br.FPS * 1.3)
    fr = br._frames_dir("vintro_fr")
    logo = br._logo(int(VW * 0.84))
    for i in range(n):
        t = i / (n - 1)
        base = Image.new("RGBA", (VW, VH), br.BG + (255,))
        a = br._ease(min(1.0, t / 0.5))
        sc = 0.92 + 0.08 * a
        lg = br._alpha(logo.resize((int(logo.width * sc), int(logo.height * sc)), Image.LANCZOS), a)
        base.alpha_composite(lg, ((VW - lg.width) // 2, (VH - lg.height) // 2))
        base.convert("RGB").save(fr / f"{i:04d}.png")
    audio = br._audio("intro.mp3", dur, [
        "-f", "lavfi", "-i",
        "aevalsrc='0.2*sin(2*PI*(180+260*t)*t)*min(1,t*4)':d=1.3:s=44100"])
    br._encode(fr, audio, out, dur, VW, VH)


def _make_voutro(out):
    dur, n = 2.6, int(br.FPS * 2.6)
    fr = br._frames_dir("voutro_fr")
    logo = br._logo(int(VW * 0.72))
    sub = br._white_text("SUBSCRIBE", br._font(88))
    small = br._white_text(br.OUTRO_LINE, br._font(48), color=br.SUBT)
    for i in range(n):
        t = i / (n - 1)
        base = Image.new("RGBA", (VW, VH), br.BG + (255,))
        a = br._ease(min(1.0, t / 0.3))
        base.alpha_composite(br._alpha(logo, a), ((VW - logo.width) // 2, int(VH * 0.24)))
        if t > 0.25:
            pulse = 1.0 + 0.05 * math.sin((t - 0.25) * 2 * math.pi * 2.2)
            bw, bh = int(640 * pulse), int(156 * pulse)
            bx, by = (VW - bw) // 2, int(VH * 0.46)
            ImageDraw.Draw(base).rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2, fill=br.RED + (255,))
            base.alpha_composite(sub, (bx + (bw - sub.width) // 2, by + (bh - sub.height) // 2))
            base.alpha_composite(br._alpha(small, br._clamp((t - 0.35) / 0.2)),
                                 ((VW - small.width) // 2, by + bh + 40))
        base.convert("RGB").save(fr / f"{i:04d}.png")
    audio = br._audio("outro.mp3", dur, [
        "-f", "lavfi", "-i",
        "aevalsrc='0.11*sin(2*PI*261.63*t)+0.09*sin(2*PI*392.0*t)+0.07*sin(2*PI*523.25*t)':d=2.6:s=44100",
        "-af", "afade=t=in:st=0:d=0.5,afade=t=out:st=2.0:d=0.5"])
    br._encode(fr, audio, out, dur, VW, VH)


def ensure_vertical_bumpers():
    intro, outro = fv.BRAND_ASSETS / "intro_v.mp4", fv.BRAND_ASSETS / "outro_v.mp4"
    if not br.bumper_ok(intro):
        _make_vintro(intro)
    if not br.bumper_ok(outro):
        _make_voutro(outro)
    return intro, outro


# --------------------------------------------------------------- shorts
# Viral Shorts spec: content from frame one (NO intro bumper — the first 0.5s
# decides the swipe), <=35s (loopable), cut snapped to a real narration boundary,
# hook text over the first 3.5s, watermark branding throughout, no outro so the
# loop lands back on the hook.
MAX_SHORT = 35
HOOK_MARGIN = 60          # keep the hook clear of the vertical frame's edges
last_hooks: list[str] = []   # v3-G.3a: set by make_shorts, read by ai_pipeline.normalize_shorts_meta
# v3-S.1: the narration each output Short carries, in output order — the native
# concept Short is written to answer the crop control's own question
last_windows: list[str] = []
last_boards: dict = {}      # v3-CL.6: board Short file -> its fact report (clone_short)
HOOK_SIZES = (64, 50)     # the two sizes the overlay has always used


def _wrap_hook(hook: str, font_for):
    """Wrap the hook to at most 2 lines that MEASURE inside the 1080px frame.

    The old wrap used a 16-character budget and, on reaching 2 lines, `break`-ed
    with the pending word still in `cur` — which was then silently dropped: the
    in-spec 6-word hook "Anthropic benchmark methodology quietly changed again"
    was published as "Anthropic" / "benchmark". gates.fact_check verifies the
    FULL hook_text, so that cut also broke the fact-check contract. Returns
    (lines, fontsize); a hook that will not fit two lines at the smaller size is
    ellipsised, so the cut is at least visible.
    """
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    budget = VW - 2 * HOOK_MARGIN
    words = str(hook or "").split()
    if not words:
        return [], HOOK_SIZES[0]
    for size in HOOK_SIZES:
        f = font_for(size)
        lines, cur = [], ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if cur and d.textlength(trial, font=f) > budget:
                lines.append(cur)
                cur = w
            else:
                cur = trial
        if cur:
            lines.append(cur)
        if len(lines) <= 2 and all(d.textlength(l, font=f) <= budget for l in lines):
            return lines, size
    # will not fit twice even at the smallest size — cut visibly, not silently
    f = font_for(HOOK_SIZES[-1])
    lines, cur = [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if cur and d.textlength(trial, font=f) > budget:
            lines.append(cur)
            cur = w
            if len(lines) == 2:
                break
        else:
            cur = trial
    if len(lines) < 2 and cur:
        lines.append(cur)
    lines = lines[:2]
    while lines and d.textlength(lines[-1] + "…", font=f) > budget and " " in lines[-1]:
        lines[-1] = lines[-1].rsplit(" ", 1)[0]
    if lines:
        lines[-1] = lines[-1] + "…"
    return lines, HOOK_SIZES[-1]


# growth C4 (`shorts_name_subject`): a Short that never says what it is about loses the
# swipe ("Faked madness to save his life" on a dam story: 10% stayed to watch).
SUBJECT_MAX_WORDS = 4
SUBJECT_MAX_CHARS = 24      # one word wider than this does not fit the hook overlay
_SUBJECT_FILLER = {"a", "an", "the", "of", "and", "how", "why", "what", "ai", "vs", "to", "in"}


def subject_of(script) -> str:
    """The few words that name this video, or "" when none can be taken safely.
    A tool video is its repo or model name; a story or explainer is the head of its title
    when that head is short ("FantasticML: ..."). A roundup has many subjects."""
    if not isinstance(script, dict) or script.get("format") == "roundup":
        return ""
    url = str(script.get("source_url") or "")
    if "en.wikipedia.org/wiki/" in url:        # an explainer's subject is its source article
        from urllib.parse import unquote
        name = unquote(url.split("/wiki/", 1)[1].split("#")[0]).replace("_", " ")
        name = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
        return name if len(name) <= 32 else ""
    if script.get("format") == "tool":
        head = str(script.get("signal_title") or script.get("title") or "").split(":")[0]
        name = head.split("/")[-1].strip()
    else:
        name = re.split(r"[:?|\u2013\u2014]| - ", str(script.get("title") or ""))[0].strip()
        if len(name.split()) > SUBJECT_MAX_WORDS:
            return ""
    name = re.sub(r"[<>*`]", "", name).strip()
    if len(name) > SUBJECT_MAX_CHARS:
        parts = re.split(r"(?<=[-_ ])", name)
        short = ""
        for part in parts:
            if len(short + part) > SUBJECT_MAX_CHARS:
                break
            short += part
        name = short.strip("-_ ")
    return name


def names_subject(line: str, subject: str) -> bool:
    squash = re.sub(r"[^a-z0-9]", "", str(line).lower())
    if re.sub(r"[^a-z0-9]", "", subject.lower()) in squash:
        return True
    words = [w for w in re.findall(r"[a-z0-9]+", subject.lower()) if w not in _SUBJECT_FILLER]
    have = set(re.findall(r"[a-z0-9]+", str(line).lower()))
    return bool(words) and all(w in have for w in words)


def name_subject(line: str, subject: str) -> str:
    """`line`, led by the subject when it does not already name it. No claim is added."""
    line = " ".join(str(line or "").split())
    if not subject or not line or names_subject(line, subject):
        return line
    return f"{subject}: {line}"


# growth C4 (`shorts_length`): how long a cut Short runs, and where it stops.
#   "shorts_length": {"min": 20, "max": 50, "prefer": [25, 40]}   seconds as PUBLISHED (after pace)
# With the key the cut always ends on a full sentence of the script; without it the cut is the
# fixed MAX_SHORT one as before.
END_TAIL_S = 0.3            # breath after the last word, never into the next one
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])[\"')\]”’]*\s+(?=[\"'(\[“‘]?[A-Z0-9])")
_NOT_AN_END = re.compile(r"(?:^|\s)(?:(?:[A-Za-z]\.)+|e\.g\.|i\.e\.|vs\.|Dr\.|Mr\.|Mrs\.|Ms\.|Prof\.|"
                         r"St\.|Mt\.|No\.|approx\.|Fig\.)$", re.I)


def length_rule():
    """(min, prefer_low, prefer_high, max) in published seconds, or None (switch off)."""
    raw = fv.setting("shorts_length", None)
    try:
        if isinstance(raw, str):
            raw = json.loads(raw)
        lo, hi = float(raw["min"]), float(raw["max"])
        plo, phi = (float(x) for x in raw["prefer"])
    except (TypeError, ValueError, KeyError):
        return None
    return (lo, plo, phi, hi) if 0 < lo <= plo <= phi <= hi else None


def _sentences(text: str) -> list:
    out, held = [], ""
    for part in _SENTENCE_BREAK.split(str(text or "").strip()):
        held = f"{held} {part}".strip()
        if held and not _NOT_AN_END.search(held):      # "U.S. Navy" is one sentence
            out.append(held)
            held = ""
    return out + ([held] if held else [])


def sentence_ends(script, words) -> list:
    """PURE. When each script sentence's last word finishes being spoken. The spoken words carry
    no punctuation, so the script's sentences are matched onto them; a sentence whose last word
    does not match is left out rather than guessed."""
    tokens, lasts = [], []
    for scene in (script or {}).get("scenes", []) or []:
        for sentence in _sentences(scene.get("narration") if isinstance(scene, dict) else ""):
            cleaned = [cap._clean_word(w) for w in sentence.split()]
            cleaned = [c.lower() for c in cleaned if any(ch.isalnum() for ch in c)]
            if cleaned:
                tokens += cleaned
                lasts.append(len(tokens) - 1)
    heard = [str(w[2]).lower() for w in words]
    match = {}
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=heard, b=tokens, autojunk=False).get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            for k in range(j2 - j1):
                match[j1 + k] = i1 + k
    return sorted(float(words[match[j]][1]) for j in lasts if j in match)


def cut_length(start: float, words, ends: list, vdur: float, rule: tuple, speed: float = 1.0):
    """PURE. Source seconds from `start` to the best sentence end, or None when no sentence ends
    inside the allowed window. Preferred band first, then closest to its middle."""
    lo, plo, phi, hi = rule
    best = None
    for end in ends:
        if not start < end <= vdur:
            continue
        following = min((float(w[0]) for w in words if float(w[0]) >= end - 0.001), default=vdur)
        stop = min(end + END_TAIL_S, max(end, following - 0.02), vdur)
        if following <= end + 0.001:
            stop = end - 0.002                          # the next word starts at once
        length = stop - start
        out = length / (speed or 1.0)
        if not lo <= out <= hi:
            continue
        key = (max(plo - out, 0.0, out - phi), abs(out - (plo + phi) / 2))
        if best is None or key < best[0]:
            best = (key, length)
    return round(best[1], 3) if best else None


def sentence_window(sn: int, start: float, scene_starts, words, ends: list, vdur: float,
                    rule: tuple, speed: float, taken: list):
    """PURE. (start, length) for scene `sn`: from the scene's own start, else from an earlier
    scene's (a scene near the end has too little left) as long as that does not overlap a Short
    already cut. None when there is no such window."""
    if not scene_starts:                                # no scene times: begin after a sentence
        start = max((e for e in ends if e <= start), default=0.0)
    earlier = [float(x) for x in reversed(list(scene_starts or [])[:max(sn - 1, 0)])]
    for i, s0 in enumerate([start] + earlier):
        length = cut_length(s0, words, ends, vdur, rule, speed)
        if length and (i == 0 or all(s0 + length <= a or s0 >= a + n for a, n in taken)):
            return s0, length
    return None


def normalize_moments(raw, num_scenes: int) -> list:
    """Coerce eng.find_best_moments' RAW LLM output into indexable moments.

    `find_best_moments` ends in `return d["moments"]` on parsed Gemini JSON, and
    make_shorts sliced and indexed it directly: a string scene_num raised
    TypeError inside min(), a null hook_text raised AttributeError on .split(),
    and a dict-shaped "moments" raised on the slice — unwinding past the finished
    video, the thumbnail and every record_run call, so the day's render died with
    no ledger row of any status. Same class as the C.1 `tags` comma-string.
    """
    if not isinstance(raw, list):
        return []
    out = []
    for m in raw:
        if not isinstance(m, dict):
            continue
        try:
            sn = int(float(m.get("scene_num", 3)))
        except (TypeError, ValueError):
            sn = 3
        hook = m.get("hook_text")
        # v3-R: markdown emphasis from the model was drawn literally on a published
        # hook ("What the robot *can't* do yet") — _esc does not touch it
        hook = "" if hook is None else re.sub(r"[*`]", "", str(hook)).strip()
        if not hook:
            continue
        out.append({"scene_num": max(1, min(sn, max(1, int(num_scenes)))),
                    "hook_text": hook})
    return out


def storyboard_mux_args(vis: str, content_video: str, start: float, length: float,
                        overlays: str, out: str) -> list[str]:
    """v3-G.1: the storyboard picture + the SAME audio slice and overlays as the
    control arm (hook, watermark, CTA) — only the picture differs between arms."""
    return [fv.FFMPEG or "ffmpeg", "-y", "-i", str(vis), "-ss", str(start), "-i", str(content_video),
            "-t", str(length), "-map", "0:v:0", "-map", "1:a:0", "-vf", f"setsar=1,{overlays}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-c:a", "aac", "-b:a", "128k", str(out)]


def _storyboard_raw(content_video, start, length, words, source_domain, overlays,
                    fonts_dir, tag, idx) -> str | None:
    """Plan + render + mux one storyboard Short; None (with the reason logged) on
    ANY failure, so the caller runs today's crop path instead (spec row 12)."""
    reason = "unknown"
    try:
        sub = [(max(0.0, s - start), max(0.0, e - start), w) for (s, e, w) in words
               if start <= s < start + length]
        board = sb.plan(sub, length, source_domain) if sub else None
        if not sub:
            reason = "no narration words in the window"
        elif not board:
            reason = "no usable storyboard"
        else:
            vis = sb.render(board, str(fv.TEMP / f"sb_vis{tag}_{idx}.mp4"), sub)
            if not vis:
                reason = "render failed"
            else:
                raw = fv.TEMP / f"sh_sbraw{tag}_{idx}.mp4"
                r = subprocess.run(storyboard_mux_args(vis, content_video, start, length, overlays, str(raw)),
                                   cwd=str(fonts_dir), capture_output=True, text=True, timeout=600)
                if r.returncode == 0 and raw.exists() and raw.stat().st_size > 10000:
                    return str(raw)
                reason = "mux failed"
    except Exception as e:  # noqa: BLE001 — the control path must still run
        reason = type(e).__name__
    print(f"  ↻ storyboard short fell back: {reason}")
    return None


def caption_args(raw: str, ass_name: str, final: str, p: float = 1.0) -> list:
    """PURE. The last pass: burn the captions, and - when the Shorts pace is not 1.0 -
    stretch picture and sound AFTER the burn, so every caption moves with its word."""
    vf, audio, extra = f"ass={ass_name}", ["-c:a", "copy"], []
    if p != 1.0:
        vf = f"{vf},{pace.video_filter(p)}"
        audio = ["-af", pace.audio_filter(p), "-c:a", "aac", "-b:a", "128k"]
        extra = list(pace.TIMING)
    return [_ff(), "-y", "-i", str(raw), "-vf", vf, *extra,
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            *audio, "-movflags", "+faststart", str(final)]


def crop_vf(overlays: str, look: str = "") -> str:
    """PURE. The 9:16 centre cut. `look` (cinematic grade/vignette/grain) goes under the text."""
    base = f"crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale={VW}:{VH},setsar=1"
    return ",".join(p for p in (base, look, overlays) if p)


def make_shorts(content_video, script, words, scene_starts=None,
                cta_text="Full video on the channel", max_count=3, tag="",
                source_domain="", today=None, storyboard=None):
    vdur = eng.dur(content_video)
    num_sc = len(script.get("scenes", []))
    if vdur <= 0 or num_sc <= 0:
        return []
    scene_dur = vdur / num_sc
    moments = normalize_moments(eng.find_best_moments(script), num_sc)
    if not moments:
        print("  ⚠️ No usable Shorts moments returned — skipping Shorts this run.")
        return []
    brand = fv.CHANNEL_NAME
    fonts_dir = _ensure_font()
    speed = pace.pace()          # Shorts narrate slower than the long they are cut from
    out_shorts = []
    # v3-G.3a: each output Short's fact-checked hook, in output order — the honest
    # fallback title when the metadata model reaches for hype
    last_hooks.clear()
    last_windows.clear()
    last_boards.clear()
    # v3-G.1 row 2: one Short a day is drawn from its own narration (the A/B arm).
    # v3-S.1: run() passes storyboard=False when the native concept Short takes
    # that slot, so both rendered Shorts here are crop excerpts.
    sb_on = fv.flag("storyboard_shorts", False) if storyboard is None else bool(storyboard)
    engine_idx = sb.engine_index(today or date.today()) if sb_on else None
    print(f"\n[6/10] 📱 Creating {max_count} vertical Shorts (9:16, loop-cut, no bumpers)...")

    subject = subject_of(script) if fv.flag("shorts_name_subject", False) else ""
    rule = length_rule()
    ends = sentence_ends(script, words) if rule else []
    taken: list = []                # (start, length) of the Shorts cut so far
    for idx, m in enumerate(moments[:max_count]):
        sn = m["scene_num"]
        hook = name_subject(m["hook_text"], subject)   # the first line on screen
        # snap to the real start of the chosen scene's narration when we have it
        if scene_starts and sn - 1 < len(scene_starts):
            start = max(0.0, float(scene_starts[sn - 1]))
        else:
            start = max(0, (sn - 1) * scene_dur)
        if rule:
            window = sentence_window(sn, start, scene_starts, words, ends, vdur, rule, speed, taken)
            if not window:
                print(f"    ⚠️ Short {idx+1}: no full-sentence cut of {rule[0]:g}-{rule[3]:g}s; skipped")
                continue
            start, length = window
        else:
            length = min(MAX_SHORT, vdur - start)
            if length < 15:
                start = max(0, start - 30)
                length = min(MAX_SHORT, vdur - start)
            if length < 15:
                continue
        taken.append((start, length))
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")

        def _esc(t):
            return (t.replace("\\", "").replace("'", "").replace('"', "")
                     .replace(":", "\\:").replace("%", "%%"))

        # Long hooks overflow the 1080px frame — wrap to <=2 lines by MEASURED
        # width, dropping no word (see _wrap_hook).
        hlines, hsize = _wrap_hook(hook, _overlay_font)
        hook_draws = "".join(
            f"drawtext=fontfile=short.ttf:text='{_esc(l)}':fontsize={hsize}:fontcolor=white:"
            f"borderw=5:bordercolor=black:x=(w-text_w)/2:y=h*0.10+{i * (hsize + 26)}:"
            f"enable='between(t,0,3.5)',"
            for i, l in enumerate(hlines))

        cta = _esc(cta_text)
        overlays = (
            f"{hook_draws}"
            f"drawtext=fontfile=short.ttf:text='{brand}':fontsize=42:fontcolor=white:borderw=2:bordercolor=black:x=44:y=54,"
            f"drawtext=fontfile=short.ttf:text='{cta}':fontsize=46:fontcolor=yellow:borderw=2:bordercolor=black:"
            f"x=(w-text_w)/2:y=h*0.82:enable='gt(t,{length-5})'"
        )
        raw = fv.TEMP / f"sh_raw{tag}_{idx}.mp4"
        sb_raw = (_storyboard_raw(content_video, start, length, words, source_domain, overlays,
                                  fonts_dir, tag, idx) if idx == engine_idx else None)
        if sb_raw:
            raw = Path(sb_raw)
        else:
            vf = crop_vf(overlays, cinematic.short_look(cinematic.current()))
            # -ss BEFORE -i (input seeking): timestamps reset to 0, so the drawtext
            # enable= windows (hook first 3.5s, CTA last 6s) land where intended.
            rc = subprocess.run(fv.gpu_args([_ff(), "-y", "-ss", str(start), "-i", str(content_video), "-t", str(length),
                                 "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "22",
                                 "-c:a", "aac", "-b:a", "128k", str(raw)]),
                                cwd=str(fonts_dir), capture_output=True, text=True, timeout=600)
        if not raw.exists() or raw.stat().st_size < 10000:
            try:
                (fv.LOGS / "shorts_error.log").write_text((rc.stderr or "")[-2000:], encoding="utf-8")
            except Exception:
                pass
            print(f"    ❌ Short {idx+1} cut failed")
            continue

        # 9:16-sized live captions for just this window — this IS the final short
        # (content from frame one; the loop lands straight back on the hook)
        # "_sb_" is how run() labels the A/B arm in the ledger (spec derived detail)
        final = fv.SHORTS / f"short{tag}_{idx+1}{'_sb' if sb_raw else ''}_{ts}.mp4"
        done = False
        sub = [(max(0.0, s - start), max(0.0, e - start), w) for (s, e, w) in words if start <= s < start + length]
        if sub:
            ass = cap.build_ass(sub, str(fv.TEMP / f"sh{tag}_{idx}.ass"),
                                play_w=VW, play_h=VH, fontsize=68, max_words=3, margin_v=620)
            ap = Path(ass)
            r = subprocess.run(caption_args(str(raw), ap.name, str(final), speed),
                               cwd=str(ap.parent), capture_output=True, text=True, timeout=600)
            done = r.returncode == 0 and final.exists() and final.stat().st_size > 10000
            if not done and speed != 1.0:
                # the stretch must never cost the captions: burn them at normal pace instead
                print("    ↻ slower caption pass failed; burning captions at normal pace")
                r = subprocess.run(caption_args(str(raw), ap.name, str(final)),
                                   cwd=str(ap.parent), capture_output=True, text=True, timeout=600)
                done = r.returncode == 0 and final.exists() and final.stat().st_size > 10000
            if not done:
                try:
                    (fv.LOGS / "shorts_error.log").write_text((r.stderr or "")[-2000:], encoding="utf-8")
                except Exception:
                    pass
        if not done:
            # captions failed or no words in window — ship the hooked raw cut
            try:
                if speed == 1.0 or not pace.retime(str(raw), str(final), speed):
                    shutil.copy2(str(raw), str(final))     # a normal-pace Short beats none
                done = final.exists() and final.stat().st_size > 10000
            except Exception:
                done = False
        if done:
            print(f"    ✅ {final.name}")
            out_shorts.append(str(final))
            last_hooks.append(hook)
            last_windows.append(" ".join(str(w[2]) for w in words if start <= w[0] < start + length))
        else:
            print(f"    ⚠️ Short {idx+1} failed (see logs/shorts_error.log)")

    print(f"  ✅ {len(out_shorts)} vertical Shorts created")
    return out_shorts
