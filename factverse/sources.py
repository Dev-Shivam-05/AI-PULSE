"""
v3-CL: keyless, licence-clean sources for the clone channels.

* wiki_extract(title)  -> the plain text of an English Wikipedia article: the fact-check
  gate's SOURCE TEXT for an explainer (an ungrounded evergreen skips the gate entirely,
  which is fine for ToolDojo's AI explainers and not fine for history or finance).
* commons_images(query) -> public-domain / CC images from Wikimedia Commons, with the
  author + licence each one needs on screen or in the description.
* nasa_images(query)   -> NASA Image and Video Library stills (NASA media is not
  copyrighted in the US; the credit line is still given).
* still_clip(image, out, seconds) -> a slow Ken Burns 1920x1080 clip from one still, so
  stills can stand in wherever step5_build expects a stock video clip.

Every network call is fail-soft (returns [] / ("", "")) and bounded by a wall clock AND
a byte cap: requests' timeout is not a deadline (CLAUDE.md, receipts.py pattern).
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

import requests

from factverse import config as fv

# A generic client name only — no owner contact details go to outside services.
UA = {"User-Agent": "FactVerseExplainerBot/1.0 (automated educational video pipeline)"}
WIKI_API = "https://en.wikipedia.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
NASA_API = "https://images-api.nasa.gov/search"
JSON_MAX_BYTES = 3_000_000
IMAGE_MAX_BYTES = 15_000_000
WALL_S = 30.0
WIKI_MIN_CHARS = 1500           # below this an article cannot ground a 600-word script
STILL_S = 14.0                  # longer than a scene share (20-27 s / 2 clips) so step5 cuts, never loops
WIKI_MAX_CHARS = 14000          # fact_check reads [:12000]; the writer gets the same text
# Licences an automated channel can use with a credit line. NC / ND are excluded.
OK_LICENCES = re.compile(r"^(?!.*\b(?:nc|nd)\b)(?:public domain|pd\b|cc0|cc[- ]by\b)", re.I)


def _get(url: str, params: dict | None = None, max_bytes: int = JSON_MAX_BYTES,
         wall_s: float = WALL_S) -> bytes | None:
    """Streamed GET with a wall clock and a byte cap; None on any failure."""
    t0 = time.monotonic()
    try:
        with requests.get(url, params=params, headers=UA, timeout=(10, 20), stream=True) as r:
            if r.status_code != 200:
                return None
            buf = bytearray()
            for chunk in r.iter_content(65536):
                buf.extend(chunk)
                if len(buf) > max_bytes or time.monotonic() - t0 > wall_s:
                    return None
            return bytes(buf)
    except Exception:
        return None


def _json(url: str, params: dict) -> dict:
    raw = _get(url, params)
    try:
        d = json.loads(raw) if raw else {}
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


# ------------------------------------------------------------------ Wikipedia
def wiki_extract(title_or_query: str) -> tuple[str, str]:
    """(plain text, canonical URL) of the best-matching English Wikipedia article, or
    ("", ""). Search first, so a model's slightly wrong article title still resolves."""
    q = str(title_or_query or "").strip()[:200]
    if not q:
        return "", ""
    hits = _json(WIKI_API, {"action": "query", "list": "search", "srsearch": q,
                            "srlimit": 3, "format": "json"})
    titles = [h.get("title") for h in (hits.get("query") or {}).get("search", [])
              if isinstance(h, dict) and h.get("title")]
    for t in titles:
        d = _json(WIKI_API, {"action": "query", "prop": "extracts|info", "explaintext": 1,
                             "inprop": "url", "redirects": 1, "titles": t, "format": "json"})
        for page in ((d.get("query") or {}).get("pages") or {}).values():
            text = str(page.get("extract") or "")
            # the reference sections add nothing a viewer hears and crowd out facts
            text = re.split(r"\n==\s*(?:See also|References|Notes|External links|Further reading)\s*==",
                            text)[0]
            text = re.sub(r"\n{3,}", "\n\n", text).strip()
            url = str(page.get("fullurl") or "")
            if len(text) >= WIKI_MIN_CHARS and url.startswith("https://en.wikipedia.org/"):
                return text[:WIKI_MAX_CHARS], url
    return "", ""


# ------------------------------------------------------------------ images
def _strip_html(s) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(s or ""))).strip()


def commons_images(query: str, n: int = 3) -> list[dict]:
    """[{url, credit, licence, page}] — bitmap files only, licence-checked."""
    d = _json(COMMONS_API, {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}", "gsrnamespace": 6, "gsrlimit": 12,
        "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1920})
    out = []
    pages = sorted(((d.get("query") or {}).get("pages") or {}).values(),
                   key=lambda p: p.get("index", 99))
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata") or {}
        lic = _strip_html((meta.get("LicenseShortName") or {}).get("value"))
        if not OK_LICENCES.match(lic):
            continue
        if int(ii.get("width") or 0) < 1000:          # too small to fill a 1080p frame
            continue
        url = str(ii.get("thumburl") or ii.get("url") or "")
        if not url.startswith(("https://upload.wikimedia.org/", "https://thumb.wikimedia.org/")):
            continue
        artist = _strip_html((meta.get("Artist") or {}).get("value"))[:80] or "Unknown author"
        out.append({"url": url, "credit": f"{artist} / Wikimedia Commons", "licence": lic,
                    "page": str(ii.get("descriptionurl") or "")})
        if len(out) >= n:
            break
    return out


def _nasa_rendition(collection_url: str) -> str:
    """The best still in an asset's collection.json: ~large, then ~medium, then ~orig
    (renditions vary per asset — a guessed ~large URL answers 403 on many)."""
    if not str(collection_url).startswith("https://images-assets.nasa.gov/"):
        return ""
    raw = _get(collection_url)
    try:
        files = [str(f) for f in json.loads(raw)] if raw else []
    except ValueError:
        return ""
    for tag in ("~large.", "~medium.", "~orig."):
        for f in files:
            if tag in f and f.lower().endswith((".jpg", ".jpeg", ".png")):
                return "https://" + f.split("://", 1)[-1]
    return ""


def nasa_owned(data: dict) -> bool:
    """NASA media is public domain only when NASA made it. The library also hosts ESA,
    agency-partner and contractor images whose credit names someone else: refuse those."""
    who = " ".join(str(data.get(k) or "") for k in ("photographer", "secondary_creator")).strip()
    if who and not re.search(r"\bNASA\b|\bJPL\b", who, re.I):
        return False
    blurb = str(data.get("description") or "")
    return not re.search(r"\u00a9|\(c\)\s*\d{4}|copyright", blurb, re.I)


def nasa_images(query: str, n: int = 3) -> list[dict]:
    d = _json(NASA_API, {"q": query, "media_type": "image"})
    out = []
    for item in ((d.get("collection") or {}).get("items") or [])[:12]:
        data = (item.get("data") or [{}])[0]
        if not nasa_owned(data):
            continue
        link = _nasa_rendition(str(item.get("href") or ""))
        if not link:
            continue
        centre = str(data.get("center") or "NASA")[:20]
        out.append({"url": link, "credit": f"{centre} / NASA", "licence": "NASA media (public domain)",
                    "page": f"https://images.nasa.gov/details/{data.get('nasa_id', '')}"})
        if len(out) >= n:
            break
    return out


def download(url: str, dest: Path) -> Path | None:
    raw = _get(url, max_bytes=IMAGE_MAX_BYTES, wall_s=60.0)
    if not raw or len(raw) < 20_000:
        return None
    try:
        dest.write_bytes(raw)
        return dest
    except OSError:
        return None


# ------------------------------------------------------------------ Ken Burns
def still_clip_args(image: str, out: str, seconds: float, variant: int = 0,
                    w: int = 1920, h: int = 1080, fps: int = 30) -> list[str]:
    """ffmpeg args for a slow push-in / pan over one still (pure: tests assert on it).
    The image is cover-scaled to 2x the frame first, so zoompan never upscales a crop
    that is smaller than the output (that is what makes Ken Burns look soft)."""
    frames = max(1, int(round(seconds * fps)))
    z = "min(zoom+0.0006,1.18)" if variant % 2 == 0 else "if(eq(on,0),1.18,max(zoom-0.0006,1.0))"
    x = ["iw/2-(iw/zoom/2)", "0", "iw-iw/zoom"][variant % 3]
    vf = (f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
          f"zoompan=z='{z}':x='{x}':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps},"
          # Converted to limited range (a JPEG decodes full-range, yuvj420p) and then
          # left UNTAGGED, like the generated stat card and the stock clips. A single
          # segment whose colour tags differ makes ffmpeg reconfigure the dissolve
          # graph mid-join, and the output stops early: 247 of 540 s on the cl-space
          # dry run (2026-12-04), so every clone video fell back to hard cuts.
          f"scale=out_range=tv,format=yuv420p,"
          f"setparams=range=unknown:colorspace=unknown:color_primaries=unknown:color_trc=unknown")
    return [fv.FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", image,
            "-vf", vf, "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "20", "-pix_fmt", "yuv420p", "-an", out]


def still_clip(image: str, out: str, seconds: float = 8.0, variant: int = 0) -> str | None:
    try:
        r = subprocess.run(still_clip_args(image, out, seconds, variant),
                           capture_output=True, text=True, timeout=300)
        return out if r.returncode == 0 and Path(out).exists() and Path(out).stat().st_size > 20_000 else None
    except Exception:
        return None


_SEEN_HASHES: list[int] = []     # this process (= one video): no still twice, even re-uploaded
DUP_BITS = 6                     # dHash distance at or below which two stills are "the same photo"


def dhash(path: str) -> int | None:
    """64-bit difference hash. Commons often holds the same photo under 2-3 file names
    (crops, re-uploads); their URLs differ, their dHash does not."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            g = im.convert("L").resize((9, 8))
            px = list(g.getdata())
        bits = 0
        for r in range(8):
            for c in range(8):
                bits = (bits << 1) | (px[r * 9 + c] > px[r * 9 + c + 1])
        return bits
    except Exception:
        return None


def is_duplicate(h: int | None, seen: list[int] | None = None) -> bool:
    seen = _SEEN_HASHES if seen is None else seen
    return h is not None and any(bin(h ^ s).count("1") <= DUP_BITS for s in seen)


def image_clips(query: str, out_dir: Path, count: int = 2, provider: str = "commons",
                credits: list | None = None) -> list[str]:
    """Stills -> Ken Burns clips for one scene. Credits are appended to `credits`."""
    finder = nasa_images if provider == "nasa" else commons_images
    found = finder(query, n=count + 3)
    clips = []
    for i, im in enumerate(found):
        if len(clips) >= count:
            break
        ext = ".png" if im["url"].lower().endswith(".png") else ".jpg"
        img = download(im["url"], out_dir / f"still_{i}{ext}")
        if not img:
            continue
        h = dhash(str(img))
        if is_duplicate(h):
            continue
        if h is not None:
            _SEEN_HASHES.append(h)
        clip = still_clip(str(img), str(out_dir / f"still_{i}.mp4"), STILL_S, variant=i)
        if clip:
            clips.append(clip)
            if credits is not None:
                credits.append(f"{im['credit']} ({im['licence']})")
    return clips
