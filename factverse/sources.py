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


# ------------------------------------------------------------------ topic anchoring
# v3-CL.2: the model's visual_query alone ("lime chemical reaction", "volcanic rock") sent
# Commons' full-text search anywhere — the Roman-concrete dry run showed lumber, a baseball
# crowd and a nicotine molecule in 7 of 12 frames. Every query now carries the video's
# subject (its Wikipedia article title), and a candidate whose file name, description and
# categories never name that subject is refused.
_ANCHOR_STOP = {"the", "and", "for", "with", "from", "into", "list", "history", "of", "in",
                "on", "at", "to", "a", "an", "by", "its", "their"}
# words that say nothing about WHAT is pictured; dropped from a scene's key noun
_QUERY_FILLER = {"the", "and", "with", "from", "into", "view", "photo", "image", "picture",
                 "close", "closeup", "macro", "shot", "scene", "footage", "aerial", "detail",
                 "modern", "ancient", "old", "new", "large", "small", "big", "people", "person",
                 "showing", "being", "made", "using", "of", "in", "on", "at", "a", "an", "to"}
TOPIC_POOL_N = 40               # topic-only stills kept per video for scenes with no anchored hit


def topic_anchor(script: dict) -> str:
    """The video's subject: the title of the Wikipedia article that grounds it
    ("https://en.wikipedia.org/wiki/Roman_concrete" -> "Roman concrete"). "" when the
    script has no Wikipedia source. PURE."""
    from urllib.parse import unquote
    url = str((script or {}).get("source_url") or "")
    m = re.match(r"https://en\.wikipedia\.org/wiki/([^?#]+)", url)
    if not m:
        return ""
    title = unquote(m.group(1)).replace("_", " ")
    title = re.sub(r"\s*\([^)]*\)\s*$", "", title)       # "Mercury (planet)" -> "Mercury"
    return re.sub(r"\s+", " ", title).strip()[:80]


def topic_words(anchor: str) -> list[str]:
    """The words a relevant still must mention (any one of them). In a Wikipedia title of
    the form '<Class> of <Name>' ('Battle of Ain Jalut', 'Orbit of the Moon') only the
    name identifies the subject: 'battle' alone admitted a Philippine battle painting and a
    Desert Storm soldier into the Ain Jalut dry run (0 of 12 frames on topic). PURE."""
    a = str(anchor or "")
    m = re.match(r"^\s*\w+(?:\s+\w+)?\s+of\s+(.+)$", a, re.I)
    if m:
        a = m.group(1)
    words = re.findall(r"[a-z0-9]+", a.lower())
    return [w for w in words if len(w) >= 3 and w not in _ANCHOR_STOP]


def anchored_query(visual_query: str, anchor: str) -> str:
    """'<subject> <scene key noun>': the scene's own subject words (at most 2, filler and
    words already in the anchor dropped) after the video's subject. PURE."""
    anchor = str(anchor or "").strip()
    have = set(topic_words(anchor))
    words = [w for w in re.findall(r"[A-Za-z0-9]+", str(visual_query or ""))
             if w.lower() not in _QUERY_FILLER and w.lower() not in have and len(w) >= 3]
    return " ".join([anchor] + words[-2:]).strip()


def relevance(text: str, words: list[str]) -> int:
    """How many topic words `text` mentions (word start, so 'canal' matches 'canals'). PURE."""
    t = str(text or "").lower()
    return sum(1 for w in words if re.search(rf"\b{re.escape(w)}", t))


def min_relevance(words: list[str]) -> int:
    """Topic words a still must mention: two when the subject has two or more. One word of a
    two-word subject is often a common noun ('road' of Silk Road, 'roman' of Roman concrete)
    and let a dirt road and a Roman harbour into those videos (2026-12-05). PURE."""
    return min(2, len(words or []))


def _commons_text(page: dict, meta: dict) -> str:
    keys = ("ObjectName", "ImageDescription", "Categories")
    return " ".join([str(page.get("title") or "")] +
                    [_strip_html((meta.get(k) or {}).get("value")) for k in keys])


def commons_images(query: str, n: int = 3, topic: list[str] | None = None) -> list[dict]:
    """[{url, credit, licence, page, score}] — bitmap files only, licence-checked. With
    `topic` words, a file whose name/description/categories mention none of them is
    refused and the rest are ranked by how many they mention."""
    d = _json(COMMONS_API, {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}", "gsrnamespace": 6,
        "gsrlimit": min(50, max(12, n * 3)),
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
        score = relevance(_commons_text(p, meta), topic) if topic else 0
        if topic and score < min_relevance(topic):
            continue
        artist = _strip_html((meta.get("Artist") or {}).get("value"))[:80] or "Unknown author"
        out.append({"url": url, "credit": f"{artist} / Wikimedia Commons", "licence": lic,
                    "page": str(ii.get("descriptionurl") or ""), "score": score})
    out.sort(key=lambda c: -c["score"])            # stable: search order within a score
    return out[:n]


def _usable_file(p: dict) -> dict | None:
    """One API page -> {url, credit, licence, page, score} if a bitmap, wide enough,
    hosted on upload.wikimedia.org and under a licence we can use; else None."""
    title = str(p.get("title") or "")
    if title.lower().endswith((".svg", ".gif", ".webm", ".ogv", ".pdf", ".djvu")):
        return None                       # logos, maps-as-icons, animations, scans
    ii = (p.get("imageinfo") or [{}])[0]
    meta = ii.get("extmetadata") or {}
    lic = _strip_html((meta.get("LicenseShortName") or {}).get("value"))
    if not OK_LICENCES.match(lic) or int(ii.get("width") or 0) < 1000:
        return None
    url = str(ii.get("thumburl") or ii.get("url") or "")
    if not url.startswith(("https://upload.wikimedia.org/", "https://thumb.wikimedia.org/")):
        return None
    artist = _strip_html((meta.get("Artist") or {}).get("value"))[:80] or "Unknown author"
    return {"url": url, "credit": f"{artist} / Wikimedia Commons", "licence": lic,
            "page": str(ii.get("descriptionurl") or ""), "score": 99}


def article_images(anchor: str, n: int = TOPIC_POOL_N) -> list[dict]:
    """v3-CL.2: the stills the grounding Wikipedia article itself uses — on topic by
    construction, and often the only ones a narrow subject has (Commons holds almost
    nothing tagged 'Ain Jalut'). Same licence / size rules as commons_images; a
    non-free (fair-use) file fails the licence check."""
    if not str(anchor or "").strip():
        return []
    d = _json(WIKI_API, {"action": "query", "format": "json", "titles": anchor, "redirects": 1,
                         "generator": "images", "gimlimit": 50, "prop": "imageinfo",
                         "iiprop": "url|extmetadata|size", "iiurlwidth": 1920})
    out = []
    for p in ((d.get("query") or {}).get("pages") or {}).values():
        c = _usable_file(p) if isinstance(p, dict) else None
        if c:
            out.append(c)
    return out[:n]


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


def nasa_images(query: str, n: int = 3, topic: list[str] | None = None) -> list[dict]:
    d = _json(NASA_API, {"q": query, "media_type": "image"})
    out = []
    for item in ((d.get("collection") or {}).get("items") or [])[:max(12, n * 3)]:
        data = (item.get("data") or [{}])[0]
        if not nasa_owned(data):
            continue
        text = " ".join([str(data.get("title") or ""), str(data.get("description") or ""),
                         " ".join(str(k) for k in (data.get("keywords") or []))])
        score = relevance(text, topic) if topic else 0
        if topic and score == 0:
            continue
        link = _nasa_rendition(str(item.get("href") or ""))
        if not link:
            continue
        centre = str(data.get("center") or "NASA")[:20]
        out.append({"url": link, "credit": f"{centre} / NASA", "licence": "NASA media (public domain)",
                    "page": f"https://images.nasa.gov/details/{data.get('nasa_id', '')}",
                    "score": score})
        if len(out) >= n:
            break
    out.sort(key=lambda c: -c["score"])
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
        r = subprocess.run(fv.gpu_args(still_clip_args(image, out, seconds, variant)),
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


_SEEN_URLS: set = set()          # this process (= one video): a pool still is handed out once
_POOLS: dict = {}                # (provider, anchor) -> topic-only candidates, fetched once


def candidate_queries(query: str, anchor: str) -> list[str]:
    """Search order for one scene: '<subject> <key noun>' only; without an anchor, the query
    alone. PURE. The scene's bare query used to be the second search, and with the one-word
    filter it let a dirt road and a ship into a Silk Road video (5 of 24 frames off topic,
    2026-12-05). With an anchor the subject is in every search; a scene with no hit takes the
    video's topic pool instead."""
    if not str(anchor or "").strip():
        return [str(query or "").strip()]
    q = anchored_query(query, anchor)
    return [q] if q else []


ENTITY_MAX = 5                  # named people/places/groups per video used as image sources
_ENTITY_STOP = {"this", "that", "these", "those", "there", "they", "their", "then", "when",
                "what", "which", "while", "where", "with", "from", "into", "after", "before",
                "today", "even", "only", "every", "here", "some", "most", "many", "imagine"}


def script_entities(narrations: list[str], anchor: str = "") -> list[str]:
    """The proper nouns a script keeps returning to ('Hulagu', 'Mamluks', 'Qutuz'): a
    capitalised word of 4+ letters that is NOT the first word of a sentence, said at least
    twice, not part of the subject's own title; the ENTITY_MAX most frequent, ties by first
    appearance. Their Wikipedia articles are on-topic image sources. PURE."""
    anchor_words = set(re.findall(r"[a-z0-9]+", str(anchor or "").lower()))
    counts: dict = {}

    def _count(run: list, at_start: bool):
        # leading 'The'/'This'... are not part of a name
        while run and run[0].lower() in _ENTITY_STOP | {"the", "and", "but"}:
            run, at_start = run[1:], False
        if not run or (at_start and len(run) == 1):
            return                                  # one capitalised word opening a sentence
        name = " ".join(run)
        if len(name) < 4 or all(w.lower() in anchor_words for w in run):
            return
        counts[name] = counts.get(name, 0) + 1

    for text in narrations or []:
        for sent in re.split(r"(?<=[.!?:;\"])\s+", str(text or "")):
            # consecutive capitalised words are ONE name: 'Gatun Lake', not 'Gatun' + 'Lake'
            # (2026-12-04 cl-world: 'Lake' and 'River' alone would fetch generic articles)
            run, start = [], False
            for i, w in enumerate(re.findall(r"[A-Za-z][A-Za-z'-]*", sent)):
                w = w.strip("'-")
                if w and w[0].isupper() and not w.isupper():
                    if not run:
                        start = i == 0
                    run.append(w)
                else:
                    _count(run, start)
                    run = []
            _count(run, start)
    ranked = sorted((w for w, c in counts.items() if c >= 2), key=lambda w: -counts[w])
    return ranked[:ENTITY_MAX]


def _entity_pool(entity: str) -> list[dict]:
    key = ("entity", entity)
    if key not in _POOLS:
        _POOLS[key] = article_images(entity)
    return _POOLS[key]


def scene_candidates(query: str, anchor: str = "", provider: str = "commons",
                     want: int = 5, entities: list[str] | None = None,
                     narration: str = "") -> list[dict]:
    """On-topic, not-yet-used candidates for one scene: anchored search (the subject is in
    every query), then the article images of the entities THIS scene names, then the
    video's topic pool. Never the article images of an entity the scene does not name."""
    finder = nasa_images if provider == "nasa" else commons_images
    words = topic_words(anchor)
    found: list[dict] = []

    def _add(items):
        for c in items:
            if c["url"] not in _SEEN_URLS and all(c["url"] != f["url"] for f in found):
                found.append(c)

    for q in candidate_queries(query, anchor):
        if len(found) >= want:
            break
        _add(finder(q, n=want, topic=words or None))
    ents = list(entities or [])
    here = [e for e in ents if re.search(rf"\b{re.escape(e)}\b", str(narration or ""))]
    for e in here:
        if len(found) >= want:
            break
        _add(_entity_pool(e))
    if len(found) < want and words:
        key = (provider, anchor)
        if key not in _POOLS:
            # the article's own images first, then a search for the subject itself
            pool = article_images(anchor)
            for c in finder(anchor, n=TOPIC_POOL_N, topic=words):
                if all(c["url"] != p["url"] for p in pool):
                    pool.append(c)
            _POOLS[key] = pool
        _add(_POOLS[key])
    # No other entity's article images: a scene that does not name "Egypt" got the Egypt
    # article's Suez Canal bridge in the Aswan Dam video, twice (2026-12-05). A scene left
    # short is filled from clips other scenes already passed (step3_download).
    return found[:want]


def screen_clips(scene_clips: list, narrations: list, subject: str, keep: int = 2,
                 judge=None) -> list:
    """v3-CL.6: a still that names the subject can still be the wrong picture (a wetland
    diagram in a seaway video). Look at every downloaded still, drop the wrong ones and keep
    at most `keep` per scene. No answer keeps the still: the finished video is judged again
    and that gate is the one that blocks."""
    from factverse import vision
    flat = []                                       # (scene index, clip, still)
    for i, clips in enumerate(scene_clips):
        for clip in clips:
            still = next((s for s in (Path(clip).with_suffix(e) for e in (".jpg", ".png"))
                          if s.exists()), None)
            flat.append((i, clip, still))
    seen = [(str(s), narrations[i] if i < len(narrations) else "") for i, _, s in flat if s]
    verdict = dict(zip((p for p, _ in seen), (judge or vision.judge_stills)(seen, subject)))
    out: list = [[] for _ in scene_clips]
    dropped = []
    for i, clip, still in flat:
        v = verdict.get(str(still)) if still else None
        if v is not None and (not v["relevant"] or v["text_heavy"]):
            dropped.append(str(v.get("shows", ""))[:40])
            continue
        if len(out[i]) < keep:
            out[i].append(clip)
    print(f"  👀 still check: {len(seen)} looked at, {len(dropped)} dropped"
          + (f" ({'; '.join(dropped[:6])})" if dropped else ""))
    return out


def image_clips(query: str, out_dir: Path, count: int = 2, provider: str = "commons",
                credits: list | None = None, anchor: str = "",
                entities: list[str] | None = None, narration: str = "") -> list[str]:
    """Stills -> Ken Burns clips for one scene. Credits are appended to `credits`.
    With an `anchor` (the video's subject) every still must name it or come from the
    Wikipedia article of the subject or of an entity the script names (v3-CL.2)."""
    found = scene_candidates(query, anchor, provider, want=count + 3,
                             entities=entities, narration=narration)
    clips = []
    for i, im in enumerate(found):
        if len(clips) >= count:
            break
        _SEEN_URLS.add(im["url"])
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
