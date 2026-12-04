"""Camera moves on one still + code-drawn atmosphere layers (spec v3-CL.3 §3).

L1 = eased push / pull / pan on the plate. Simulated L2 = up to two atmosphere layers (dust,
haze) drifting FASTER than the plate, which reads as depth without a depth model (debate R2 Q1:
no torch/cv2 on the production PC).
"""
from __future__ import annotations

import math
import random

W, H, FPS = 1920, 1080, 30
ZOOM_A, ZOOM_B = 1.03, 1.09          # spec §3: push 1.03 -> 1.09, pull the reverse
PAN_FRAC = 0.03                       # spec §3: a pan crosses 3 % of the frame width
FG_DRIFT = 0.02                       # spec §3: foreground layer drift 1.5-2.5 % of width
ATMOS_OPACITY = (0.04, 0.12)          # spec §3: atmosphere layer opacity 4-12 %


def smoothstep(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def camera_at(kind: str, t: float) -> tuple[float, float]:
    """(zoom, x-offset as a fraction of width) at normalised time t. PURE.
    Pans hold a mid zoom so the plate never shows an edge."""
    e = smoothstep(t)
    if kind == "pull":
        return ZOOM_B + (ZOOM_A - ZOOM_B) * e, 0.0
    if kind in ("pan_left", "pan_right"):
        sign = -1.0 if kind == "pan_left" else 1.0
        return (ZOOM_A + ZOOM_B) / 2, sign * PAN_FRAC * (e - 0.5)
    return ZOOM_A + (ZOOM_B - ZOOM_A) * e, 0.0          # push (default)


def cover(img, w: int = W, h: int = H, overscan: float = 1.0):
    """Scale `img` to cover w*overscan x h*overscan, centre-cropped. Returns RGB."""
    from PIL import Image
    img = img.convert("RGB")
    tw, th = int(w * overscan), int(h * overscan)
    s = max(tw / img.width, th / img.height)
    img = img.resize((max(tw, round(img.width * s)), max(th, round(img.height * s))), Image.LANCZOS)
    x, y = (img.width - tw) // 2, (img.height - th) // 2
    return img.crop((x, y, x + tw, y + th))


def frame_of(plate, kind: str, t: float, w: int = W, h: int = H, crop: tuple | None = None):
    """One camera frame from `plate` (already covering w x h). `crop` = (cx, cy, scale) re-frames
    the same illustration as a different shot (debate R2 Q3: "alternate crop")."""
    from PIL import Image
    zoom, dx = camera_at(kind, t)
    cx, cy, sc = crop or (0.5, 0.5, 1.0)
    zoom *= sc
    vw, vh = plate.width / zoom, plate.height / zoom
    x0 = min(max(cx * plate.width - vw / 2 + dx * plate.width, 0), plate.width - vw)
    y0 = min(max(cy * plate.height - vh / 2, 0), plate.height - vh)
    # affine sampling keeps sub-pixel motion smooth (an integer crop would judder at 0.2 px/frame)
    a = vw / w
    return plate.transform((w, h), Image.AFFINE, (a, 0, x0, 0, a, y0), resample=Image.BICUBIC)


class Dust:
    """Deterministic dust motes drifting across the frame faster than the plate."""

    def __init__(self, seed: int, n: int = 70, w: int = W, h: int = H, colour=(240, 220, 180)):
        rnd = random.Random(seed)
        self.w, self.h, self.colour = w, h, colour
        self.p = [(rnd.random(), rnd.random(), rnd.uniform(1.2, 3.6), rnd.uniform(0.3, 1.0),
                   rnd.uniform(0, math.tau)) for _ in range(n)]

    def layer(self, t: float, seconds: float, opacity: float = 0.10):
        """RGBA layer at normalised time t of a `seconds`-long shot."""
        from PIL import Image, ImageDraw
        im = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        drift = FG_DRIFT * self.w * t
        for x, y, r, a, ph in self.p:
            px = (x * self.w + drift * (0.6 + a)) % self.w
            py = (y * self.h + 12 * math.sin(ph + t * seconds * 0.6)) % self.h
            alpha = int(255 * min(opacity * 2.2 * a, 0.5))
            d.ellipse((px - r, py - r, px + r, py + r), fill=(*self.colour, alpha))
        return im


def haze(w: int = W, h: int = H, colour=(200, 170, 130), opacity: float = 0.08):
    """A soft bottom-up haze band (the 'foreground haze' of a smoke shot)."""
    from PIL import Image
    g = Image.linear_gradient("L").resize((w, h)).point(lambda v: int(v * opacity))
    im = Image.new("RGBA", (w, h), (*colour, 0))
    im.putalpha(g)
    return im


def vignette(w: int = W, h: int = H, strength: float = 0.45):
    """Static dark vignette (cached by the caller)."""
    from PIL import Image, ImageFilter
    m = Image.new("L", (w // 8, h // 8), 0)
    from PIL import ImageDraw
    ImageDraw.Draw(m).ellipse((-w // 40, -h // 40, w // 8 + w // 40, h // 8 + h // 40), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(w // 60)).resize((w, h), Image.BICUBIC)
    a = m.point(lambda v: int((255 - v) * strength))
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    im.putalpha(a)
    return im
