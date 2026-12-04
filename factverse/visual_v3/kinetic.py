"""Key lines (spec v3-CL.3 §5): a 3-8-word line, 56-72 px, at most one every 20 s on long-form,
instead of full burned-in word captions. Measured, never sized by character count.
"""
from __future__ import annotations

from pathlib import Path

from .camera import W, H, smoothstep

KEY_PX = (56, 72)          # spec §5
SAFE_X = 0.07              # spec §5: ~7 % horizontal safe margin
KEY_HOLD_S = 3.6
KEY_FADE_S = 0.45
_REPO = Path(__file__).resolve().parents[2]
SERIF_CANDIDATES = ["C:/Windows/Fonts/georgiab.ttf", str(_REPO / "assets" / "fonts" / "Inter-Black.ttf")]
SANS_CANDIDATES = [str(_REPO / "assets" / "fonts" / "Inter-Black.ttf")]


def first_font(paths: list[str]) -> str | None:
    for p in paths:
        if Path(p).is_file():
            return p
    return None


_CACHE: dict = {}


def font(path: str | None, size: int):
    from PIL import ImageFont
    key = (path, int(size))
    if key not in _CACHE:
        try:
            _CACHE[key] = ImageFont.truetype(path, int(size)) if path else ImageFont.load_default(int(size))
        except OSError:
            _CACHE[key] = ImageFont.load_default(int(size))
    return _CACHE[key]


def wrap_fit(text: str, path: str | None, start: int, floor: int, budget: float,
             max_lines: int = 2) -> tuple[int, list[str]]:
    """Largest size in [floor, start] at which `text` wraps into <= max_lines lines that each
    MEASURE inside `budget` px. At the floor it still returns the wrapped lines (caller decides)."""
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    words = str(text).split()
    for size in range(int(start), int(floor) - 1, -2):
        f = font(path, size)
        lines, cur = [], ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if d.textlength(trial, font=f) <= budget or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        if len(lines) <= max_lines and all(d.textlength(l, font=f) <= budget for l in lines):
            return size, lines
    return int(floor), lines


def key_alpha(t: float, hold: float = KEY_HOLD_S, fade: float = KEY_FADE_S) -> float:
    """Opacity of a key line `t` s after it starts. PURE."""
    if t < 0 or t > hold:
        return 0.0
    return min(smoothstep(t / fade), smoothstep((hold - t) / fade))


def key_schedule(shots: list[dict], min_gap_s: float) -> list[tuple[float, str]]:
    """(start second, text) for every shot key_text, dropping any that comes sooner than
    `min_gap_s` after the previous one (spec §5: long-form min 20 s). PURE."""
    out, last, t = [], -1e9, 0.0
    for sh in shots:
        kt = sh.get("key_text")
        if kt and t - last >= min_gap_s:
            out.append((t + 0.5, str(kt)))
            last = t
        t += float(sh.get("dur") or sh.get("seconds") or 0)
    return out


_PLATES: dict = {}


def key_layout(text: str, path: str | None) -> tuple[int, list[str], int, int, int]:
    """(size, lines, x, y, line height) of a lower-left key line. Measured."""
    budget = W * (1 - 2 * SAFE_X) * 0.62
    size, lines = wrap_fit(text, path, KEY_PX[1], KEY_PX[0], budget, max_lines=2)
    lh = int(size * 1.18)
    return size, lines, int(W * SAFE_X), int(H * 0.80) - lh * len(lines), lh


def draw_key(im, text: str, alpha: float, path: str | None, colour, shadow=(0, 0, 0)):
    """Lower-left key line on a soft dark plate; the text slides up 18 px as it fades in.
    The blurred plate is built once per text (a full-frame blur per frame cost ~0.1 s)."""
    from PIL import Image, ImageDraw, ImageFilter
    if alpha <= 0:
        return im
    size, lines, x, y, lh = key_layout(text, path)
    f = font(path, size)
    if (text, path) not in _PLATES:
        plate = Image.new("L", (W, H), 0)
        pd = ImageDraw.Draw(plate)
        wmax = max(pd.textlength(l, font=f) for l in lines)
        pd.rectangle((x - 40, y - 30, x + wmax + 60, y + lh * len(lines) + 30), fill=150)
        _PLATES[(text, path)] = plate.filter(ImageFilter.GaussianBlur(40))
    plate = _PLATES[(text, path)].point(lambda v: int(v * alpha))
    im = Image.composite(Image.new("RGB", (W, H), shadow), im, plate)
    d = ImageDraw.Draw(im, "RGBA")
    dy = int(18 * (1 - alpha))
    for i, ln in enumerate(lines):
        d.text((x, y + dy + i * lh), ln, font=f, fill=(*colour, int(255 * alpha)))
    return im
