"""A demand check for the clone channels' topic choice (order 1223-YTCLONES).

The model proposes topics; this puts the ones people really read about first and leaves out the ones
the channel has already covered. The signal is how many people open the topic's English Wikipedia
article a day (Wikimedia's public page view API: free, no key):

    score = log10(1 + median daily readers of the last 30 counted days)

Switch: `topic_supply` in channels/<id>.json. When Wikimedia is down, refuses or needs more than
5 s in all, the model's own order stands and one line says so. Nothing is stored.

Wikimedia allows a client without contact details few requests and counts page views and article text
together: on 2026-12-21 ten quick view requests brought HTTP 429, and then the article that grounds the
script was refused too. Hence one request for all counts, gaps filled one article at a time, a stop at
the first refusal, and `ground_first`: today's choice has its article before anything is measured.
"""
from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import math
import re
import statistics
import time
from urllib.parse import quote, unquote

from factverse import config as fv
from factverse.wallclock import OutOfTime, within

PAGEVIEWS = "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
WIKI_API = "https://en.wikipedia.org/w/api.php"
LIMIT_S = 5.0                   # for the whole check, not per request
DAYS = 30
LAG_DAYS = 2                    # the newest days are not counted yet
MAX_UNREAD = 6                  # articles that could not be read before the asking stops (1223-YTFIX S2)
READ_TOTAL_S = 180.0            # for the article texts of one day's choice together
PROPOSALS = 10                  # asked of the model with the switch on (off: 5, as before)
UA = {"User-Agent": "ExplainerTopicCheck/1.0 (automated educational video pipeline)"}


class SourceDown(Exception):
    """Wikimedia did not answer in time, or not with data."""


def enabled() -> bool:
    return bool(fv.CHANNEL_ID) and fv.flag("topic_supply", False)


# ============================================================ what the channel has covered
def article_key(name) -> str:
    """One key per article, from a title or an en.wikipedia.org URL."""
    s = str(name or "").strip()
    m = re.match(r"https?://en\.(?:m\.)?wikipedia\.org/wiki/([^?#]+)", s)
    s = unquote(m.group(1)) if m else s
    return re.sub(r"\s+", " ", s.replace("_", " ")).strip().lower()


def made_rows() -> list[dict]:
    """`made_topics` of the channel file: videos made outside this pipeline, which the topic memory
    (used_topics.json) never saw. {"title", "articles", "video", "date"} each."""
    rows = fv.setting("made_topics", [])
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def made_articles(used_urls) -> set[str]:
    out = {article_key(u) for u in (used_urls if isinstance(used_urls, list) else [])}
    for row in made_rows():
        out |= {article_key(a) for a in row.get("articles") or []}
    return out - {""}


def covered(name, made: set[str]) -> str:
    """The made article this one is again, or "": the same article, or one that holds the other's full
    name ("Panama Canal expansion" after "Panama Canal"). A one-word name ("Nebula") only equals itself."""
    key = re.sub(r"\s*\([^)]*\)$", "", article_key(name))
    for m in sorted(made):
        bare = re.sub(r"\s*\([^)]*\)$", "", m)
        if article_key(name) == m or (key and key == bare and "(" not in m + article_key(name)):
            return m
        small, big = sorted((key, bare), key=len)
        if " " in small and re.search(rf"(?<!\w){re.escape(small)}(?!\w)", big):
            return m
    return ""


# ============================================================ Wikipedia
class Reader:
    """`extract` (sources.wiki_extract) with a limit for the whole day's choice: after MAX_UNREAD
    articles that could not be read, or READ_TOTAL_S, every further one is ("", "") at once."""

    def __init__(self, extract):
        self.extract, self.unread, self.end, self.said = extract, 0, time.monotonic() + READ_TOTAL_S, False

    def __call__(self, name: str) -> tuple[str, str]:
        if self.unread < MAX_UNREAD:
            try:
                text, url = within(self.end - time.monotonic(), self.extract, name)
                self.unread += not text
                return text, url
            except OutOfTime:
                self.unread = MAX_UNREAD
        if not self.said:
            print("  ⏹️ Wikipedia articles are not coming through - no further one is asked for.")
            self.said = True
        return "", ""


def _get(url: str, params: dict | None, end: float):
    """The JSON answer, None for "no such page", SourceDown for everything else."""
    import requests
    left = end - time.monotonic()
    if left <= 0:
        raise SourceDown("over the time limit")
    try:
        r = requests.get(url, params=params, headers=UA, timeout=left)
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise SourceDown(f"HTTP {r.status_code}")
        return r.json()
    except SourceDown:
        raise
    except Exception as e:  # noqa: BLE001 - timeout, DNS, TLS, a body that is no JSON
        raise SourceDown(type(e).__name__) from e


def _median(views) -> float | None:
    views = [v for v in views if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return float(statistics.median(views)) if views else None


def lookup(names: list[str], end: float) -> tuple[dict[str, str], dict[str, float]]:
    """(name -> the article's own title, article -> median readers a day) from one request.

    Redirects are followed because readers are counted per title and a redirect has next to none. A name
    without an article is missing from the first dict; an article whose counts were not sent along is
    missing from the second (the API sends them for as many as it has at hand)."""
    names = [n for n in dict.fromkeys(names) if n][:50]
    if not names:
        return {}, {}
    d = _get(WIKI_API, {"action": "query", "redirects": 1, "titles": "|".join(names),
                        "prop": "pageviews", "pvipdays": DAYS, "format": "json"}, end)
    q = d.get("query") if isinstance(d, dict) else None
    if not isinstance(q, dict) or not isinstance(q.get("pages"), dict):
        raise SourceDown("empty answer")
    step = {x["from"]: x["to"] for k in ("normalized", "redirects") for x in q.get(k) or []}
    real = {p.get("title"): p for p in q["pages"].values() if "missing" not in p and "invalid" not in p}
    found = {}
    for n in names:
        t = n
        for _ in range(3):              # normalized, then a redirect, then its target
            t = step.get(t, t)
        if t in real:
            found[n] = t
    counts = {t: _median((p.get("pageviews") or {}).values()) for t, p in real.items()}
    return found, {t: n for t, n in counts.items() if n is not None}


def readers(article: str, end: float, today: dt.date | None = None) -> float:
    """Median readers a day; the median, so one day in the news is not demand."""
    last = (today or dt.datetime.now(dt.timezone.utc).date()) - dt.timedelta(days=LAG_DAYS)
    first = last - dt.timedelta(days=DAYS - 1)
    d = _get(f"{PAGEVIEWS}{quote(article.replace(' ', '_'), safe='')}/daily/{first:%Y%m%d}/{last:%Y%m%d}", None, end)
    if d is None:
        return 0.0
    items = d.get("items") if isinstance(d, dict) else None
    n = _median(i.get("views") for i in items or [] if isinstance(i, dict))
    if n is None:
        raise SourceDown("empty answer")
    return n


# ============================================================ the order
def _name(topic: dict) -> str:
    return str(topic.get("wikipedia_title") or topic.get("title_idea") or "").replace("|", " ").strip()[:200]


def _measure(topics: list[dict], made: set[str]) -> tuple[dict, dict, str]:
    """(name -> article, article -> readers, why it could not be measured or "")."""
    found: dict[str, str] = {}
    counts: dict[str, float] = {}
    end = time.monotonic() + LIMIT_S

    def work():
        a, b = lookup([_name(t) for t in topics], end)
        found.update(a)
        counts.update(b)
        for article in dict.fromkeys(a.values()):
            if article not in counts and not covered(article, made):
                counts[article] = readers(article, end)

    # its own thread, because requests' timeout only bounds the gap between two reads
    pool = cf.ThreadPoolExecutor(max_workers=1)
    try:
        pool.submit(work).result(timeout=LIMIT_S)
        return found, counts, ""
    except cf.TimeoutError:
        why = "over the time limit"
    except SourceDown as e:
        why = str(e)
    except Exception as e:  # noqa: BLE001 - a bonus check must never cost the day
        why = type(e).__name__
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return dict(found), {}, why


def ground_first(topics: list, used_urls, extract) -> dict[str, tuple[str, str]]:
    """{title_idea: (article text, url)} of the first proposal that has an article this channel has not
    covered: today's choice, fetched before the check so that a refusal cannot cost it."""
    made = made_articles(used_urls)
    for t in topics:
        idea = str(t.get("title_idea") or "").strip()
        if not idea or covered(_name(t), made):
            continue
        text, url = extract(str(t.get("wikipedia_title") or idea))
        if text and not covered(url, made):
            return {idea: (text, url)}
    return {}


def order(topics: list, used_urls=None) -> list[dict]:
    """The proposals this channel has not covered, most read first, each with `_demand`
    ({"article", "readers", "score"} or None). Never raises."""
    topics = [t for t in topics if isinstance(t, dict)] if isinstance(topics, list) else []
    made = made_articles(used_urls)
    found, counts, why = _measure(topics, made)
    out = []
    for t in topics:
        article = found.get(_name(t))
        again = covered(article or _name(t), made)
        if again:
            print(f"  ⏭️ Already covered on this channel ({again}): {str(t.get('title_idea'))[:60]}")
            continue
        n = counts.get(article)
        out.append(dict(t, _demand=None if n is None else
                        {"article": article, "readers": n, "score": math.log10(1 + n)}))
    if why:
        print(f"  ⚠️ Wikipedia readers not checked ({why}) - the model's order stands.")
        return out
    out.sort(key=lambda t: -(t["_demand"]["score"] if t["_demand"] else 0.0))
    for t in out:
        d = t["_demand"]
        print(f"  📈 {d['score']:.2f}  {d['readers']:>7.0f} readers a day  {d['article']}" if d
              else f"  📈  -    no article found    {_name(t)}")
    return out
