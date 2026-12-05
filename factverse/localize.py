"""growth C6 (2026-12-05): translated title + description for an upload (YouTube `localizations`).

Why: the niche's search demand sits largely in India, Pakistan, Indonesia and Vietnam (vidIQ,
5 Dec: "new ai tools" IN 25% / PK 19% / US 12%; "silk road" IN 25% / US 16% / VN 7%), and
ToolDojo's viewers are US, Indonesia, India, Russia, Philippines (Studio, 15 Oct - 11 Nov), while
every upload was English-only. See docs/growth/DIAGNOSIS-2026-12-05.md.

    localizations(title, desc) -> {"en": {...}, "hi": {...}, ...} or None

Languages come from config `upload_languages` (list, or a comma string via the
UPLOAD_LANGUAGES env var); empty = off. Only the description's FIRST paragraph is translated:
the rest (links, sources, image credits that licences require) stays English in every language.
Fail soft: any problem returns None and the upload goes out exactly as before.
"""
from __future__ import annotations

import re

from factverse import config as fv

NAMES = {"hi": "Hindi", "ur": "Urdu", "id": "Indonesian", "vi": "Vietnamese", "ru": "Russian",
         "es": "Spanish", "pt": "Portuguese", "bn": "Bengali", "fil": "Filipino"}
MAX_TITLE = 100
MAX_DESC_BYTES = 4900          # same byte budget yt_upload uses for the English description


def languages() -> list[str]:
    raw = fv.setting("upload_languages", [])
    if isinstance(raw, str):
        raw = raw.split(",")
    if not isinstance(raw, list):
        return []
    out = []
    for c in raw:
        c = str(c).strip()
        if c in NAMES and c not in out:
            out.append(c)
    return out


def _clean(s, limit=None) -> str:
    s = re.sub(r"[<>]", "", str(s or "")).strip()
    return s[:limit] if limit else s


def _fit_bytes(s: str) -> str:
    return s.encode("utf-8")[:MAX_DESC_BYTES].decode("utf-8", errors="ignore")


def prompt(title: str, intro: str, langs: list[str]) -> str:
    return ("Translate this YouTube video title and intro paragraph into each language listed. "
            "Keep numbers, units and proper names accurate; natural, not literal; add nothing. "
            f"Each title must be at most {MAX_TITLE - 5} characters. Never use the characters < or >. "
            "Keep '#Shorts' unchanged if present. Answer ONLY with JSON: "
            '{"<code>": {"title": "...", "intro": "..."}}.\n'
            f"Languages: {', '.join(f'{c} ({NAMES[c]})' for c in langs)}\n\n"
            f"TITLE: {title}\n\nINTRO: {intro}")


def assemble(title: str, desc: str, answer, langs: list[str]) -> dict | None:
    """PURE. The localizations dict from the model's answer, or None if nothing usable."""
    if not isinstance(answer, dict):
        return None
    _intro, sep, rest = str(desc or "").partition("\n\n")
    out = {}
    for c in langs:
        row = answer.get(c)
        if not isinstance(row, dict):
            continue
        t, i = _clean(row.get("title"), MAX_TITLE), _clean(row.get("intro"))
        if t and i:
            out[c] = {"title": t, "description": _fit_bytes(i + sep + rest)}
    if not out:
        return None
    out["en"] = {"title": _clean(title, MAX_TITLE), "description": _fit_bytes(_clean(desc))}
    return out


def localizations(title: str, desc: str) -> dict | None:
    try:
        langs = languages()
        if not langs or not str(title or "").strip():
            return None
        from factverse import llm  # noqa: PLC0415 — keep import light for callers
        intro = str(desc or "").partition("\n\n")[0]
        answer = llm.generate_json(prompt(_clean(title, MAX_TITLE), intro, langs),
                                   temperature=0.2, max_tokens=4096)
        return assemble(title, desc, answer, langs)
    except Exception:  # noqa: BLE001 — an upload must never fail over a translation
        return None
