"""A4: QA for one Short - size, duration, loudness, true peak, black frames, contact sheet.

Contact sheet = 12 frames evenly spaced (first at 0.5 s so the hook shows, last 1 s before
the end so the closing line shows), tiled 6x2 at 360x640 each -> <slug>_sheet.jpg.

usage: qa_short.py <slug> [<slug> ...]   -> prints one JSON line each, writes <slug>.qa.json
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, "E:/House/E/YOUTUBE/AI-PULSE-a3/growth")
import explainer_a3 as ex  # noqa: E402  (the memory-gated, BelowNormal ffmpeg runner)


def probe(p: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,width,height,r_frame_rate:format=duration",
                        "-of", "json", str(p)], capture_output=True, text=True)
    return json.loads(r.stdout)


def main():
    for slug in sys.argv[1:]:
        mp4 = HERE / f"{slug}_short.mp4"
        info = probe(mp4)
        dur = float(info["format"]["duration"])
        v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
        r = ex.run(["ffmpeg", "-hide_banner", "-nostats", "-hwaccel", "cuda", "-i", str(mp4),
                    "-filter_complex",
                    "[0:a]ebur128=peak=true[a];[0:v]blackdetect=d=0.3:pix_th=0.10[v]",
                    "-map", "[a]", "-map", "[v]", "-f", "null", "-"])
        err = r.stderr
        summ = err[err.rfind("Summary:"):]
        lufs = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summ).group(1))
        tp = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ).group(1))
        black = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)
        n = 12
        times = [0.5 + i * (dur - 1.5) / (n - 1) for i in range(n)]
        frames = []
        for i, t in enumerate(times):
            f = HERE / f"_f_{slug}_{i:02d}.jpg"
            ex.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(mp4),
                    "-frames:v", "1", "-vf", "scale=360:640", str(f)])
            frames.append(f)
        sheet = HERE / f"{slug}_sheet.jpg"
        args = ["ffmpeg", "-v", "error", "-y"]
        for f in frames:
            args += ["-i", str(f)]
        args += ["-filter_complex", "".join(f"[{i}:v]" for i in range(n)) + f"xstack=inputs={n}:grid=6x2",
                 "-q:v", "3", str(sheet)]
        r = ex.run(args)
        if r.returncode:
            raise SystemExit(r.stderr[-1500:])
        for f in frames:
            f.unlink()
        res = {"slug": slug, "w": v["width"], "h": v["height"], "fps": v["r_frame_rate"],
               "dur": round(dur, 2), "lufs": lufs, "true_peak": tp, "black": black,
               "sheet": str(sheet)}
        (HERE / f"{slug}.qa.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
