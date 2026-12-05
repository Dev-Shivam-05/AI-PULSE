"""Re-time already-rendered Shorts to the Shorts pace and prove it with ffprobe.

    py -3 scripts/pace_shorts.py <out_dir> <file.mp4> [<file.mp4> ...] [--pace 0.98]

Runs one encode at a time on the GPU (h264_nvenc, CUDA decode). Writes <out_dir>/<name>.mp4
and <out_dir>/pace_report.json: duration and frame count before and after, and the ratio
(1 / pace = 1.0204 for 0.98). A source file is never modified or overwritten.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from factverse import config as fv  # noqa: E402
from factverse import pace  # noqa: E402


def probe(path: Path) -> dict:
    r = subprocess.run([fv.FFPROBE or "ffprobe", "-v", "error", "-count_frames",
                        "-show_entries", "stream=codec_type,duration,nb_read_frames:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True, timeout=300)
    d = json.loads(r.stdout)
    st = {s["codec_type"]: s for s in d["streams"]}
    return {"duration": round(float(d["format"]["duration"]), 3),
            "video_s": round(float(st["video"]["duration"]), 3),
            "audio_s": round(float(st["audio"]["duration"]), 3),
            "frames": int(st["video"]["nb_read_frames"])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--pace", type=float, default=0.98)
    a = ap.parse_args()
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_p = out_dir / "pace_report.json"
    report = json.loads(report_p.read_text(encoding="utf-8")) if report_p.exists() else {}
    bad = 0
    for f in a.files:
        src, dst = Path(f), out_dir / Path(f).name
        if src.resolve() == dst.resolve():
            print(f"{src.name}: refusing to overwrite the source")
            bad += 1
            continue
        if not pace.retime(str(src), str(dst), a.pace, encoder="nvenc"):
            bad += 1
            continue
        before, after = probe(src), probe(dst)
        row = {"source": str(src), "out": str(dst), "pace": a.pace, "before": before,
               "after": after, "ratio_video": round(after["video_s"] / before["video_s"], 4),
               "ratio_audio": round(after["audio_s"] / before["audio_s"], 4),
               "frames_kept": after["frames"] == before["frames"]}
        report[src.name] = row
        report_p.write_text(json.dumps(report, indent=1), encoding="utf-8")
        print(f"{src.name}: {before['duration']:.3f}s -> {after['duration']:.3f}s  "
              f"video x{row['ratio_video']}  audio x{row['ratio_audio']}  "
              f"frames {before['frames']}->{after['frames']}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
