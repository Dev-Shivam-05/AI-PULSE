"""
Knowledge rules for the writer (spec docs/spec/ai-pulse-quality-v3.md, "Knowledge").

Owner, 2026-12-05: "more realistic, worthwhile, knowledge-based videos". The writer call
is unchanged (zero extra LLM calls); under `quality_v3` its prompt gains the rules below
and one new model-written field, `sources`, which is CARRIED through every rewrite pass
(`ai_pipeline._CARRY`) and listed in the description.

A model-written URL is not trusted: a source is listed only when its URL is https and
appears verbatim in the material the writer was given (grounding / source_url / verified
facts), so the description can never cite a page the model invented.
"""
from __future__ import annotations

import re

MAX_SOURCES = 4
FILLER = ("in today's video", "in this video we", "let's dive in", "let's dive into", "game-changer",
          "game changer", "without further ado", "buckle up", "stay tuned", "smash that like",
          "revolutionary", "mind-blowing", "you won't believe")

WRITER_RULE = (
    "\nKNOWLEDGE RULES (this channel teaches; every sentence must earn its place):\n"
    "- Every scene after the hook states at least ONE concrete number from the source (a count,\n"
    "  size, date, price or percent), written in digits.\n"
    "- Every main point gets ONE specific example: a named product, a real documented case, or a\n"
    "  clearly framed scenario (\"picture a support bot...\"). Never invent a real-world incident.\n"
    "- One scene says plainly WHY IT MATTERS to the viewer (what they can do or should check).\n"
    "- No filler: no \"in today's video\", \"let's dive in\", \"game-changer\", no restating the title.\n"
    "- sources: 1-4 objects {\"title\": the page or paper name, \"url\": copied EXACTLY from the source\n"
    "  material above}. Never invent a URL; omit a source you cannot copy.")
WRITER_JSON = '"sources":[{"title":"...","url":"https://..."}],\n'


def filler_hits(text: str) -> list[str]:
    """Filler phrases present in a narration. PURE."""
    low = str(text or "").lower()
    return [f for f in FILLER if f in low]


def _as_sources(raw) -> list[dict]:
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    out = []
    for s in raw:
        if isinstance(s, str):
            s = {"title": "", "url": s}
        if not isinstance(s, dict):
            continue
        url = str(s.get("url") or "").strip()
        title = re.sub(r"\s+", " ", str(s.get("title") or "")).strip()[:140]
        out.append({"title": title, "url": url})
    return out


def trusted_sources(script: dict, source_url: str = "") -> list[dict]:
    """The model's `sources`, keeping only https URLs found verbatim in what the writer
    was given. Deduplicated, at most MAX_SOURCES. PURE."""
    material = " ".join([str(source_url or ""), str(script.get("source_url") or ""),
                         str(script.get("grounding") or ""), str(script.get("verified_facts") or "")])
    seen, out = set(), []
    for s in _as_sources(script.get("sources")):
        url = s["url"].rstrip(".,;)")
        if not url.startswith("https://") or len(url) > 300 or re.search(r"\s", url):
            continue
        if url not in material or url in seen:
            continue
        seen.add(url)
        out.append({"title": s["title"], "url": url})
    return out[:MAX_SOURCES]


def sources_block(sources: list[dict]) -> str:
    """The description's sources list. PURE. Empty string for no sources."""
    if not sources:
        return ""
    lines = [f"- {s['title']}: {s['url']}" if s.get("title") else f"- {s['url']}" for s in sources]
    return "Sources:\n" + "\n".join(lines)


def add_to_description(desc: str, sources: list[dict]) -> str:
    """Append the block once (idempotent: _validate_script runs after every rewrite)."""
    block = sources_block(sources)
    if not block or "\nSources:\n" in "\n" + desc:
        return desc
    return desc.rstrip() + "\n\n" + block
