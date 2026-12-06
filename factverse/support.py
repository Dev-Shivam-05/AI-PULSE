"""A1-1206b: fan-funding link blocks (docs/strategy/MONETIZATION-1206.md, fan funding first).

ToolDojo has no supporter account yet; creating one is an owner step
(docs/OWNER-STEPS-A1-1206b.md). Until `support_url` is set in config.json (or a clone's
channels/<id>.json overlay), every function here returns "" and no published text changes:
a dead or placeholder link in a live description is worse than none.

The URL is typed by the owner, but it still goes through the same scheme guard as every
other link we publish (`site.safe_link`), and only https is accepted: a donation link that
silently downgrades to http is the one link a viewer must be able to trust.
"""
from __future__ import annotations

from factverse import config as fv

# One line each, so a rewrite pass or a length cut can find and drop the block whole.
SUPPORT_MARK = "☕ Support"
DEFAULT_LINE = "the free guides and GPU tests"
# yt_upload cuts the description at 4900 bytes (factverse_engine.py); stay inside it.
DESC_MAX_BYTES = 4900


def support_url() -> str:
    """The owner's supporter page, or "" when unset or not https."""
    u = str(fv.setting("support_url", "") or "").strip()
    return u if u.lower().startswith("https://") and " " not in u else ""


def support_line() -> str:
    """'☕ Support <what it pays for>: <url>' or "" when there is no usable URL."""
    url = support_url()
    if not url:
        return ""
    what = str(fv.setting("support_text", "") or "").strip() or DEFAULT_LINE
    # The text is the owner's; keep it to one short line whatever was typed.
    what = " ".join(what.split())[:80]
    return f"{SUPPORT_MARK} {what}: {url}"


def add_to_description(desc: str, max_len: int = DESC_MAX_BYTES) -> str:
    """Append the support line as the LAST paragraph. Idempotent: an older copy of the
    line (a rewrite pass echoed it, or the URL changed) is cut first. The line is only
    added when it fits inside max_len bytes - the description is never cut to make room.
    Never raises: on any failure the description goes out as it came in."""
    try:
        line = support_line()
        desc = str(desc or "")
        if not line:
            return desc
        kept = "\n".join(ln for ln in desc.split("\n") if not ln.startswith(SUPPORT_MARK))
        kept = kept.rstrip()
        out = f"{kept}\n\n{line}" if kept else line
        return out if len(out.encode("utf-8")) <= max_len else kept
    except Exception:  # noqa: BLE001 - a support line must never cost the upload
        return desc


def add_to_comment(text: str) -> str:
    """The pinned comment ends with the support line (once). It runs AFTER the upload
    (run()'s double-publish window), so it never raises."""
    try:
        line = support_line()
        text = str(text or "")
        if not line or SUPPORT_MARK in text:
            return text
        return f"{text.rstrip()}\n\n{line}"
    except Exception:  # noqa: BLE001
        return text
