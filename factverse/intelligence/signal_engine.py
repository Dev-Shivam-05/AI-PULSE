"""
The Intelligence Brain — turn free signal feeds into a ranked content shortlist.

Pipeline:
    gather  -> pull candidates from primary AI sources (sources.py)
    filter  -> keep AI/tech-relevant items, drop already-covered topics
    score   -> blend (per-source) strength + niche relevance + recency -> 0..100 fit
    rank    -> return the strongest items
    brief   -> (optional, LLM) turn the chosen item into a format + angle + hook

Ranking is pure Python (no LLM, no API key) so it is cheap, deterministic, and
testable on its own. The LLM is only used in brief() to craft the angle.
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from factverse import config as fv
from factverse.intelligence import sources

# Words that mark an item as on-niche for an AI/tech channel.
KEYWORDS = (
    "ai", "a.i", "llm", "gpt", "claude", "gemini", "llama", "mistral", "qwen",
    "model", "benchmark", "agent", "openai", "anthropic", "deepmind", "hugging face",
    "neural", "transformer", "inference", "fine-tune", "finetune", "rag", "diffusion",
    "robot", "chip", "gpu", "nvidia", "dataset", "open source", "open-source",
    "multimodal", "reasoning", "training", "prompt", "embedding", "vision", "voice",
    "machine learning", "deep learning", "generative",
)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())


# order 1223-YTFIX S4: a search that is not AI-only (`niche` False) is gated by whole words. As
# substrings, "ai" passed "pain" and "mail". An ending or a version number may follow ("agents",
# "qwen4"); the names a substring used to catch inside a longer one are listed.
_WHOLE = re.compile(r"\b(?:" + "|".join(re.escape(" ".join(_norm(k).split())) for k in KEYWORDS)
                    + r"|chatgpt|ollama|agentic|robotics?|finetuning|fine tuning|llamacpp)(?:s|\d\w*)?\b")


def _relevance(item: dict) -> float:
    t = " " + _norm(item.get("title", "")) + " "
    if item.get("kind") == "tool" and item.get("niche") is False:
        hits = len({m.group(0) for m in _WHOLE.finditer(re.sub(r" +", " ", t))})
    else:
        hits = sum(1 for k in KEYWORDS if k in t)
    rel = min(hits, 5) / 5.0
    if item.get("niche"):           # AI-native source: never gate it out
        rel = max(rel, 0.6)
    return rel


def _parse_dt(s: str):
    if not s:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%fZ"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
        except Exception:
            continue
    try:  # RFC-822 (RSS pubDate)
        dt = parsedate_to_datetime(s)
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    except Exception:
        return None


def _recency_boost(published: str) -> float:
    dt = _parse_dt(published)
    if not dt:
        return 0.5
    age_h = (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0
    return max(0.05, math.exp(-age_h / 72.0))  # ~3-day decay


def _used_titles() -> list[str]:
    f = fv.BASE / "used_topics.json"
    if f.exists():
        try:
            return [str(x) for x in json.loads(f.read_text(encoding="utf-8"))]
        except Exception:
            return []
    return []


def _used_topics() -> set[str]:
    return {_norm(x) for x in _used_titles()}


def _used_urls() -> set[str]:
    f = fv.BASE / "used_urls.json"
    if f.exists():
        try:
            return {str(x).strip().rstrip("/") for x in json.loads(f.read_text(encoding="utf-8"))}
        except Exception:
            return set()
    return set()


_STOP = {"the", "a", "an", "of", "to", "in", "for", "and", "on", "is", "are",
         "with", "at", "its", "it", "s", "new", "how", "why", "what"}


def _tokens(s: str) -> set[str]:
    return {w for w in _norm(s).split() if len(w) > 2 and w not in _STOP}


def _too_similar(title: str, used: set[str], threshold: float = 0.5) -> bool:
    """Token-overlap near-duplicate check. Catches the same story re-worded
    ('NVIDIA & Hugging Face Partners' vs 'NVIDIA & Hugging Face Forge New Path')
    that exact/substring matching misses — the failure that once published two
    near-identical videos."""
    t = _tokens(title)
    if len(t) < 3:
        return False
    for u in used:
        ut = _tokens(u)
        if len(ut) < 3:
            continue
        inter = len(t & ut)
        if inter / min(len(t), len(ut)) >= threshold:
            return True
    return False


def _is_used(title: str, used: set[str], threshold: float = 0.5) -> bool:
    nt = _norm(title)
    for u in used:
        if not u:
            continue
        # substring matching only for real titles; short strings would over-block
        if len(u) >= 12 and (u in nt or nt in u):
            return True
        if u == nt:
            return True
    return _too_similar(title, used, threshold=threshold)


# The same story published as a paper reads worse on video than as news; weight kinds.
_KIND_WEIGHT = {"news": 1.0, "discussion": 0.9, "research": 0.75, "tool": 1.0}


# What the last rank() gathered, before its cut. tool_pool() reads the tool items that lost
# their slot to news from here, so they cost no second request.
_GATHERED: list = []


def url_key(url) -> str:
    """One key per page: no scheme, www, trailing slash, .git or letter case."""
    u = re.sub(r"^https?://(?:www\.)?", "", str(url or "").strip().lower()).rstrip("/")
    return u[:-4] if u.endswith(".git") else u


# order 1223-YTFIX B1: one project, however it is listed again. Endings a port, a copy or a converted
# upload adds to the name:
_ENDINGS = re.compile(r"(?:[-_. ]+(?:for[-_. ]+)?(?:windows|win(?:32|64)?|mac|macos|osx|linux|ubuntu|wsl|android|ios|"
                      r"iphone|desktop|x64|x86|arm64|fork|forked|mirror|copy|clone|port|unofficial|gguf|gptq|awq|"
                      r"mlx|onnx|exe|installer|portable))+$")
_SITE_PAGES = {"blog", "papers", "docs", "spaces", "datasets", "collections", "topics", "orgs", "sponsors",
               "features", "marketplace", "about", "learn", "posts"}
_PROJECT_URL = re.compile(r"(?:github\.com|huggingface\.co)/([\w.-]+)/([\w.-]+)")
_TITLE_REPO = re.compile(r"^\s*[\w.-]+/([\w.-]+?)(?=\s*(?::|$|\u2014|\s-\s))")
_DERIVED = (r"(?:based on|fork(?:ed)? (?:of|from)|port(?:ed)? (?:of|from)|clone[d]? (?:of|from)|copy of|copied from|"
            r"mirror of|rewrite of|build of|version of|wrapper (?:for|around)|gui for)\s+(?:the\s+)?(?:[\w.-]+/)?")


def _project_name(name) -> str:
    n = str(name or "").strip().lower()
    n = n[:-4] if n.endswith(".git") else n
    bare = _ENDINGS.sub("", n)
    return re.sub(r"[-_. ]+", "", bare or n)


def project_key(url) -> str:
    """The project behind a GitHub or Hugging Face address: the repository name in lower case, without
    its owner, separators and platform endings. "" for every other page."""
    m = _PROJECT_URL.match(url_key(url))
    return _project_name(m.group(2)) if m and m.group(1) not in _SITE_PAGES else ""


def made_projects(titles, urls) -> set[str]:
    """The projects of the used lists: from their addresses, and from titles that start "owner/name"."""
    out = {project_key(u) for u in urls}
    for t in titles:
        m = _TITLE_REPO.match(str(t or ""))
        if m:
            out.add(_project_name(m.group(1)))
    return {k for k in out if len(k) >= 3}


def already_made(item: dict, made: set[str]) -> str:
    """The made project this item is again (same name, a port, a copy, another site, or a description
    that says so), or ""."""
    key = project_key(item.get("url"))
    if not key:
        return ""
    if key in made:
        return key
    if item.get("kind") == "tool":
        text = f"{item.get('title') or ''} {item.get('about') or ''}".lower()
        for m in re.finditer(_DERIVED + r"([\w.-]+(?: [\w.-]+)?)", text):
            words = m.group(1).split()
            for name in (" ".join(words), words[0]):
                if _project_name(name.strip(".")) in made:
                    return _project_name(name.strip("."))
    return ""


def rank(limit: int = 10) -> list[dict]:
    """Return the top `limit` content candidates, each with a 0..100 fit_score."""
    candidates = sources.gather_all()
    _GATHERED[:] = candidates
    return score(candidates)[:limit]


def tool_pool(limit: int = 30) -> list[dict]:
    """spec KESTREL-MERGE-1223 F1: tool candidates that do not compete with news for a slot.
    The wider feeds plus the tool items rank() gathered and cut; same filters and score as
    rank(), one entry per URL. Never raises."""
    try:
        items = [c for c in _GATHERED if c.get("kind") == "tool"]
        items += sources.github_rising() + sources.show_hn_repos()
        out, seen = [], set()
        for c in score(items):
            key = url_key(c.get("url"))
            if key and key not in seen:
                seen.add(key)
                out.append(c)
        return out[:limit]
    except Exception as e:  # noqa: BLE001 - extra supply must never cost the day
        print(f"  ⚠️ wider tool supply skipped: {type(e).__name__}: {e}")
        return []


def score(candidates: list[dict]) -> list[dict]:
    """Drop off-niche and already covered items; the rest with a 0..100 fit_score, best first."""
    used = _used_topics()
    used_urls = _used_urls()
    made = made_projects(_used_titles(), used_urls)

    # Normalize source strength WITHIN each feed so a 300-point HN story doesn't
    # bury every arXiv paper and blog post (different scales per source).
    feed_max: dict[str, float] = {}
    feed_min: dict[str, float] = {}
    for c in candidates:
        s = c.get("source", "?")
        sc = c.get("score", 0.0)
        feed_max[s] = max(feed_max.get(s, 0.0), sc)
        feed_min[s] = min(feed_min.get(s, sc), sc)

    scored: list[dict] = []
    seen: set[str] = set()
    for c in candidates:
        title = (c.get("title") or "").strip()
        if not title:
            continue
        key = _norm(title)
        if key in seen:
            continue
        rel = _relevance(c)
        if rel <= 0:
            continue                       # off-niche (HN noise)
        if _is_used(title, used):
            continue                       # already covered (title match)
        if (c.get("url") or "").strip().rstrip("/") in used_urls:
            continue                       # already covered (same article, new headline)
        again = already_made(c, made)
        if again:
            print(f"  ⏭️ Already made as {again!r}: {title[:80]}")
            continue                       # the same project under another address
        seen.add(key)

        src = c.get("source", "?")
        fm = feed_max.get(src, 0.0) or 1.0
        if feed_max.get(src, 0.0) == feed_min.get(src, 0.0):
            # uniform-score feed (RSS/arXiv): no ranking signal, so stay neutral
            # instead of letting every item claim a perfect score
            src_norm = 0.5
        else:
            src_norm = c.get("score", 0.0) / fm
        rec = _recency_boost(c.get("published", ""))
        if c.get("kind") == "tool":
            # trending feeds are pre-filtered for "hot right now"; the item's
            # created date is not staleness, so don't let the decay bury tools
            rec = max(rec, 0.5)
        fit = 100 * (0.35 * src_norm + 0.30 * rel + 0.35 * rec)
        fit *= _KIND_WEIGHT.get(c.get("kind", "news"), 1.0)
        item = dict(c)
        item["fit_score"] = round(fit, 1)
        item["relevance"] = round(rel, 2)
        item["recency"] = round(rec, 2)
        scored.append(item)

    scored.sort(key=lambda x: x["fit_score"], reverse=True)
    return scored


def brief(item: dict) -> dict:
    """Optionally enrich the chosen item with an LLM-generated format + angle + hook."""
    from factverse import llm

    prompt = f"""You are the editor of a faceless but authoritative AI/tech YouTube channel.
Trending item: "{item['title']}" (source: {item['source']}).

Pick the best FORMAT (one of: explainer, news_roundup, tool_howto, short_take) and write a
curiosity-driven angle. Be accurate; do NOT invent facts not implied by the title.
Return ONLY JSON:
{{"format":"...","title_idea":"<=60 chars","angle":"1-2 sentences","hook":"first 2 spoken lines"}}"""
    data = llm.generate_json(prompt)
    return {**item, "brief": data} if data else item


if __name__ == "__main__":
    print("=" * 78)
    print("  FactVerse Intelligence Brain - live AI signal ranking")
    print("=" * 78)
    top = rank(limit=10)
    if not top:
        print("\n  No candidates returned. Check internet / that 'requests' is installed.")
    for i, c in enumerate(top, 1):
        print(f"\n{i:2d}. [{c['fit_score']:5.1f}]  {c['title'][:84]}")
        print(f"     {c['source']:18s} rel={c['relevance']} rec={c['recency']}  {c['url'][:64]}")
    print()
