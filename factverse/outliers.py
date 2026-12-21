"""F3 of docs/spec/KESTREL-MERGE-1223.md: which videos of comparable channels broke out.

Reads the public Atom feed of each channel in `outlier_channels` (15 newest uploads, with
views and likes), compares every upload with the channel's own usual, and turns the GitHub
and Hugging Face links in the descriptions of the breakouts into tool candidates.

Policy: nothing is stored, no title or script text is copied into our videos, and no YouTube
API is used. Discovery by search.list exists behind its own switch, `outlier_api_search`,
which ships off. Kill switch for the whole scout: `outlier_scout`.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import statistics
import time
import xml.etree.ElementTree as ET

from factverse import config as fv
from factverse.wallclock import OutOfTime, within

FEED = "https://www.youtube.com/feeds/videos.xml?channel_id="
TIME_BOX_S = 90.0               # for the scan and the repository lookups after it, together
MAX_LINKS = 15                  # per video: a list of 100 repos is no recommendation of any
FEED_GAP_S = 1.0
FEED_MAX_BYTES = 1_000_000
BASE_MIN_AGE_DAYS = 3           # an upload counts towards the usual after 3 days
BASE_MIN_VIDEOS = 5
BASE_MIN_VIEWS = 50             # floor under the median
OUTLIER_MULTIPLE = 3.0
OUTLIER_MAX_AGE_DAYS = 14
BOOST_RATIO = 0.25              # likes per view below this share of the channel's median
SEARCH_CHANNELS = 12
SEARCH_DAYS = 30
SOURCE = "outlier/youtube"
# Ours: ToolDojo, space, history, world (the same ids as scripts/kpi_views.py).
OWN_CHANNELS = ("UC6rwZ3q7b7wjFqZbk1dzkXg", "UCj3pMK8M2gXRshETkmWAgmg",
                "UCMiT1MkgcrsA0dPSnZFbIaA", "UCkOr1BfYUqdM45g-wtH-ZNQ")
_CHANNEL_ID = re.compile(r"UC[\w-]{22}")
_NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
       "m": "http://search.yahoo.com/mrss/"}

_LINK = re.compile(r"(?<![\w.-])(?:https?://)?(?:www\.)?(github\.com|huggingface\.co)/([^\s<>\"'|*]+)", re.I)
_NAME = re.compile(r"^[\w.-]+$")
# First path parts that are site sections, not an owner.
_NOT_OWNER = {
    "github.com": {"topics", "sponsors", "orgs", "features", "marketplace", "apps", "settings", "about",
                   "trending", "collections", "explore", "login", "join", "search", "readme", "customer-stories",
                   "pricing", "enterprise", "security", "site", "contact", "users", "user-attachments", "events"},
    "huggingface.co": {"spaces", "datasets", "papers", "blog", "docs", "collections", "join", "login",
                       "models", "tasks", "learn", "posts", "pricing", "settings", "organizations", "chat",
                       "enterprise", "new", "search"}}


class Blocked(Exception):
    """YouTube refused automated reading (403, 429 or a sign-in page): stop, do not try the next one."""


# --------------------------------------------------------------- reading a feed
def fetch_feed(channel_id: str, deadline: float) -> str:
    """The raw feed, or '' when this channel cannot be read. Raises Blocked on a refusal."""
    import requests
    with requests.get(FEED + channel_id, stream=True, timeout=10,
                      headers={"User-Agent": "Mozilla/5.0 (compatible; feed reader)"}) as r:
        if r.status_code in (403, 429) or "accounts.google.com" in r.url:
            raise Blocked(f"HTTP {r.status_code}")
        if r.status_code != 200:
            return ""
        got = b""
        for chunk in r.iter_content(1 << 16):
            got += chunk
            if len(got) > FEED_MAX_BYTES or time.monotonic() > deadline:
                return ""
        return got.decode("utf-8", "replace")


def _int(v) -> int:
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return 0


def parse_feed(xml: str) -> dict:
    """{"channel": name, "videos": [{id, title, url, published, description, views, likes, short}]}."""
    root = ET.fromstring(xml)
    videos = []
    for e in root.findall("a:entry", _NS):
        link = e.find("a:link", _NS)
        url = link.get("href", "") if link is not None else ""
        try:
            published = dt.datetime.fromisoformat(e.findtext("a:published", "", _NS))
        except ValueError:
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=dt.timezone.utc)
        stats = e.find("m:group/m:community/m:statistics", _NS)
        rating = e.find("m:group/m:community/m:starRating", _NS)
        videos.append({"id": e.findtext("yt:videoId", "", _NS),
                       "title": " ".join(e.findtext("a:title", "", _NS).split()),
                       "url": url, "published": published,
                       "description": e.findtext("m:group/m:description", "", _NS) or "",
                       "views": _int(stats.get("views")) if stats is not None else 0,
                       "likes": _int(rating.get("count")) if rating is not None else 0,
                       "short": "/shorts/" in url})
    return {"channel": " ".join(root.findtext("a:title", "", _NS).split()), "videos": videos}


# --------------------------------------------------------------- the arithmetic
def find_outliers(feed: dict, now: dt.datetime) -> list[dict]:
    """Uploads of the last 14 days with at least 3x the channel's own usual. Shorts and long
    videos have separate baselines; fewer than 5 mature peers = no verdict."""
    out = []
    videos = feed["videos"]
    for v in videos:
        age = (now - v["published"]).total_seconds() / 86400
        if not 0 <= age <= OUTLIER_MAX_AGE_DAYS:
            continue
        peers = [p for p in videos if p is not v and p["short"] == v["short"]
                 and (now - p["published"]).total_seconds() / 86400 >= BASE_MIN_AGE_DAYS]
        if len(peers) < BASE_MIN_VIDEOS:
            continue
        usual = max(statistics.median(p["views"] for p in peers), BASE_MIN_VIEWS)
        multiple = v["views"] / usual
        if multiple < OUTLIER_MULTIPLE:
            continue
        ratios = [p["likes"] / p["views"] for p in videos if p is not v and p["views"] > 0]
        boosted = (len(ratios) >= BASE_MIN_VIDEOS
                   and v["likes"] / v["views"] < BOOST_RATIO * statistics.median(ratios))
        # A link the ordinary uploads carry too is the creator's standing link, not the reason
        # this one broke out (measured 21 Dec: one channel links ComfyUI in 15 of 15 uploads).
        standing = {u.lower() for p in peers for u in repo_links(p["description"])}
        out.append({**v, "channel": feed["channel"], "age_days": age, "peers": len(peers),
                    "usual": usual, "multiple": multiple, "boosted": boosted,
                    "links": [u for u in repo_links(v["description"]) if u.lower() not in standing]})
    return out


def repo_links(text: str) -> list[str]:
    """GitHub repositories and Hugging Face models linked in a description, in order, once each."""
    out = []
    for host, path in _LINK.findall(str(text or "")):
        host = host.lower()
        parts = [p for p in re.split(r"[?#]", path)[0].split("/") if p]
        if len(parts) < 2 or parts[0].lower() in _NOT_OWNER[host]:
            continue
        owner = parts[0]
        name = re.sub(r"\.git$", "", parts[1].rstrip(".,;:!?)]}…"))
        if not name or not _NAME.match(owner) or not _NAME.match(name):
            continue
        url = f"https://{host}/{owner}/{name}"
        if url.lower() not in {u.lower() for u in out}:
            out.append(url)
    return out


# --------------------------------------------------------------- channels
def configured_channels() -> list[str]:
    """`outlier_channels` holds {"id", "name", "source", "date"} rows; a bare id also works."""
    rows = fv.setting("outlier_channels", [])
    ids = [str(r.get("id") if isinstance(r, dict) else r) for r in (rows if isinstance(rows, list) else [])]
    return [i for i in ids if _CHANNEL_ID.fullmatch(i)]


def search_channels(queries: list[str], service=None) -> list[str]:
    """Discovery by search.list, one call per query: the channels that come up most often.
    Behind `outlier_api_search` (off): the same API project uploads our videos."""
    if service is None:
        from googleapiclient.discovery import build
        from factverse import analytics
        service = build("youtube", "v3", credentials=analytics._creds(), cache_discovery=False)
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=SEARCH_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hits: dict[str, int] = {}
    for q in queries:
        res = service.search().list(part="snippet", type="video", order="relevance", q=q,
                                    publishedAfter=since, maxResults=50).execute()
        for it in res.get("items", []):
            cid = (it.get("snippet") or {}).get("channelId", "")
            if cid:
                hits[cid] = hits.get(cid, 0) + 1
    return sorted(hits, key=hits.get, reverse=True)[:SEARCH_CHANNELS]


def scan(channel_ids: list[str], now: dt.datetime | None = None, fetch=fetch_feed,
         sleep=time.sleep, deadline: float | None = None) -> dict:
    """Read every channel once inside the time box. {"read", "failed", "outliers", "stopped"}
    with the outliers best first and the probably boosted ones last."""
    now = now or dt.datetime.now(dt.timezone.utc)
    deadline = time.monotonic() + TIME_BOX_S if deadline is None else deadline
    out = {"read": 0, "failed": 0, "outliers": [], "stopped": ""}
    ids = [c for c in dict.fromkeys(channel_ids) if c not in OWN_CHANNELS]
    for n, cid in enumerate(ids):
        if n:
            sleep(FEED_GAP_S)
        if time.monotonic() > deadline:
            out["stopped"] = f"time box of {TIME_BOX_S:.0f} s"
            break
        try:
            feed = parse_feed(within(deadline - time.monotonic(), fetch, cid, deadline))
            out["outliers"] += find_outliers(feed, now)
            out["read"] += 1
        except OutOfTime:
            out["stopped"] = f"time box of {TIME_BOX_S:.0f} s"
            break
        except Blocked as e:
            out["stopped"] = f"YouTube refused the feed ({e})"
            break
        except Exception as e:  # noqa: BLE001 - one broken feed costs that channel only
            out["failed"] += 1
            print(f"  ⚠️ feed {cid} skipped: {type(e).__name__}")
    out["outliers"].sort(key=lambda o: (o["boosted"], -o["multiple"]))
    return out


# --------------------------------------------------------------- output
def _cell(s) -> str:
    return re.sub(r"[|\[\]<>`]", " ", " ".join(str(s).split()))


def report(res: dict) -> str:
    """The scan as a Markdown table: for the log and the step summary, stored nowhere."""
    lines = [f"Outlier scout: {res['read']} channels read, {res['failed']} failed, "
             f"{len(res['outliers'])} outliers{'; stopped: ' + res['stopped'] if res['stopped'] else ''}"]
    if res["outliers"]:
        lines += ["", "| Multiple | Views | Usual (peers) | Age | Type | Channel | Title | Video | Links |",
                  "|---|---|---|---|---|---|---|---|---|"]
    for o in res["outliers"]:
        lines.append(f"| {o['multiple']:.1f}x{' (boosted?)' if o['boosted'] else ''} | {o['views']} | "
                     f"{o['usual']:.0f} ({o['peers']}) | {o['age_days']:.0f} d | "
                     f"{'Short' if o['short'] else 'long'} | {_cell(o['channel'])} | {_cell(o['title'])[:80]} | "
                     f"{o['url']} | {' '.join(o['links'][:4]) or '-'} |")
    return "\n".join(lines)


def step_summary(text: str) -> None:
    """Append to the Actions step summary when there is one."""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n\n")


def candidates(outliers: list[dict], deadline: float | None = None) -> list[dict]:
    """Tool items for the links of the outliers that do not look boosted, best outlier first,
    through the ranker's own filters. The repository's own description supplies the title:
    nothing of the other creator's text is used."""
    from factverse.intelligence import signal_engine, sources
    deadline = time.monotonic() + TIME_BOX_S if deadline is None else deadline
    links: dict[str, dict] = {}
    for o in outliers:
        if not o["boosted"]:
            for url in o["links"][:MAX_LINKS]:
                links.setdefault(signal_engine.url_key(url), {"url": url, "multiple": o["multiple"]})
    items = []
    for row in links.values():
        url, ident = row["url"], "/".join(row["url"].split("/")[3:5])
        item = {"title": ident, "url": url, "source": SOURCE, "score": row["multiple"],
                "published": "", "kind": "tool", "niche": "huggingface.co" in url}
        if "github.com" in url:
            try:
                info = within(deadline - time.monotonic(), sources.github_repo, ident)
            except OutOfTime:
                print(f"  ⏱️ scout: time box of {TIME_BOX_S:.0f} s used up, the remaining links are left out")
                break
            if not info:
                continue                # gone, private or not readable: nothing to teach
            item.update(url=info["url"], published=info["published"], about=info["description"][:400],
                        title=f"{info['name']}: {info['description'][:90]}" if info["description"] else info["name"])
        items.append(item)
    kept = signal_engine.score(items)
    kept.sort(key=lambda c: c["score"], reverse=True)
    return kept


_DONE: dict = {}                # one scan per process: a second attempt of the day reuses it


def tool_items() -> list[dict]:
    """run()'s seam: today's candidates from other channels' breakouts, else []. Never raises."""
    try:
        if not fv.flag("outlier_scout", False):
            return []
        if "items" not in _DONE:
            _DONE["items"] = []
            ids = configured_channels()
            if fv.flag("outlier_api_search", False):
                try:
                    ids = search_channels(list(fv.setting("outlier_queries", []))) + ids
                except Exception as e:  # noqa: BLE001 - no token or quota: the feeds still work
                    print(f"  ⚠️ outlier search skipped: {type(e).__name__}")
            if not ids:
                return []
            deadline = time.monotonic() + TIME_BOX_S
            res = scan(ids, deadline=deadline)
            text = report(res)
            print("  🔭 " + text.replace("\n", "\n  "))
            step_summary(text)
            _DONE["items"] = candidates(res["outliers"], deadline)
        return list(_DONE["items"])
    except Exception as e:  # noqa: BLE001 - a scout must never cost the day
        print(f"  ⚠️ outlier scout skipped: {type(e).__name__}: {e}")
        return []
