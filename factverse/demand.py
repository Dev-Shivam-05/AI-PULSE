"""F2 of docs/spec/KESTREL-MERGE-1223.md: demand and competition before choosing a topic.

score = log10(1 + V) / (1 + F / 5), where, among the top 10 search results whose title names
the topic, V is the median views per day and F counts those at most 30 days old.

Ships OFF (`demand_rank` false): YouTube's API policy forbids building new metrics from its
data, and the same API project uploads our videos. Only reorders, never removes a candidate,
stores nothing. `demand_autocomplete` (false) adds an unofficial suggestions endpoint.
"""
from __future__ import annotations

import datetime as dt
import math
import re
import statistics

from factverse import config as fv

MAX_SEARCHES = 8                # search.list calls in one publishing run
FRESH_DAYS = 30
RESULTS = 10
SUGGEST = "https://suggestqueries.google.com/complete/search"

_SEEN: dict = {}                # phrase -> measurement, for this process only
_CLIENT: list = []


def squash(s) -> str:
    """Names are compared lowercased, without anything but letters and digits."""
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def tool_name(item: dict) -> str:
    """'https://github.com/o/gpu-unlock' -> 'gpu unlock'."""
    last = str(item.get("url") or "").rstrip("/").split("/")[-1]
    return " ".join(w for w in re.split(r"[-_.]+", last) if w)


def score_of(videos: list[tuple[float, float]]) -> tuple[int, int, float]:
    """(R, F, score) from the (views, age in days) of the results that name the topic."""
    if not videos:
        return 0, 0, 0.0
    v = statistics.median(views / max(age, 1.0) for views, age in videos)
    fresh = sum(age <= FRESH_DAYS for _, age in videos)
    return len(videos), fresh, math.log10(1 + v) / (1 + fresh / 5)


def _client():
    if not _CLIENT:
        from googleapiclient.discovery import build
        from factverse import analytics
        _CLIENT.append(build("youtube", "v3", credentials=analytics._creds(), cache_discovery=False))
    return _CLIENT[0]


def _suggestions(phrase: str) -> int:
    """How many of the 10 autocomplete suggestions name the topic. 0 on any failure."""
    try:
        import requests
        r = requests.get(SUGGEST, params={"client": "firefox", "ds": "yt", "q": phrase}, timeout=10)
        return sum(squash(phrase) in squash(s) for s in r.json()[1][:RESULTS]) if r.status_code == 200 else 0
    except Exception:  # noqa: BLE001
        return 0


def measure(phrase: str, now: dt.datetime | None = None) -> dict | None:
    """{"phrase", "R", "F", "score"} or None when it could not look (no token, quota, network,
    a name without Latin letters, or this run's searches are used up). Never raises."""
    name = squash(phrase)
    if not name:
        return None
    if name in _SEEN:
        return _SEEN[name]
    if len(_SEEN) >= MAX_SEARCHES:
        return None
    _SEEN[name] = None          # a failed search used its call too
    try:
        yt = _client()
        now = now or dt.datetime.now(dt.timezone.utc)
        found = yt.search().list(part="snippet", type="video", q=phrase, maxResults=RESULTS).execute()
        ids = [i["id"]["videoId"] for i in found.get("items", []) if (i.get("id") or {}).get("videoId")]
        rows = []
        if ids:
            res = yt.videos().list(part="statistics,snippet", id=",".join(ids)).execute()
            for v in res.get("items", []):
                if name in squash(v["snippet"].get("title")):
                    born = dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
                    rows.append((float((v.get("statistics") or {}).get("viewCount", 0)),
                                 (now - born).total_seconds() / 86400))
        r, f, s = score_of(rows)
        if fv.flag("demand_autocomplete", False):
            s += _suggestions(phrase) / 10
        _SEEN[name] = {"phrase": phrase, "R": r, "F": f, "score": s}
    except Exception as e:  # noqa: BLE001 - the type only: the text can quote a request
        print(f"  ⚠️ demand of {phrase[:40]!r} not measured: {type(e).__name__}")
    return _SEEN[name]


def table(phrases: list[str], results: list[dict | None], chosen: int) -> str:
    out = ["| Phrase | Results naming it | Of those new | Score | Chosen |", "|---|---|---|---|---|"]
    for i, (p, m) in enumerate(zip(phrases, results)):
        name = re.sub(r"[|\[\]<>`\r\n]", " ", p)[:60]
        nums = f"{m['R']} | {m['F']} | {m['score']:.2f}" if m else "- | - | not measured"
        out.append(f"| {name} | {nums} | {'yes' if i == chosen else ''} |")
    return "\n".join(out)


def order(phrases: list[str]) -> list[int]:
    """The indexes of `phrases`, highest score first. Ties, failures and whatever was not
    measured keep their place, so no data at all means the order that came in."""
    results = [measure(p) for p in phrases[:MAX_SEARCHES]]
    results += [None] * (len(phrases) - len(results))
    ranked = sorted(range(len(phrases)), key=lambda i: -(results[i]["score"] if results[i] else 0.0))
    if any(results):
        from factverse.outliers import step_summary
        text = "Demand check\n\n" + table(phrases[:MAX_SEARCHES], results, ranked[0])
        print("  📈 " + text.replace("\n", "\n  "))
        step_summary(text)
    return ranked


def sort_tools(tools: list[dict], head_urls: set) -> list[dict]:
    """The tool lane's candidates with the owner's queue and the follow-ups (`head_urls`) first
    and the rest by demand. Returns the list unchanged when the switch is off or on any error."""
    try:
        if not fv.flag("demand_rank", False):
            return tools
        head = [c for c in tools if c.get("url") in head_urls]
        rest = [c for c in tools if c.get("url") not in head_urls]
        return head + [rest[i] for i in order([tool_name(c) for c in rest])] if rest else tools
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ demand order skipped: {type(e).__name__}")
        return tools


def best_topic(topics: list[dict]) -> dict:
    """The evergreen proposal with the most demand; the model's first one on a tie or no data."""
    try:
        phrases = [str(t.get("search_phrase") or t.get("title_idea") or "") for t in topics]
        return topics[order(phrases)[0]]
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ demand order skipped: {type(e).__name__}")
        return topics[0]
