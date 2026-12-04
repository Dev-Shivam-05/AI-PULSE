"""event_timeline - Chronicle Lane's first signature engine (spec v3-CL.3 §4).

3-5 events, 10-15 s, one reveal every 2-3 s, the camera tracking along the line. Solid gold
marker = confirmed, dashed amber ring = disputed. Spacing is NOT proportional to time and the
frame says so. Every text is MEASURED before it is drawn (CLAUDE.md trap: text sized by
character count shipped clipped on every surface).
"""
from __future__ import annotations

import math

from .camera import W, H, smoothstep
from .kinetic import font, wrap_fit

GAP = 560                 # px between events on the track
REVEAL_S = (2.0, 3.0)     # spec §4: one event every 2-3 s
LEAD_S = 0.8              # first reveal after the title has landed
POP_S = 0.45              # marker grow time
AMBER = (232, 150, 60)


def reveal_times(n: int, seconds: float) -> list[float]:
    """When each of n events appears. PURE."""
    if n <= 0:
        return []
    step = min(max((seconds - LEAD_S - 1.5) / max(n, 1), REVEAL_S[0]), REVEAL_S[1])
    return [LEAD_S + i * step for i in range(n)]


def gap_for(n: int, width: int = W) -> float:
    """Event spacing so ALL events fit inside 78 % of the frame (a half-visible label at the edge
    read as a rendering bug on the 2026-12-04 QA sheet). PURE."""
    return GAP if n <= 1 else min(GAP, width * 0.78 / (n - 1))


def camera_x(t: float, times: list[float], xs: list[float]) -> float:
    """Track x the frame centres on at time t: the midpoint between the first event and the
    newest revealed one, eased as each reveals - the camera moves, nothing leaves the frame. PURE."""
    if not xs:
        return 0.0
    x = xs[0]
    for i in range(1, len(xs)):
        if t >= times[i]:
            a, b = (xs[0] + xs[i - 1]) / 2, (xs[0] + xs[i]) / 2
            x = a + (b - a) * smoothstep((t - times[i]) / 0.9)
    return x


def _dashed_ring(d, cx, cy, r, colour, width=5, dashes=12):
    for k in range(dashes):
        a0 = k * 360 / dashes
        d.arc((cx - r, cy - r, cx + r, cy + r), a0, a0 + 360 / dashes * 0.55, fill=colour, width=width)


class Timeline:
    def __init__(self, events: list[dict], seconds: float, colours: dict, title: str = "",
                 serif: str | None = None, sans: str | None = None):
        from PIL import Image, ImageDraw
        self.ev = events[:5]
        self.seconds = seconds
        self.c = {k: tuple(v) for k, v in colours.items()}
        self.title = title
        self.serif, self.sans = serif, sans
        self.times = reveal_times(len(self.ev), seconds)
        self.gap = gap_for(len(self.ev))
        self.xs = [i * self.gap for i in range(len(self.ev))]
        bg = self.c["bg"]
        base = Image.new("RGB", (W, H), bg)
        glow = Image.new("L", (W, H), 0)
        ImageDraw.Draw(glow).ellipse((-W * 0.2, -H * 0.4, W * 1.2, H * 1.3), fill=40)
        from PIL import ImageFilter
        glow = glow.filter(ImageFilter.GaussianBlur(160))
        warm = Image.new("RGB", (W, H), tuple(min(255, int(v * 0.5 + 40)) for v in self.c["accent3"]))
        self.base = Image.composite(warm, base, glow)
        self.f_date = font(self.serif, 64)
        self.f_title = font(self.serif, 64)
        self.f_note = font(self.sans, 26)
        self.labels = []
        for e in self.ev:
            size, lines = wrap_fit(e["event"], self.serif, 42, 32, min(self.gap - 60, 520), max_lines=2)
            self.labels.append((font(self.serif, size), lines))

    def frame(self, t: float):
        from PIL import ImageDraw
        im = self.base.copy()
        d = ImageDraw.Draw(im, "RGBA")
        gold, cream = self.c["accent"], self.c["accent3"]
        cx = camera_x(t, self.times, self.xs)
        off = W / 2 - cx
        y = int(H * 0.56)
        # the line draws itself up to the newest revealed event, plus a short lead
        shown = [i for i, tt in enumerate(self.times) if t >= tt]
        end = (self.xs[shown[-1]] + self.gap * 0.45) if shown else self.xs[0] - self.gap * 0.4
        x_from = self.xs[0] - self.gap * 0.6 + off
        d.line((x_from, y, end + off, y), fill=(*cream, 150), width=4)
        for i in shown:
            k = smoothstep((t - self.times[i]) / POP_S)
            x = self.xs[i] + off
            if x < -self.gap or x > W + self.gap:
                continue
            r = 18 * k
            if self.ev[i]["status"] == "disputed":
                _dashed_ring(d, x, y, 22 * k + 1, (*AMBER, int(255 * k)))
            else:
                d.ellipse((x - r - 10, y - r - 10, x + r + 10, y + r + 10), fill=(*gold, int(50 * k)))
                d.ellipse((x - r, y - r, x + r, y + r), fill=(*gold, int(255 * k)))
            a = int(255 * smoothstep((t - self.times[i] - 0.15) / 0.5))
            lab = self.ev[i]["label"]
            tw = d.textlength(lab, font=self.f_date)
            d.text((x - tw / 2, y - 120), lab, font=self.f_date,
                   fill=(*(AMBER if self.ev[i]["status"] == "disputed" else gold), a))
            f, lines = self.labels[i]
            for j, ln in enumerate(lines):
                lw = d.textlength(ln, font=f)
                d.text((x - lw / 2, y + 48 + j * (f.size + 10)), ln, font=f, fill=(*cream, a))
            if self.ev[i]["status"] == "disputed":
                tag = "disputed"
                d.text((x - d.textlength(tag, font=self.f_note) / 2, y + 48 + len(lines) * (f.size + 10) + 6),
                       tag, font=self.f_note, fill=(*AMBER, a))
        if self.title:
            a = int(255 * smoothstep(t / 0.6))
            tw = d.textlength(self.title, font=self.f_title)
            d.text(((W - tw) / 2, H * 0.14), self.title, font=self.f_title, fill=(*cream, a))
        note = "Illustrative sequence - spacing is not to scale"
        d.text((W * 0.07, H - 70), note, font=self.f_note, fill=(*cream, 140))
        return im
