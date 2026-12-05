"""
OpenMAIC-style animated explainers (spec docs/spec/ai-pulse-maic.md).

A long-form video gets ONE "how it works" board: a scene of the script is drawn as a
whiteboard explainer — title, then 3-5 steps that appear on the word that speaks
them, joined by a drawn connector, a laser dot on the newest step and a spotlight
dimming the rest (OpenMAIC's spotlight / laser / reveal actions). The board REPLACES
that scene's clips (a scene's time is split equally between its clips, so stacking
would squeeze them) and is rendered to the scene's exact length after the narration
timings exist (the C.3 law).

The same page renders a 1080x1920 board for the learning Short
(scripts/make_learning_short.py).

Truth gate (the only refusal here, and it refuses the BOARD, never the video): every
number on the board must be spoken in that scene. Fail soft everywhere: place()
returns None and the scene keeps its clips. Playwright is imported inside render()
only — CI's test job does not install it.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import time
from pathlib import Path

from factverse import config as fv

# ------------------------------------------------------------------ locked values
# Every number below is written in docs/spec/ai-pulse-maic.md, section "Explainer".
W, H = 1280, 720            # layout px; screenshots at DPR 1.5 = 1920x1080 (the canvas)
SW, SH = 1080, 1920         # the learning Short, DPR 1
FPS = 30
CRF, PRESET = "18", "veryfast"
KINDS = ("flow", "steps")
MIN_STEPS, MAX_STEPS = 3, 5
MAX_STEPS_V = 6             # the learning Short: one board for ~50 s needs a beat every ~10 s
TITLE_WORDS, LABEL_WORDS, DETAIL_WORDS = 6, 4, 12
MIN_SCENE_S, MAX_SCENE_S = 6.0, 45.0
INTRO_S = 0.6               # spec E7: the wipe (0.45 s) is done and step 1 is ON at 0.6 s
OUTRO_S = 0.8               # every step lit, nothing new, before the cut
STEP_ANIM_S = 0.55          # one step's reveal (card rise + connector draw)
IDLE_FPS = 6                # still stretches are captured sparsely; ffmpeg holds frames
PAGE = fv.ASSETS / "explainer" / "explainer.html"

_NUM = re.compile(r"\d+(?:[.,]\d+)?")


# ------------------------------------------------------------------ the model's field
def _text(v, max_words: int) -> str:
    s = re.sub(r"\s+", " ", str(v or "")).strip().strip('"').replace("*", "")
    return " ".join(s.split()[:max_words]) if s else ""


def normalize(raw, max_steps: int = MAX_STEPS) -> dict | None:
    """Coerce the writer's `explainer` field (raw LLM output is never type-safe).
    Returns {kind, title, scene_num, steps:[{label, detail, cue}]} or None."""
    if not isinstance(raw, dict):
        return None
    steps_in = raw.get("steps")
    if isinstance(steps_in, str):
        steps_in = [{"label": p} for p in re.split(r"\s*(?:->|→|;|\n)\s*", steps_in) if p.strip()]
    if not isinstance(steps_in, list):
        return None
    steps = []
    for s in steps_in:
        if isinstance(s, str):
            s = {"label": s}
        if not isinstance(s, dict):
            continue
        label = _text(s.get("label"), LABEL_WORDS)
        if not label:
            continue
        steps.append({"label": label, "detail": _text(s.get("detail"), DETAIL_WORDS),
                      "cue": _text(s.get("cue"), 4)})
    if not (MIN_STEPS <= len(steps) <= max_steps):
        return None
    title = _text(raw.get("title"), TITLE_WORDS)
    if not title:
        return None
    kind = str(raw.get("kind") or "flow").strip().lower()
    try:
        scene_num = int(raw.get("scene_num") or raw.get("scene") or 0)
    except (TypeError, ValueError):
        scene_num = 0
    return {"kind": kind if kind in KINDS else "flow", "title": title,
            "scene_num": scene_num, "steps": steps}


def _norm_words(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9.%' ]", " ", str(text).lower()).split()


def numbers_ok(ex: dict, narration: str) -> bool:
    """Truth gate: a number on the board must be SPOKEN in its scene ("40%" on screen
    with "forty percent" in the voice fails too — the writer writes digits)."""
    spoken = set(_NUM.findall(narration.replace(",", "")))
    shown = [ex["title"]] + [s["label"] + " " + s["detail"] for s in ex["steps"]]
    return all(n in spoken for t in shown for n in _NUM.findall(t.replace(",", "")))


def pick_scene(script: dict, ex: dict) -> int | None:
    """0-based index of the scene the board draws. The writer's scene_num is a hint:
    a rewrite pass may renumber scenes, so the scene whose narration shares the most
    words with the board wins (ties go to the hint). Never the hook (scene 1) or the
    last scene (the close)."""
    scenes = script.get("scenes") or []
    if len(scenes) < 3:
        return None
    board = {w for s in ex["steps"] for w in _norm_words(s["label"] + " " + s["detail"])
             if len(w) > 3}
    best, best_score = None, 0.0
    for i in range(1, len(scenes) - 1):
        nw = set(_norm_words(scenes[i].get("narration", "")))
        score = len(board & nw) + (0.5 if i == ex.get("scene_num", 0) - 1 else 0.0)
        if score > best_score:
            best, best_score = i, score
    return best if best_score >= 1.0 else None


# ------------------------------------------------------------------ timing
def scene_words(words: list, start: float, end: float) -> list:
    return [w for w in (words or []) if start - 0.05 <= float(w[0]) < end]


def _cue_time(cue: str, sw: list, start: float) -> float | None:
    toks = _norm_words(cue)
    if not toks:
        return None
    flat = [_norm_words(w[2])[0] if _norm_words(w[2]) else "" for w in sw]
    for i in range(len(flat) - len(toks) + 1):
        if flat[i:i + len(toks)] == toks:
            return float(sw[i][0]) - start
    return None


def reveal_times(ex: dict, dur: float, sw: list | None = None, start: float = 0.0) -> list[float]:
    """When each step appears, in seconds from the board's first frame. A cue spoken in
    the scene wins; otherwise the steps share [INTRO_S, dur - OUTRO_S - STEP_ANIM_S]
    evenly. Always increasing, never before INTRO_S, never after the last slot.
    Step 1 is pinned to INTRO_S: a board that waits for its first cue is an empty board
    (review of MAIC.1: 1.5 s of title + wipe bar)."""
    n = len(ex["steps"])
    lo, hi = INTRO_S, max(INTRO_S, dur - OUTRO_S - STEP_ANIM_S)
    even = [lo + (hi - lo) * k / max(1, n - 1) for k in range(n)] if n > 1 else [lo]
    out, prev = [], -1.0
    for k, s in enumerate(ex["steps"]):
        t = _cue_time(s.get("cue", ""), sw or [], start) if sw else None
        t = even[k] if t is None or not (lo <= t <= hi) else t
        if k == 0:
            t = lo
        t = max(t, prev + 0.35 if prev >= 0 else lo)
        out.append(round(min(t, hi), 3))
        prev = out[-1]
    return out


def frame_times(reveals: list[float], dur: float, fps: int = FPS, idle: int = IDLE_FPS) -> list[float]:
    """Full rate while something moves (intro, each reveal), sparse otherwise."""
    busy = [(0.0, INTRO_S + 0.2)] + [(t, t + STEP_ANIM_S + 0.25) for t in reveals]
    busy.append((max(0.0, dur - OUTRO_S), dur))
    ts = set()
    for a, b in busy:
        t = a
        while t < min(b, dur):
            ts.add(round(t, 3))
            t += 1.0 / fps
    t = 0.0
    while t < dur:
        ts.add(round(t, 3))
        t += 1.0 / idle
    return sorted(x for x in ts if 0 <= x < dur)


def concat_list(frames: list[tuple[str, float]], length: float) -> str:
    lines = ["ffconcat version 1.0"]
    for i, (path, t) in enumerate(frames):
        nxt = frames[i + 1][1] if i + 1 < len(frames) else length
        p = str(path).replace("\\", "/").replace("'", "'\\''")
        lines += [f"file '{p}'", f"duration {max(0.001, nxt - t):.3f}"]
    if frames:
        lines.append(f"file '{str(frames[-1][0]).replace(chr(92), '/')}'")
    return "\n".join(lines) + "\n"


def encode_args(list_path: str, out_mp4: str, w: int, h: int, length: float) -> list[str]:
    # bt470bg tags: a scene joined by dissolve drops frames when its clips' colour
    # tags differ (CLAUDE.md, v3-P.2) — every generated clip carries the same ones.
    return [fv.FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
            "-i", list_path,
            "-vf", f"fps={FPS},scale={w}:{h}:flags=lanczos,format=yuv420p,"
                   "setparams=range=tv:colorspace=bt470bg:color_primaries=bt470bg:color_trc=smpte170m",
            "-t", f"{length:.3f}", "-c:v", "libx264", "-preset", PRESET, "-crf", CRF,
            "-colorspace", "bt470bg", "-color_range", "tv", "-an", out_mp4]


# ------------------------------------------------------------------ render
def board_payload(ex: dict, dur: float, reveals: list[float], vertical: bool = False,
                  kicker: str = "HOW IT WORKS") -> dict:
    return {"kind": ex["kind"], "title": ex["title"], "kicker": kicker,
            "steps": [{"label": s["label"], "detail": s["detail"]} for s in ex["steps"]],
            "reveals": reveals, "length": round(dur, 3), "vertical": vertical,
            "brand": str(fv.CHANNEL_NAME)}


def render(ex: dict, dur: float, out_mp4: str, reveals: list[float],
           vertical: bool = False, kicker: str = "HOW IT WORKS") -> str | None:
    """Seek the deterministic page frame by frame (OpenMAIC's hyperframes idea: the
    page is a pure function of t) and encode. Returns out_mp4 or None."""
    t0 = time.monotonic()
    fdir = fv.TEMP / ("explainer_frames_v" if vertical else "explainer_frames")
    vw, vh, dpr = (SW, SH, 1) if vertical else (W, H, 1.5)
    ow, oh = (SW, SH) if vertical else (int(fv.VIDEO_W), int(fv.VIDEO_H))
    try:
        from playwright.sync_api import sync_playwright
        shutil.rmtree(fdir, ignore_errors=True)
        fdir.mkdir(parents=True, exist_ok=True)
        frames = []
        board = board_payload(ex, dur, reveals, vertical, kicker)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": vw, "height": vh},
                                        device_scale_factor=dpr)
                page.goto(PAGE.resolve().as_uri())
                page.wait_for_function("window.__ready === true", timeout=15000)
                unfit = page.evaluate("b => window.__load(b)", board)
                if unfit:
                    print(f"  ↻ explainer text does not fit: {unfit}")
                    return None
                for i, t in enumerate(frame_times(reveals, dur)):
                    page.evaluate("t => window.__seek(t)", t)
                    path = fdir / f"{i:05d}.png"
                    page.screenshot(path=str(path))
                    frames.append((str(path), t))
            finally:
                browser.close()
        lst = fdir / "list.txt"
        lst.write_text(concat_list(frames, dur), encoding="utf-8")
        r = subprocess.run(encode_args(str(lst), str(out_mp4), ow, oh, dur),
                           capture_output=True, text=True, timeout=900)
        if r.returncode != 0 or not Path(out_mp4).exists() or Path(out_mp4).stat().st_size < 10000:
            print(f"  ↻ explainer encode failed: {(r.stderr or '')[-200:]}")
            return None
        print(f"  🧑‍🏫 Explainer rendered: {dur:.1f}s, {len(frames)} frames, "
              f"{time.monotonic() - t0:.0f}s")
        return str(out_mp4)
    except Exception as e:  # noqa: BLE001 — an explainer must never cost the video
        print(f"  ↻ explainer render failed: {type(e).__name__}: {str(e)[:160]}")
        return None
    finally:
        shutil.rmtree(fdir, ignore_errors=True)


# ------------------------------------------------------------------ the pipeline seam
def place(script: dict, scene_clips: list, durs: list | None, words: list | None) -> dict | None:
    """Replace one scene's clips with the explainer board, rendered to that scene's
    exact duration. Returns {"scene", "seconds", "path"} or None (scene untouched).
    Call AFTER every inject_* and BEFORE screencap.recut / step5_build."""
    try:
        if not fv.flag("explainers", False) or not isinstance(script, dict):
            return None
        if fv.flag("quality_v3", False):
            # spec ai-pulse-quality-v3 "Diagrams": the same field, drawn as a motion diagram
            from factverse import flowanim
            return flowanim.place(script, scene_clips, durs, words)
        ex = normalize(script.get("explainer"))
        if not ex or not scene_clips or not durs or len(durs) != len(scene_clips):
            return None
        i = pick_scene(script, ex)
        if i is None:
            print("  🧑‍🏫 Explainer: no scene matches the board — skipped.")
            return None
        narration = str(script["scenes"][i].get("narration", ""))
        if not numbers_ok(ex, narration):
            print("  🧑‍🏫 Explainer: a number on the board is not spoken in its scene — skipped.")
            return None
        dur = float(durs[i])
        if not (MIN_SCENE_S <= dur <= MAX_SCENE_S):
            print(f"  🧑‍🏫 Explainer: scene {i + 1} is {dur:.1f}s (needs {MIN_SCENE_S:.0f}-"
                  f"{MAX_SCENE_S:.0f}s) — skipped.")
            return None
        start = sum(float(d) for d in durs[:i])
        sw = scene_words(words or [], start, start + dur)
        reveals = reveal_times(ex, dur, sw, start)
        out = render(ex, dur, str(fv.TEMP / "explainer_slot.mp4"), reveals)
        if not out:
            return None
        scene_clips[i] = [out]
        print(f"  🧑‍🏫 Explainer '{ex['title']}' replaces scene {i + 1} ({dur:.1f}s)")
        return {"scene": i, "seconds": round(dur, 3), "path": out}
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ explainer placement failed ({type(e).__name__}: {e})")
        return None


# ------------------------------------------------------------------ the writer's rule
WRITER_RULE = (
    "- explainer: ONE \"how it works\" board drawn over the scene that explains the mechanism\n"
    "  (never scene 1, never the last scene). {\"scene_num\": N, \"kind\": \"flow\" or \"steps\",\n"
    f"  \"title\": <= {TITLE_WORDS} words, \"steps\": {MIN_STEPS}-{MAX_STEPS} items "
    f"{{\"label\": <= {LABEL_WORDS} words, \"detail\": <= {DETAIL_WORDS} words,\n"
    "  \"cue\": 1-3 words copied from that scene's narration where this step is spoken}}.\n"
    "  \"flow\" = a process with arrows (A feeds B feeds C); \"steps\" = an ordered how-to.\n"
    "  Every number on the board must be spoken in that scene, written in digits.")
WRITER_JSON = ('"explainer":{"scene_num":4,"kind":"flow","title":"...","steps":'
               '[{"label":"...","detail":"...","cue":"..."}]},\n')
WRITER_JSON_V3 = ('"explainer":{"scene_num":3,"kind":"architecture","title":"...","nodes":'
                  '[{"id":"a","label":"...","sub":"...","cue":"..."}],"edges":[["a","b"]]},\n')
