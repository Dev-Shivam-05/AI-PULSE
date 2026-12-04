"""Render one v3-CL.3 segment from a desk folder (script.json + img_<ref>.*).

    py -3 -m factverse.visual_v3.proto <desk dir> <work dir on C:> [--channel cl-history]

Voice (edge-tts) is the master clock: each scene lasts its spoken length + a 0.35 s pause, and
its shots share that time in proportion to their planned seconds. Frames are drawn with PIL
and piped to ffmpeg (h264_nvenc when FV_ENCODER=nvenc, else libx264). Outputs in <work dir>:
segment.mp4, segment.srt, qa_sheet.jpg, qa.json.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from . import camera as cam
from . import kinetic as kin
from . import sound as snd
from .camera import FPS, H, W
from .timeline import Timeline, reveal_times

PAUSE_S = 0.35          # spec §6: dramatic pause 200-450 ms between scenes
DISSOLVE_F = 9          # spec §3: 300 ms at 30 fps, centred on the cut
KEY_GAP_S = 8.0         # a SEGMENT shows more key lines than a long-form (spec §5 note)
CROPS = [(0.5, 0.5, 1.0), (0.36, 0.46, 1.22), (0.64, 0.52, 1.18), (0.5, 0.40, 1.30)]
RECON_LABEL = "Historical reconstruction - AI illustration"
MAX_STILL_S = 10.0       # spec §2: typical shot 7-10 s; §7: never static > 12 s
NEXT_MOVE = {"push": "pan_right", "pull": "pan_left", "pan_left": "push", "pan_right": "pull"}
VOICE_RATE = "+5%"      # Ryan reads ~2.2 words/s; +5 % keeps a 190-word segment inside 90 s


def shot_plan(scenes: list[dict], scene_secs: list[float]) -> list[dict]:
    """Flatten scenes into shots with real durations (scene time split by planned seconds).
    Each illustration re-use gets the next alternate crop. PURE."""
    shots, uses = [], {}
    for sc, secs in zip(scenes, scene_secs):
        planned = [max(float(s.get("seconds") or 1), 1.0) for s in sc["shots"]] or [1.0]
        total = sum(planned)
        for s, p in zip(sc["shots"] or [{"visual_type": "illustration"}], planned):
            s = dict(s)
            dur = secs * p / total
            # spec §7 row 3: no static composition over 12 s -> a long illustration shot becomes
            # two shots of the same art (other crop, other move); the code engines may run longer
            parts = 2 if s.get("visual_type") == "illustration" and dur > MAX_STILL_S else 1
            for k in range(parts):
                s2 = dict(s, dur=dur / parts)
                if k:
                    s2["key_text"] = None
                    s2["camera"] = NEXT_MOVE.get(s.get("camera") or "push", "pan_right")
                ref = s2.get("image_ref")
                if s2.get("visual_type") == "illustration" and ref:
                    s2["crop"] = CROPS[uses.get(ref, 0) % len(CROPS)]
                    uses[ref] = uses.get(ref, 0) + 1
                shots.append(s2)
    return shots


def frame_ranges(shots: list[dict]) -> list[tuple[int, int]]:
    """[start, end) frame of each shot; ends are rounded cumulatively so drift never builds. PURE."""
    out, t = [], 0.0
    for s in shots:
        a = round(t * FPS)
        t += s["dur"]
        out.append((a, round(t * FPS)))
    return out


def srt(scenes: list[dict], scene_secs: list[float]) -> str:
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    t, out = 0.0, []
    for i, (sc, secs) in enumerate(zip(scenes, scene_secs), 1):
        out.append(f"{i}\n{ts(t)} --> {ts(t + secs - PAUSE_S)}\n{sc['narration']}\n")
        t += secs
    return "\n".join(out)


def encode_args(out: str, encoder: str | None = None) -> list[str]:
    from factverse.config import gpu_args
    return gpu_args(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                     "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                     "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], encoder)


def _probe_s(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                        "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


async def _tts(text: str, voice: str, out: Path):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=VOICE_RATE).save(str(out))


def voice_track(scenes, voice: str, work: Path) -> tuple[Path, list[float]]:
    import numpy as np
    import soundfile as sf
    parts, secs = [], []
    for sc in scenes:
        mp3 = work / f"vo_{sc['scene_num']:02d}.mp3"
        wav = mp3.with_suffix(".wav")
        if not wav.is_file():
            asyncio.run(_tts(sc["narration"], voice, mp3))
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar",
                            str(snd.SR), str(wav)], check=True)
        a, _ = sf.read(str(wav), dtype="float32")
        a = np.concatenate([a, np.zeros(int(PAUSE_S * snd.SR), dtype=np.float32)])
        parts.append(a)
        secs.append(len(a) / snd.SR)
    out = work / "voice.wav"
    sf.write(str(out), np.concatenate(parts), snd.SR, subtype="PCM_16")
    return out, secs


def render(desk: Path, work: Path, channel: str = "cl-history") -> dict:
    from PIL import Image
    work.mkdir(parents=True, exist_ok=True)
    script = json.loads((desk / "script.json").read_text(encoding="utf-8"))
    conf = json.loads((Path(__file__).resolve().parents[2] / "channels" / f"{channel}.json")
                      .read_text(encoding="utf-8"))
    colours = conf["brand_colors"]
    scenes = script["scenes"]
    imgs = {p.stem[4:]: p for p in desk.glob("img_*") if p.suffix.lower() in (".png", ".jpg", ".webp")}
    if not imgs:
        raise SystemExit("no illustrations in the desk folder")
    plates = {ref: cam.cover(Image.open(p)) for ref, p in imgs.items()}
    any_ref = sorted(plates)[0]

    voice, scene_secs = voice_track(scenes, conf.get("voice", "en-GB-RyanNeural"), work)
    shots = shot_plan(scenes, scene_secs)
    ranges = frame_ranges(shots)
    total_f = ranges[-1][1]
    serif = kin.first_font(kin.SERIF_CANDIDATES)
    sans = kin.first_font(kin.SANS_CANDIDATES)
    cream = tuple(colours["accent3"])
    vig = cam.vignette()
    keys = kin.key_schedule(shots, KEY_GAP_S)
    timelines, dust = {}, {}
    missing = sorted({s.get("image_ref") for s in shots
                      if s.get("visual_type") == "illustration" and s.get("image_ref") not in plates})

    def shot_frame(i: int, f: int):
        s = shots[i]
        a, b = ranges[i]
        n = max(b - a, 1)
        t = min(max((f - a) / n, 0.0), 1.0)
        if s["visual_type"] == "event_timeline" and script.get("timeline"):
            if i not in timelines:
                timelines[i] = Timeline(script["timeline"], s["dur"], colours,
                                        title=s.get("key_text") or "What do we actually know?",
                                        serif=serif, sans=sans)
            return timelines[i].frame((f - a) / FPS)
        ref = s.get("image_ref") if s.get("image_ref") in plates else any_ref
        im = cam.frame_of(plates[ref], s.get("camera") or "push", t, crop=s.get("crop"))
        im = im.convert("RGBA")
        if i % 2 == 0:      # simulated L2 on alternate shots (spec §3 ratio guide)
            dust.setdefault(i, cam.Dust(seed=i))
            im.alpha_composite(dust[i].layer(t, s["dur"], opacity=0.10))
        im.alpha_composite(vig)
        im = im.convert("RGB")
        from PIL import ImageDraw
        d = ImageDraw.Draw(im, "RGBA")
        f26 = kin.font(sans, 26)
        d.text((W - 70 - d.textlength(RECON_LABEL, font=f26), H - 62), RECON_LABEL, font=f26,
               fill=(*cream, 120))
        return im

    proc = subprocess.Popen(encode_args(str(work / "video.mp4")), stdin=subprocess.PIPE,
                            stderr=subprocess.DEVNULL)
    sheet_at = {int(total_f * (k + 0.5) / 12): k for k in range(12)}
    sheet = Image.new("RGB", (4 * 480, 3 * 270), (0, 0, 0))
    half = DISSOLVE_F // 2
    for f in range(total_f):
        i = next(k for k, (a, b) in enumerate(ranges) if a <= f < b)
        a, b = ranges[i]
        im = shot_frame(i, f)
        # dissolve centred on each cut: blend with the neighbour shot's (clamped) frame
        if i + 1 < len(shots) and f >= b - half:
            w = (f - (b - half)) / DISSOLVE_F
            im = Image.blend(im, shot_frame(i + 1, f), min(w, 1.0))
        elif i > 0 and f < a + half + 1:
            w = (f - (a - half)) / DISSOLVE_F
            im = Image.blend(shot_frame(i - 1, f), im, min(max(w, 0.0), 1.0))
        tsec = f / FPS
        for at, text in keys:
            al = kin.key_alpha(tsec - at)
            if al > 0:
                im = kin.draw_key(im, text, al, serif, cream)
        proc.stdin.write(im.tobytes())
        if f in sheet_at:
            k = sheet_at[f]
            sheet.paste(im.resize((480, 270)), ((k % 4) * 480, (k // 4) * 270))
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("video encode failed")

    # sound: bed + cues (shot sound notes; one tick per timeline reveal)
    cues, t = [], 0.0
    for s in shots:
        if s["visual_type"] == "event_timeline":
            cues += [(t + rt, "tick") for rt in reveal_times(len(script.get("timeline") or []), s["dur"])]
        else:
            k = snd.cue_kind(s.get("sound"))
            if k:
                cues.append((t + 0.2, k))
        t += s["dur"]
    secs = total_f / FPS
    bed = snd.write_wav(work / "bed.wav", snd.bed(secs))
    fx = snd.write_wav(work / "fx.wav", snd.place(cues, secs))
    subprocess.run(snd.mix_args(str(voice), bed, fx, str(work / "mix.wav")), check=True,
                   capture_output=True)
    if not snd.master_two_pass(str(work / "mix.wav"), str(work / "master.wav")):
        os.replace(work / "mix.wav", work / "master.wav")
    final = work / "segment.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(work / "video.mp4"), "-i",
                    str(work / "master.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-ar", str(snd.SR), "-shortest", str(final)],
                   check=True)
    (work / "segment.srt").write_text(srt(scenes, scene_secs), encoding="utf-8")
    sheet.save(work / "qa_sheet.jpg", quality=88)
    rep = {"seconds": round(_probe_s(final), 2), "frames_planned": total_f, "shots": len(shots),
           "max_shot_s": round(max(s["dur"] for s in shots), 2),
           "shots_per_min": round(len(shots) / (secs / 60), 1), "key_lines": keys,
           "cues": cues, "missing_illustrations": missing, "illustrations": sorted(plates),
           "encoder": encode_args("x")[encode_args("x").index("-c:v") + 1]}
    (work / "qa.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("desk")
    ap.add_argument("work")
    ap.add_argument("--channel", default="cl-history")
    a = ap.parse_args(argv)
    print(json.dumps(render(Path(a.desk), Path(a.work), a.channel), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
