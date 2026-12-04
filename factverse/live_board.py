"""
v3-CL: the space clone's live board (debate 2026-12-04, row 3).

Four panels from KEYLESS public feeds, drawn with PIL into one 1920x1080 frame:
  01 ISS TRACKER      wheretheiss.at (position, altitude, speed, day/night) + the ground
                      track it has flown this session, on a lat/lon grid
  02 SOLAR WIND       NOAA SWPC real-time solar wind (speed, density, Bz) + Kp index
  03 SPACE WEATHER    NOAA SWPC alerts (latest products, with their issue time)
  04 SPACE EVENTS     Launch Library 2 next launches (countdowns) + JPL CAD asteroid
                      close approaches (distance in lunar distances, speed)

Rules (debate R2 (c)): poll each feed at its own interval (ISS 10 s, NOAA 60 s, alerts
5 min, launches 10 min = 6/h of LL2's 15/h, JPL 60 min), cache the last good value,
draw a STALE badge on any panel older than 3x its interval, and show each source's own
timestamp. Every fetch is fail-soft and bounded (sources._get: wall clock + byte cap).
No LLM call is made by the board.
"""
from __future__ import annotations

import datetime as _dt
import json
import math
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from factverse import config as fv
from factverse import sources

W, H = 1920, 1080
FEEDS = {
    # name: (url, poll seconds)
    "iss": ("https://api.wheretheiss.at/v1/satellites/25544", 10),
    # NOAA retired products/solar-wind/*-1-day.json (404 on 2026-12-04); the RTSW feeds are
    # ~3 MB each (several days, newest first), so they are polled every 5 min, not 60 s
    "plasma": ("https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json", 300),
    "mag": ("https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json", 300),
    "kp": ("https://services.swpc.noaa.gov/json/planetary_k_index_1m.json", 60),
    "alerts": ("https://services.swpc.noaa.gov/products/alerts.json", 300),
    "launches": ("https://ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=4&mode=list", 600),
    "cad": ("https://ssd-api.jpl.nasa.gov/cad.api?date-min=now&dist-max=0.05&sort=date&limit=4", 3600),
}
STALE_FACTOR = 3
FEED_MAX_BYTES = 8_000_000      # the RTSW files are ~3 MB today; the cap is a disk/RAM guard
AU_PER_LD = 1 / 389.17          # 1 lunar distance = 384,400 km = 1/389.17 au
TRACK_MAX = 600                 # ISS ground-track points kept (10 s apart = 100 min = 1 orbit+)


def _rgb(name, default):
    from factverse import branding
    return branding._rgb(name, default)


BG = _rgb("bg", (6, 10, 28))
ACC = _rgb("accent", (255, 196, 77))
ACC2 = _rgb("accent2", (94, 140, 255))
ACC3 = _rgb("accent3", (170, 120, 255))
INK = (236, 240, 250)
DIM = (140, 152, 180)
PANEL = tuple(min(255, c + 10) for c in BG)
RED = (239, 68, 68)


def _font(size: int, mono: bool = False):
    name = "JetBrainsMono-Regular.ttf" if mono else "Inter-Black.ttf"
    try:
        return ImageFont.truetype(str(fv.FONTS / name), size)
    except OSError:
        return ImageFont.load_default()


def fit(draw, text: str, width: int, size: int, mono: bool = False, floor: int = 14):
    """The largest font <= size whose MEASURED width fits (CLAUDE.md: never size by chars).
    Below the floor the text is cut by whole words with an ellipsis."""
    text = str(text)
    for s in range(size, floor - 1, -2):
        f = _font(s, mono)
        if draw.textlength(text, font=f) <= width:
            return text, f
    f = _font(floor, mono)
    words = text.split()
    while words and draw.textlength(" ".join(words) + "…", font=f) > width:
        words.pop()
    return (" ".join(words) + "…") if words else "", f


# ------------------------------------------------------------------ data
class Feeds:
    """Last good value per feed + when it was fetched. poll() only fetches what is due."""

    def __init__(self, state_file: Path | None = None):
        self.data: dict = {}
        self.at: dict = {}
        self.track: list = []
        self.state_file = state_file

    def due(self, name: str, now: float) -> bool:
        return now - self.at.get(name, 0) >= FEEDS[name][1]

    def poll(self, now: float | None = None) -> list:
        now = now or time.time()
        got = []
        for name, (url, _) in FEEDS.items():
            if not self.due(name, now):
                continue
            raw = sources._get(url, max_bytes=FEED_MAX_BYTES, wall_s=30.0)
            try:
                val = json.loads(raw) if raw else None
            except ValueError:
                val = None
            if val is None:
                # keep the old value; mark the attempt so a dead feed is not hammered
                self.at.setdefault(name, 0)
                continue
            self.data[name], self.at[name] = val, now
            got.append(name)
            if name == "iss" and isinstance(val, dict):
                try:
                    self.track.append((float(val["latitude"]), float(val["longitude"])))
                    self.track = self.track[-TRACK_MAX:]
                except (KeyError, TypeError, ValueError):
                    pass
        return got

    def stale(self, name: str, now: float | None = None) -> bool:
        now = now or time.time()
        return name not in self.data or now - self.at.get(name, 0) > FEEDS[name][1] * STALE_FACTOR


def _active(rows) -> list[dict]:
    """RTSW rows, oldest first, keeping the spacecraft NOAA marks active for each minute."""
    if not isinstance(rows, list):
        return []
    keep = [r for r in rows if isinstance(r, dict) and r.get("active") is True]
    return sorted(keep, key=lambda r: str(r.get("time_tag") or ""))


def solar(feeds: Feeds) -> dict:
    wind = _active(feeds.data.get("plasma"))
    mag = _active(feeds.data.get("mag"))
    kp_rows = feeds.data.get("kp") if isinstance(feeds.data.get("kp"), list) else []
    kp = kp_rows[-1] if kp_rows and isinstance(kp_rows[-1], dict) else {}

    def num(v, nd=1):
        try:
            x = float(v)
            return round(x, nd) if math.isfinite(x) else None
        except (TypeError, ValueError):
            return None
    w = next((r for r in reversed(wind) if num(r.get("proton_speed")) is not None), {})
    m = next((r for r in reversed(mag) if num(r.get("bz_gsm")) is not None), {})
    speeds = [num(r.get("proton_speed"), 0) for r in wind[-360:]]
    return {"speed": num(w.get("proton_speed"), 0), "density": num(w.get("proton_density")),
            "bz": num(m.get("bz_gsm")), "kp": num(kp.get("estimated_kp", kp.get("kp_index"))),
            "time": str(w.get("time_tag") or "")[:16].replace("T", " "),
            "spark": [x for x in speeds if x]}


def launches(feeds: Feeds) -> list[dict]:
    out = []
    for r in ((feeds.data.get("launches") or {}).get("results") or [])[:4]:
        if not isinstance(r, dict):
            continue
        out.append({"name": str(r.get("name") or "")[:80], "net": str(r.get("net") or ""),
                    "status": str((r.get("status") or {}).get("abbrev") or "")[:10]})
    return out


def asteroids(feeds: Feeds) -> list[dict]:
    d = feeds.data.get("cad") or {}
    fields = d.get("fields") or []
    out = []
    for row in (d.get("data") or [])[:4]:
        r = dict(zip(fields, row))
        try:
            out.append({"des": str(r.get("des"))[:16], "date": str(r.get("cd"))[:17],
                        "ld": round(float(r.get("dist")) / AU_PER_LD, 1),
                        "kms": round(float(r.get("v_rel")), 1)})
        except (TypeError, ValueError):
            continue
    return out


def alerts(feeds: Feeds) -> list[dict]:
    out = []
    for a in (feeds.data.get("alerts") or [])[:3]:
        if not isinstance(a, dict):
            continue
        msg = str(a.get("message") or "")
        title = next((ln.strip() for ln in msg.splitlines()
                      if ln.strip().upper().startswith(("ALERT:", "WARNING:", "WATCH:", "SUMMARY:",
                                                        "EXTENDED WARNING:", "CONTINUED ALERT:"))), "")
        out.append({"title": title[:120] or str(a.get("product_id") or ""),
                    "issued": str(a.get("issue_datetime") or "")[:16]})
    return out


def countdown(net_iso: str, now: _dt.datetime) -> str:
    try:
        t = _dt.datetime.fromisoformat(net_iso.replace("Z", "+00:00"))
    except ValueError:
        return "TBD"
    s = int((t - now).total_seconds())
    sign = "T-" if s >= 0 else "T+"
    s = abs(s)
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{sign}{d}d {h:02d}:{m:02d}:{s:02d}" if d else f"{sign}{h:02d}:{m:02d}:{s:02d}"


# ------------------------------------------------------------------ drawing
def _panel(d: ImageDraw.ImageDraw, box, num: str, title: str, stale: bool, when: str):
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius=18, fill=PANEL, outline=tuple(int(c * 0.5) for c in ACC2), width=2)
    d.text((x0 + 28, y0 + 22), num, font=_font(26, True), fill=ACC)
    t, f = fit(d, title, x1 - x0 - 300, 30)
    d.text((x0 + 80, y0 + 18), t, font=f, fill=INK)
    if stale:
        d.rounded_rectangle((x1 - 150, y0 + 20, x1 - 24, y0 + 56), radius=8, fill=RED)
        d.text((x1 - 136, y0 + 25), "STALE", font=_font(22, True), fill=INK)
    elif when:
        t, f = fit(d, when, 200, 20, mono=True)
        d.text((x1 - 24 - d.textlength(t, font=f), y0 + 28), t, font=f, fill=DIM)


def _row(d, x, y, label, value, w, color=INK, size=40):
    d.text((x, y), label, font=_font(20, True), fill=DIM)
    t, f = fit(d, value, w, size, mono=True)
    d.text((x, y + 26), t, font=f, fill=color)


def render(feeds: Feeds, out: str, now: _dt.datetime | None = None) -> str:
    now = now or _dt.datetime.now(_dt.timezone.utc)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # header
    name = str(fv.CHANNEL_NAME).upper()
    d.text((48, 30), name, font=_font(44), fill=ACC)
    d.text((48 + d.textlength(name, font=_font(44)) + 24, 44), "SPACE OBSERVATORY  •  LIVE DATA",
           font=_font(26), fill=INK)
    clock = now.strftime("%Y-%m-%d  %H:%M:%S UTC")
    d.text((W - 48 - d.textlength(clock, font=_font(30, True)), 40), clock, font=_font(30, True), fill=INK)

    gap, top = 24, 110
    pw, ph = (W - 48 * 2 - gap) // 2, (H - top - 70 - gap) // 2
    boxes = [(48, top, 48 + pw, top + ph), (48 + pw + gap, top, W - 48, top + ph),
             (48, top + ph + gap, 48 + pw, top + 2 * ph + gap),
             (48 + pw + gap, top + ph + gap, W - 48, top + 2 * ph + gap)]

    # 01 ISS
    iss = feeds.data.get("iss") or {}
    b = boxes[0]
    _panel(d, b, "01", "ISS TRACKER", feeds.stale("iss"), "wheretheiss.at")
    mx0, my0, mx1, my1 = b[0] + 28, b[1] + 80, b[0] + 28 + 520, b[1] + 80 + 260
    d.rectangle((mx0, my0, mx1, my1), outline=DIM, width=1)
    for lon in range(-180, 181, 30):
        x = mx0 + (lon + 180) / 360 * (mx1 - mx0)
        d.line((x, my0, x, my1), fill=tuple(int(c * 0.35) for c in DIM))
    for lat in range(-90, 91, 30):
        y = my0 + (90 - lat) / 180 * (my1 - my0)
        d.line((mx0, y, mx1, y), fill=tuple(int(c * 0.35) for c in DIM))
    pts = [(mx0 + (lo + 180) / 360 * (mx1 - mx0), my0 + (90 - la) / 180 * (my1 - my0))
           for la, lo in feeds.track]
    for a, c in zip(pts, pts[1:]):
        if abs(a[0] - c[0]) < (mx1 - mx0) / 2:            # no line across the date line
            d.line((a, c), fill=ACC2, width=3)
    if pts:
        x, y = pts[-1]
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=ACC, outline=INK, width=2)
    cx = mx1 + 30
    try:
        _row(d, cx, b[1] + 80, "LATITUDE", f"{float(iss['latitude']):+.2f}°", b[2] - cx - 24)
        _row(d, cx, b[1] + 160, "LONGITUDE", f"{float(iss['longitude']):+.2f}°", b[2] - cx - 24)
        _row(d, cx, b[1] + 240, "ALTITUDE", f"{float(iss['altitude']):.0f} km", b[2] - cx - 24)
        _row(d, b[0] + 28, b[3] - 70, "SPEED", f"{float(iss['velocity']):,.0f} km/h", 300, ACC)
        vis = "IN DAYLIGHT" if str(iss.get("visibility")) == "daylight" else "IN EARTH'S SHADOW"
        _row(d, b[0] + 360, b[3] - 70, "RIGHT NOW", vis, b[2] - b[0] - 400)
    except (KeyError, TypeError, ValueError):
        d.text((cx, b[1] + 100), "waiting for data", font=_font(26), fill=DIM)

    # 02 solar wind
    s = solar(feeds)
    b = boxes[1]
    _panel(d, b, "02", "SOLAR WIND  •  NOAA SWPC", feeds.stale("plasma"), s["time"] + " UTC" if s["time"] else "")
    cw = (b[2] - b[0] - 56) // 4
    vals = [("SPEED", f"{s['speed']:.0f} km/s" if s["speed"] is not None else "—"),
            ("DENSITY", f"{s['density']} /cm³" if s["density"] is not None else "—"),
            ("BZ (GSM)", f"{s['bz']:+} nT" if s["bz"] is not None else "—"),
            ("KP INDEX", f"{s['kp']}" if s["kp"] is not None else "—")]
    for i, (lab, val) in enumerate(vals):
        _row(d, b[0] + 28 + i * cw, b[1] + 84, lab, val, cw - 16,
             ACC if lab == "KP INDEX" and (s["kp"] or 0) >= 5 else INK, size=38)
    sp = [v for v in s["spark"] if v and v > 0]
    gx0, gy0, gx1, gy1 = b[0] + 28, b[1] + 190, b[2] - 28, b[3] - 40
    d.text((gx0, gy0 - 30), "SOLAR WIND SPEED, LAST 6 H", font=_font(18, True), fill=DIM)
    if len(sp) > 2:
        lo, hi = min(sp), max(sp)
        rng = max(1.0, hi - lo)
        line = [(gx0 + i / (len(sp) - 1) * (gx1 - gx0), gy1 - (v - lo) / rng * (gy1 - gy0))
                for i, v in enumerate(sp)]
        d.line(line, fill=ACC2, width=3)
        d.text((gx1 - 160, gy0 - 30), f"{lo:.0f}–{hi:.0f} km/s", font=_font(18, True), fill=DIM)

    # 03 alerts
    b = boxes[2]
    _panel(d, b, "03", "SPACE WEATHER ALERTS  •  NOAA", feeds.stale("alerts"), "")
    al = alerts(feeds)
    y = b[1] + 84
    for a in al or [{"title": "No current alerts", "issued": ""}]:
        t, f = fit(d, a["title"], b[2] - b[0] - 56, 30)
        d.text((b[0] + 28, y), t, font=f, fill=INK)
        if a["issued"]:
            d.text((b[0] + 28, y + 40), f"issued {a['issued']} UTC", font=_font(20, True), fill=DIM)
        y += 96

    # 04 launches + asteroids
    b = boxes[3]
    _panel(d, b, "04", "SPACE EVENTS", feeds.stale("launches") and feeds.stale("cad"), "LL2 • JPL CAD")
    y = b[1] + 80
    d.text((b[0] + 28, y), "NEXT LAUNCHES", font=_font(18, True), fill=DIM)
    y += 28
    for ln in launches(feeds)[:2]:
        cd = countdown(ln["net"], now)
        cdw = d.textlength(cd, font=_font(30, True))
        t, f = fit(d, ln["name"], b[2] - b[0] - 80 - cdw, 26)
        d.text((b[0] + 28, y + 2), t, font=f, fill=INK)
        d.text((b[2] - 28 - cdw, y), cd, font=_font(30, True), fill=ACC)
        y += 46
    y += 14
    d.text((b[0] + 28, y), "ASTEROID CLOSE APPROACHES (1 LD = Earth–Moon distance)", font=_font(18, True), fill=DIM)
    y += 28
    for a in asteroids(feeds)[:3]:
        line = f"{a['des']:<12} {a['date']}   {a['ld']:>5} LD   {a['kms']} km/s"
        t, f = fit(d, line, b[2] - b[0] - 56, 24, mono=True)
        d.text((b[0] + 28, y), t, font=f, fill=INK)
        y += 36

    foot = ("Data: wheretheiss.at • NOAA Space Weather Prediction Center • The Space Devs Launch Library 2 • "
            "NASA/JPL SBDB Close-Approach API.  Real measurements, refreshed automatically.")
    t, f = fit(d, foot, W - 96, 20)
    d.text((48, H - 44), t, font=f, fill=DIM)
    tmp = str(out) + ".tmp.png"
    img.save(tmp, "PNG")
    _replace(tmp, out)
    return out


def _replace(src: str, dst: str, tries: int = 10) -> None:
    """os.replace with retries: on Windows the encoder may hold the frame open for an instant."""
    import os
    for _ in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            time.sleep(0.05)
    os.replace(src, dst)
