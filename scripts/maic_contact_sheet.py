"""
QA contact sheet: 12 frames of a video in one PNG, each labelled with its timestamp.

  py -3 scripts/maic_contact_sheet.py <video> <out.png> [t1 t2 ...]

Without times, the 12 frames are spread evenly (first at 0.5 s, last 0.5 s before the end).
Explicit times let a sheet sample the moments that matter (sting, lower third, each board step).
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from factverse import config as fv  # noqa: E402

N, COLS = 12, 4


def duration(video: str) -> float:
    r = subprocess.run([fv.FFPROBE or "ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", video], capture_output=True, text=True)
    return float(r.stdout.strip())


def even_times(dur: float, n: int = N) -> list[float]:
    a, b = 0.5, max(0.6, dur - 0.5)
    return [round(a + (b - a) * i / (n - 1), 2) for i in range(n)]


def main() -> int:
    video, out = sys.argv[1], sys.argv[2]
    times = [float(t) for t in sys.argv[3:]] or even_times(duration(video))
    tiles = []
    with tempfile.TemporaryDirectory() as td:
        for i, t in enumerate(times):
            p = Path(td) / f"{i:02d}.png"
            subprocess.run([fv.FFMPEG or "ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.3f}",
                            "-i", video, "-frames:v", "1", str(p)], check=True)
            tiles.append((t, Image.open(p).convert("RGB")))
        w0, h0 = tiles[0][1].size
        tw = 480
        th = round(h0 * tw / w0)
        rows = (len(tiles) + COLS - 1) // COLS
        strip = 34
        sheet = Image.new("RGB", (COLS * tw, rows * (th + strip)), (0, 0, 0))
        try:
            font = ImageFont.truetype(str(fv.ASSETS / "fonts" / "Inter-Black.ttf"), 22)
        except OSError:
            font = ImageFont.load_default()
        for k, (t, im) in enumerate(tiles):
            im = im.resize((tw, th), Image.LANCZOS)
            x, y = (k % COLS) * tw, (k // COLS) * (th + strip)
            sheet.paste(im, (x, y))
            d = ImageDraw.Draw(sheet)
            label = f"{int(t // 60)}:{t % 60:05.2f}"
            d.rectangle([x, y + th, x + tw - 1, y + th + strip - 1], fill=(224, 32, 42))
            d.text((x + 8, y + th + 4), label, font=font, fill=(255, 255, 255))
    sheet.save(out)
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
