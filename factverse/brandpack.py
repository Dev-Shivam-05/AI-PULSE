"""
ToolDojo brand pack v2 (spec docs/spec/ai-pulse-maic.md, "Brand pack").

One colour system (assets/brand/tokens.css) shared by every generated surface, and
three pieces rendered from assets/brand/brand.html the same deterministic way as the
explainer board (seek t, screenshot, encode):

  * sting      - replaces the Pillow intro bumper (branding.make_intro) when the
                 `brand_pack` switch is on; same sting audio
  * lower third- channel name + tagline, bottom-left above the caption band, once,
                 0.5 s into scene 2 (overlaid after the captions are burned)
  * outro      - replaces the Pillow outro the same way
  * end card   - closes the learning Short

Transitions: the scene dissolves already exist (`transitions`); the explainer opens
with the brand wipe. Fail soft everywhere: a failed piece returns None and the
caller keeps what it had. Playwright is imported inside _render only.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from factverse import config as fv

PAGE = fv.ASSETS / "brand" / "brand.html"
FPS = 30
STING_S = 2.0               # spec "Brand pack" table
LOWER_S = 4.5
LOWER_AT = 0.5              # seconds into scene 2
END_S = 1.6
OUTRO_S = 4.5               # the Pillow outro's length, kept
PACK_VERSION = "pack2b"     # branding's asset stamp: a pack change re-renders the bumper


def on() -> bool:
    return fv.flag("brand_pack", False)


def _ff() -> str:
    return fv.FFMPEG or "ffmpeg"


def wordmark() -> tuple[str, str]:
    from factverse import branding
    return branding._wordmark_parts()


def payload(mode: str, length: float, vertical: bool = False) -> dict:
    a, b = wordmark()
    if mode == "lower":
        # the lower third reads as a name, not a logo: the configured name as written
        a, b = str(fv.CHANNEL_NAME), ""
    from factverse import branding
    return {"mode": mode, "name": a, "accent": b, "tagline": str(fv.TAGLINE),
            "line": branding.OUTRO_LINE, "vertical": vertical, "length": length}


def frame_times(length: float, fps: int = FPS) -> list[float]:
    n = int(round(length * fps))
    return [round(i / fps, 4) for i in range(n)]


def _render(mode: str, length: float, frames_dir: Path, w: int, h: int, dpr: float,
            alpha: bool = False, vertical: bool = False) -> list[str] | None:
    try:
        from playwright.sync_api import sync_playwright
        shutil.rmtree(frames_dir, ignore_errors=True)
        frames_dir.mkdir(parents=True, exist_ok=True)
        out = []
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=dpr)
                page.goto(PAGE.resolve().as_uri())
                page.wait_for_function("window.__ready === true", timeout=15000)
                page.evaluate("c => window.__load(c)", payload(mode, length, vertical))
                for i, t in enumerate(frame_times(length)):
                    page.evaluate("t => window.__seek(t)", t)
                    path = frames_dir / f"{i:04d}.png"
                    page.screenshot(path=str(path), omit_background=alpha)
                    out.append(str(path))
            finally:
                browser.close()
        return out
    except Exception as e:  # noqa: BLE001
        print(f"  ↻ brand pack '{mode}' render failed: {type(e).__name__}: {str(e)[:120]}")
        return None


def sting_args(frames_dir: str, audio: str | None, out: str, w: int, h: int,
               length: float) -> list[str]:
    cmd = [_ff(), "-y", "-loglevel", "error", "-framerate", str(FPS),
           "-i", str(Path(frames_dir) / "%04d.png")]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += ["-t", f"{length:.3f}", "-vf", f"scale={w}:{h}:flags=lanczos,setsar=1,fps={FPS},format=yuv420p",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18"]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-af", f"apad,atrim=0:{length:.3f}"]
    return cmd + ["-movflags", "+faststart", str(out)]


def _sting_audio(length: float) -> str | None:
    from factverse import branding
    try:
        return str(branding._audio("intro.mp3", length, [
            "-f", "lavfi", "-i",
            "aevalsrc='0.20*sin(2*PI*(150+220*t)*t)*min(1,t*3)':d=1.0:s=44100",
            "-f", "lavfi", "-i",
            "aevalsrc='exp(-5*t)*(0.32*sin(2*PI*523.25*t)+0.22*sin(2*PI*783.99*t))':d=1.4:s=44100",
            "-filter_complex",
            "[1]adelay=550|550[b];[0][b]amix=inputs=2:normalize=0,afade=t=out:st=1.6:d=0.4,volume=1.3[a]",
            "-map", "[a]"]))
    except Exception:  # noqa: BLE001
        return None


def make_sting(out, vertical: bool = False) -> str | None:
    """The brand sting as an mp4 with its sound. Returns out or None."""
    t0 = time.monotonic()
    w, h = (1080, 1920) if vertical else (int(fv.VIDEO_W), int(fv.VIDEO_H))
    vw, vh, dpr = (1080, 1920, 1) if vertical else (1280, 720, w / 1280)
    fd = fv.TEMP / "brand_sting"
    try:
        frames = _render("sting", STING_S, fd, vw, vh, dpr, vertical=vertical)
        if not frames:
            return None
        r = subprocess.run(sting_args(str(fd), _sting_audio(STING_S), str(out), w, h, STING_S),
                           capture_output=True, text=True, timeout=600)
        if r.returncode != 0 or not Path(out).exists():
            print(f"  ↻ brand sting encode failed: {(r.stderr or '')[-200:]}")
            return None
        print(f"  ✨ Brand sting rendered ({time.monotonic() - t0:.0f}s)")
        return str(out)
    finally:
        shutil.rmtree(fd, ignore_errors=True)


def _outro_audio(length: float) -> str | None:
    from factverse import branding
    try:
        return str(branding._audio("outro.mp3", length, [
            "-f", "lavfi", "-i",
            "aevalsrc='0.11*sin(2*PI*261.63*t)+0.09*sin(2*PI*392.0*t)+0.07*sin(2*PI*523.25*t)'"
            f":d={length}:s=44100",
            "-af", f"afade=t=in:st=0:d=0.6,afade=t=out:st={length - 0.7}:d=0.6"]))
    except Exception:  # noqa: BLE001
        return None


def make_outro(out, vertical: bool = False) -> str | None:
    """The long-form outro in the pack's style (the Pillow one used another font and
    emblem, so a pack video ended off-brand). Same length and sound. out or None."""
    w, h = (1080, 1920) if vertical else (int(fv.VIDEO_W), int(fv.VIDEO_H))
    vw, vh, dpr = (1080, 1920, 1) if vertical else (1280, 720, w / 1280)
    fd = fv.TEMP / "brand_outro"
    try:
        frames = _render("outro", OUTRO_S, fd, vw, vh, dpr, vertical=vertical)
        if not frames:
            return None
        r = subprocess.run(sting_args(str(fd), _outro_audio(OUTRO_S), str(out), w, h, OUTRO_S),
                           capture_output=True, text=True, timeout=600)
        return str(out) if r.returncode == 0 and Path(out).exists() else None
    finally:
        shutil.rmtree(fd, ignore_errors=True)


def end_card(out, vertical: bool = True) -> str | None:
    """Silent end card (the learning Short adds its own audio tail)."""
    w, h = (1080, 1920) if vertical else (int(fv.VIDEO_W), int(fv.VIDEO_H))
    vw, vh, dpr = (1080, 1920, 1) if vertical else (1280, 720, w / 1280)
    fd = fv.TEMP / "brand_end"
    try:
        frames = _render("end", END_S, fd, vw, vh, dpr, vertical=vertical)
        if not frames:
            return None
        r = subprocess.run(sting_args(str(fd), None, str(out), w, h, END_S),
                           capture_output=True, text=True, timeout=600)
        return str(out) if r.returncode == 0 and Path(out).exists() else None
    finally:
        shutil.rmtree(fd, ignore_errors=True)


def overlay_args(video: str, frames_dir: str, out: str, at: float) -> list[str]:
    """The lower third's RGBA frames, shifted to `at`, over the finished video. Audio
    is copied untouched."""
    return [_ff(), "-y", "-loglevel", "error", "-i", str(video),
            "-framerate", str(FPS), "-itsoffset", f"{at:.3f}",
            "-i", str(Path(frames_dir) / "%04d.png"),
            "-filter_complex",
            f"[1:v]scale={int(fv.VIDEO_W)}:{int(fv.VIDEO_H)},format=rgba[lt];"
            f"[0:v][lt]overlay=0:0:eof_action=pass:enable='between(t,{at:.3f},{at + LOWER_S:.3f})'[v]",
            "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-c:a", "copy", "-movflags", "+faststart", str(out)]


def lower_third_at(starts: list | None, after_s: float = 0.0) -> float | None:
    """When scene 2 opens with a full-frame card, `after_s` is that card's slot: the lower
    third waits for it (quality-v3 sample 2026-12-05: it covered the stat card's label)."""
    if not starts or len(starts) < 2:
        return None
    return round(float(starts[1]) + max(0.0, float(after_s or 0.0)) + LOWER_AT, 3)


def apply_lower_third(video: str, at: float | None) -> str:
    """Overlay the lower third once at `at` (content timeline). Returns the video
    path — the same path on success (replaced atomically) and on failure."""
    if not on() or at is None:
        return video
    fd = fv.TEMP / "brand_lower"
    tmp = str(Path(video).with_name(Path(video).stem + "_lt.mp4"))
    try:
        frames = _render("lower", LOWER_S, fd, 1280, 720, int(fv.VIDEO_W) / 1280, alpha=True)
        if not frames:
            return video
        r = subprocess.run(overlay_args(video, str(fd), tmp, at), capture_output=True, text=True,
                           timeout=1800)
        if r.returncode == 0 and Path(tmp).exists() and Path(tmp).stat().st_size > 100000:
            Path(tmp).replace(video)
            print(f"  ✨ Lower third at {at:.1f}s")
            return video
        print(f"  ↻ lower third overlay failed: {(r.stderr or '')[-200:]}")
    except Exception as e:  # noqa: BLE001
        print(f"  ↻ lower third failed: {type(e).__name__}: {e}")
    finally:
        shutil.rmtree(fd, ignore_errors=True)
        Path(tmp).unlink(missing_ok=True)
    return video
