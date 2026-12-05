"""
Text-on-frame check (spec docs/spec/ai-pulse-quality-v3.md, "Text").

Every text box that is burned on a frame must be at least the minimum size, at most two
lines, inside the safe area and not overflowing its box. Two surfaces are checked:

  * HTML surfaces (the motion diagram): the page reports every text element it laid out
    (`flow.html` __load -> texts/boxes); `check_report` judges that report.
  * Captions (ASS): `check_ass` measures each caption line with the font that will be
    drawn, at the size libass will draw it in VIDEO pixels.

A failure is a list of human-readable problems; an empty list passes. The caller decides
what "fails the render" means: the diagram is dropped (the scene keeps its clips — the
fail-soft law), a sample render raises `TextCheckError`. Pure functions except the
font measurement (Pillow), no ffmpeg, no network.
"""
from __future__ import annotations

import re
from pathlib import Path

# ------------------------------------------------------------------ locked values (spec "Text")
MIN_PX = {"long": {"body": 44, "title": 72},      # 1920x1080
          "short": {"body": 56, "title": 72}}     # 1080x1920
MAX_LINES = 2
SAFE = {"long": (96, 54, 1824, 1026),             # 5 % side margins, 5 % top/bottom (x0, y0, x1, y1)
        "short": (54, 96, 1026, 1824)}
CAPTION_TOP = {"long": 820, "short": 1400}        # diagram text stays above the caption band


class TextCheckError(RuntimeError):
    pass


def _kind(vertical: bool) -> str:
    return "short" if vertical else "long"


def check_report(report: dict, vertical: bool = False) -> list[str]:
    """Judge a page's text report. PURE."""
    k = _kind(vertical)
    mins = MIN_PX[k]
    x0, y0, x1, y1 = SAFE[k]
    problems = []
    if not isinstance(report, dict) or not report.get("texts"):
        return ["no text report"]
    for t in report["texts"]:
        tid, role = t.get("id", "?"), t.get("role", "body")
        px, ln = float(t.get("px") or 0), int(t.get("lines") or 0)
        if px < mins.get(role, mins["body"]) - 0.01:
            problems.append(f"{tid}: {px:.0f} px < {mins.get(role, mins['body'])} px ({t.get('text', '')!r})")
        if ln > MAX_LINES:
            problems.append(f"{tid}: {ln} lines > {MAX_LINES} ({t.get('text', '')!r})")
        if t.get("overflow"):
            problems.append(f"{tid}: text overflows its box ({t.get('text', '')!r})")
    boxes = report.get("boxes") or []
    title = next((b for b in boxes if b.get("id") == "title"), None)
    for b in boxes:
        if title is not None and b is not title and _overlap(b, title):
            problems.append(f"{b.get('id', '?')}: overlaps the title")
    for b in boxes:
        bx, by, bw, bh = (float(b.get(n) or 0) for n in ("x", "y", "w", "h"))
        if bx < x0 - 0.5 or by < y0 - 0.5 or bx + bw > x1 + 0.5 or by + bh > y1 + 0.5:
            problems.append(f"{b.get('id', '?')}: outside the safe area")
        if b.get("id", "").startswith("node") and by + bh > CAPTION_TOP[k] + 0.5:
            problems.append(f"{b.get('id')}: runs into the caption band (bottom {by + bh:.0f} > "
                            f"{CAPTION_TOP[k]})")
    return problems


def _overlap(a: dict, b: dict) -> bool:
    ax, ay, aw, ah = (float(a.get(n) or 0) for n in ("x", "y", "w", "h"))
    bx, by, bw, bh = (float(b.get(n) or 0) for n in ("x", "y", "w", "h"))
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


# ------------------------------------------------------------------ captions (ASS)
_STYLE = re.compile(r"^Style:[ \t]*([^,\n]+),([^,\n]+),(\d+(?:\.\d+)?),", re.M)
_PLAYY = re.compile(r"^PlayResY:\s*(\d+)", re.M)
_PLAYX = re.compile(r"^PlayResX:\s*(\d+)", re.M)
_TAG = re.compile(r"\{[^}]*\}")


def _font(name: str, px: int):
    from PIL import ImageFont
    cands = {"arial": ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"]}.get(
        name.strip().lower(), [name])
    for c in cands + ["arialbd.ttf", "DejaVuSans-Bold.ttf"]:
        for root in ("", "C:/Windows/Fonts/", "/usr/share/fonts/truetype/dejavu/"):
            try:
                return ImageFont.truetype(root + c, px)
            except OSError:
                continue
    return None


def caption_lines(ass_text: str) -> list[tuple[str, str]]:
    """(style, plain text) of every Dialogue line. PURE."""
    # the [Events] Format line says how many fields precede Text (captions.build_ass
    # writes no MarginV, so a fixed field count would mis-split its lines)
    fields = ["Layer", "Start", "End", "Style", "Name", "MarginL", "MarginR", "MarginV", "Effect", "Text"]
    ev = ass_text.split("[Events]", 1)[-1]
    for line in ev.splitlines():
        if line.startswith("Format:"):
            fields = [f.strip() for f in line[len("Format:"):].split(",")]
            break
    si, n = fields.index("Style") if "Style" in fields else 3, len(fields)
    out = []
    for line in ev.splitlines():
        if not line.startswith("Dialogue:"):
            continue
        parts = line[len("Dialogue:"):].split(",", n - 1)
        if len(parts) < n:
            continue
        plain = _TAG.sub("", parts[-1]).replace("\\h", " ").strip()
        out.append((parts[si].strip(), plain))
    return out


def check_ass(ass_path: str, video_w: int, video_h: int, vertical: bool = False) -> list[str]:
    """Every caption line >= the body minimum in VIDEO px, <= 2 lines, and as wide as the
    safe area at most (measured with the caption font, bold, at the drawn size)."""
    try:
        s = Path(ass_path).read_text(encoding="utf-8")
    except OSError as e:
        return [f"captions unreadable: {e}"]
    k = _kind(vertical)
    play_y = int((_PLAYY.search(s) or [0, video_h])[1])
    play_x = int((_PLAYX.search(s) or [0, video_w])[1])
    styles = {m[0].strip(): (m[1].strip(), float(m[2])) for m in _STYLE.findall(s)}
    scale_y, scale_x = video_h / max(1, play_y), video_w / max(1, play_x)
    x0, _y0, x1, _y1 = SAFE[k]
    safe_w = (x1 - x0) * video_w / (1080 if vertical else 1920)
    problems, seen = [], set()
    for style, plain in caption_lines(s):
        font_name, size = styles.get(style, ("Arial", 50.0))
        px = size * scale_y
        if px < MIN_PX[k]["body"] - 0.01:
            problems.append(f"caption {plain!r}: {px:.0f} px < {MIN_PX[k]['body']} px")
        rows = [r for r in plain.split("\\N")]
        if len(rows) > MAX_LINES:
            problems.append(f"caption {plain!r}: {len(rows)} lines > {MAX_LINES}")
        f = _font(font_name, max(1, int(round(px))))
        for r in rows:
            if f is None or (r, px) in seen:
                continue
            seen.add((r, px))
            # libass draws in PlayRes x units scaled by scale_x; Pillow measures at px
            w = f.getlength(r) * (scale_x / scale_y)
            if w > safe_w + 0.5:
                problems.append(f"caption {r!r}: {w:.0f} px wide > safe {safe_w:.0f} px")
    return problems


MIN_CONTRAST = 4.5          # WCAG AA for body text (spec X12)


def _lum(rgb) -> float:
    """WCAG relative luminance of an sRGB triple 0-255. PURE."""
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(fg, bg) -> float:
    a, b = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def _ass_rgb(colour: str):
    """&HAABBGGRR -> (r, g, b). PURE."""
    h = colour.strip().upper().replace("&H", "").rjust(8, "0")[-8:]
    return int(h[6:8], 16), int(h[4:6], 16), int(h[2:4], 16)


def _style_rows(ass_text: str) -> list[dict]:
    fmt, rows = None, []
    for line in ass_text.split("[Events]", 1)[0].splitlines():
        if line.startswith("Format:"):
            fmt = [f.strip() for f in line[len("Format:"):].split(",")]
        elif line.startswith("Style:") and fmt:
            vals = [v.strip() for v in line[len("Style:"):].split(",", len(fmt) - 1)]
            if len(vals) == len(fmt):
                rows.append(dict(zip(fmt, vals)))
    return rows


def check_ass_band(ass_path: str, video_h: int, band_alpha: float, band_top: int) -> list[str]:
    """Spec X11/X12: every caption colour (active and pending word) reaches MIN_CONTRAST
    against the WORST background the band can show (black at band_alpha over pure white),
    and every caption line sits inside the band (top measured with the font's own ascent +
    descent, never estimated)."""
    try:
        s = Path(ass_path).read_text(encoding="utf-8")
    except OSError as e:
        return [f"captions unreadable: {e}"]
    play_y = int((_PLAYY.search(s) or [0, video_h])[1])
    k = video_h / max(1, play_y)
    shade = round(255 * (1 - band_alpha))
    worst_bg = (shade, shade, shade)
    problems = []
    lines = caption_lines(s)
    max_rows = max([len(p.split("\\N")) for _, p in lines] or [1])
    for st in _style_rows(s):
        for key in ("PrimaryColour", "SecondaryColour"):
            c = contrast(_ass_rgb(st.get(key, "&H00FFFFFF")), worst_bg)
            if c < MIN_CONTRAST:
                problems.append(f"caption {key} contrast {c:.1f}:1 < {MIN_CONTRAST}:1 on the band")
        try:
            px = float(st.get("Fontsize", 50)) * k
            bottom = (play_y - float(st.get("MarginV", 0))) * k
            f = _font(st.get("Fontname", "Arial"), max(1, int(round(px))))
            asc, desc = f.getmetrics() if f else (px, 0)
            top = bottom - max_rows * (asc + desc)
            if top < band_top - 0.5:
                problems.append(f"caption top {top:.0f} px is above the band ({band_top} px)")
        except (TypeError, ValueError):
            problems.append("caption style unreadable")
    return problems


def enforce(problems: list[str], what: str, strict: bool) -> bool:
    """Print the problems; raise in strict mode (the sample renders). True = passed."""
    if not problems:
        print(f"  ✅ text check: {what} passes")
        return True
    for p in problems[:8]:
        print(f"  ❌ text check: {what}: {p}")
    if strict:
        raise TextCheckError(f"{what}: {len(problems)} text problem(s): {problems[0]}")
    return False
