"""
v3-CL: local end-to-end dry run for ONE clone channel — nothing is uploaded.

    python scripts/clone_dryrun.py cl-space

Runs the real pipeline (`ai_pipeline.run(publish=False)`) under FV_CHANNEL=<id>, so the
channel's own AI provider, niche prompts, voice, palette and visual source are used and
every existing gate runs (policy overlap, advice framing, fact check against the
Wikipedia source, packaging, hype screen, encoded-file QA). Then it writes, into
output/<id>/dryrun/:
  long.mp4, short.mp4, thumb.jpg, description.txt, script.json
  qa_long.jpg   12 frames across the long-form (a contact sheet to LOOK at)
  qa_short.jpg  6 frames across the first Short
  report.json   probe numbers: size, duration, fps, audio, black time, loudness
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _probe(path: str) -> dict:
    ff = shutil.which("ffprobe") or "ffprobe"
    r = subprocess.run([ff, "-v", "error", "-show_entries",
                        "stream=codec_type,width,height,r_frame_rate:format=duration",
                        "-of", "json", path], capture_output=True, text=True, timeout=60)
    try:
        d = json.loads(r.stdout or "{}")
    except ValueError:
        return {}
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    a = any(s.get("codec_type") == "audio" for s in d.get("streams", []))
    return {"w": v.get("width"), "h": v.get("height"), "fps": v.get("r_frame_rate"),
            "audio": a, "duration_s": round(float((d.get("format") or {}).get("duration") or 0), 1)}


def _filter_stats(path: str) -> dict:
    """Black time (blackdetect) and integrated loudness (ebur128) in one decode."""
    ff = shutil.which("ffmpeg") or "ffmpeg"
    r = subprocess.run([ff, "-hide_banner", "-nostats", "-i", path,
                        "-vf", "blackdetect=d=0.5:pix_th=0.10", "-af", "ebur128",
                        "-f", "null", "-"], capture_output=True, text=True, timeout=1800)
    err = r.stderr or ""
    black = sum(float(x) for x in re.findall(r"black_duration:([\d.]+)", err))
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    return {"black_s": round(black, 1), "lufs": float(lufs[-1]) if lufs else None}


def contact_sheet(video: str, out: str, n: int, cols: int, tile_w: int, tile_h: int) -> bool:
    """n evenly spaced frames, tiled — a picture of the whole video to read by eye."""
    dur = _probe(video).get("duration_s") or 0
    if dur <= 0:
        return False
    fps = n / dur
    ff = shutil.which("ffmpeg") or "ffmpeg"
    rows = -(-n // cols)
    vf = (f"fps={fps:.6f},scale={tile_w}:{tile_h}:force_original_aspect_ratio=decrease,"
          f"pad={tile_w}:{tile_h}:(ow-iw)/2:(oh-ih)/2,tile={cols}x{rows}")
    r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", video, "-vf", vf,
                        "-frames:v", "1", "-q:v", "3", out], capture_output=True, text=True,
                       timeout=900)
    return r.returncode == 0 and Path(out).exists()


def main(argv) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    cid = argv[1]
    os.environ["FV_CHANNEL"] = cid          # BEFORE any factverse import
    sys.path.insert(0, str(ROOT))
    from factverse import config as fv
    from factverse import ai_pipeline as ap

    out = fv.OUTPUT / "dryrun"
    out.mkdir(parents=True, exist_ok=True)
    print(f"== {fv.CHANNEL_NAME} ({cid}) — LLM {fv.setting('llm_provider')} — dry run, no upload")
    # run() empties temp/ (eng.cleanup) before it returns, so the script — the only
    # record of each scene's visual_query — is copied out first (v3-CL.2)
    _cleanup = ap.eng.cleanup

    def _keep_script_then_cleanup(*a, **k):
        try:
            if (fv.TEMP / "script.json").exists():
                shutil.copy2(fv.TEMP / "script.json", out / "script.json")
        except OSError:
            pass
        return _cleanup(*a, **k)
    ap.eng.cleanup = _keep_script_then_cleanup
    report = ap.run(publish=False, force_format="evergreen")
    if not report or not report.get("video"):
        print("❌ the pipeline produced no video — read the gate messages above")
        (out / "report.json").write_text(json.dumps({"ok": False, "report": report}, indent=2),
                                         encoding="utf-8")
        return 1

    def _abs(p):
        return str(p) if not p or Path(p).is_absolute() else str(fv.BASE / p)

    res = {"channel": cid, "name": fv.CHANNEL_NAME, "llm": fv.setting("llm_provider"),
           "title": report.get("title"), "format": report.get("format")}
    long_v = _abs(report.get("video"))
    shutil.copy2(long_v, out / "long.mp4")
    shorts = [_abs(s) for s in report.get("shorts") or []]
    if shorts:
        shutil.copy2(shorts[0], out / "short.mp4")
    if report.get("thumbnail") and Path(_abs(report["thumbnail"])).exists():
        shutil.copy2(_abs(report["thumbnail"]), out / "thumb.jpg")
    (out / "description.txt").write_text(
        f"{report.get('title')}\n\n{report.get('description', '')}\n\nTAGS: "
        f"{', '.join(report.get('tags') or [])}\n\nSHORTS META: "
        f"{json.dumps(report.get('shorts_meta'), ensure_ascii=False, indent=1)}", encoding="utf-8")
    if (fv.TEMP / "script.json").exists():
        shutil.copy2(fv.TEMP / "script.json", out / "script.json")

    res["long"] = {**_probe(str(out / "long.mp4")), **_filter_stats(str(out / "long.mp4"))}
    res["qa_long"] = contact_sheet(str(out / "long.mp4"), str(out / "qa_long.jpg"), 12, 4, 480, 270)
    if (out / "short.mp4").exists():
        res["short"] = {**_probe(str(out / "short.mp4")), **_filter_stats(str(out / "short.mp4"))}
        res["qa_short"] = contact_sheet(str(out / "short.mp4"), str(out / "qa_short.jpg"),
                                        6, 6, 270, 480)
    res["shorts_rendered"] = len(shorts)
    try:
        sc = json.loads((out / "script.json").read_text(encoding="utf-8"))
        res["words"] = sum(len(s["narration"].split()) for s in sc.get("scenes", []))
        res["source_url"] = sc.get("source_url")
    except Exception:
        pass
    res["ok"] = bool(res["long"].get("audio") and res["long"].get("w") == 1920
                     and res.get("qa_long"))
    (out / "report.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
