"""v3-CL.5: what a clone channel does differently at UPLOAD time.

Kept out of ai_pipeline so ToolDojo's publish path stays as it is: with FV_CHANNEL unset every
function here returns ToolDojo's existing value.

Rules (spec docs/spec/v3-CL.5-clone-schedule-live.md):
  - A clone ALWAYS uploads private (v3-CL.6). `"upload_privacy": "schedule"` in its channel
    file arms the release gate, which may then give a passed video a publish time.
  - The upload itself gets no publishAt, no public playlist and no comment.
  - Shorts metadata is assembled from the video's own fields. The generic metadata prompt has no
    source text and invented a wrong opponent for the Battle of Actium (2026-12-04 dry run).
"""
from __future__ import annotations

from factverse import config as fv

TOOLDOJO_CATEGORY = "28"      # Science & Technology: the value the engine always used


def private_only() -> bool:
    """v3-CL.6: EVERY clone upload is private. A publish time is set afterwards, by the
    release gate, on what passed (factverse/clone_release.py)."""
    return bool(fv.CHANNEL_ID)


def armed() -> bool:
    """May the release gate publish for this channel? Only the exact word 'schedule' arms
    it; anything else fails closed."""
    if not fv.CHANNEL_ID:
        return False
    return str(fv.setting("upload_privacy", "") or "").strip().lower() == "schedule"


def advice_verdict(first: dict, recheck: dict) -> dict:
    """Which advice-gate answer the confidence router reads after a rewrite that PASSED. The
    router was reading the answer from before the rewrite, so a repaired script was always
    held (first real cl-history render, 2026-12-04). ToolDojo (FV_CHANNEL unset) keeps its
    behaviour until its owner decides."""
    return recheck if fv.CHANNEL_ID else first


def category_id() -> str:
    if not fv.CHANNEL_ID:
        return TOOLDOJO_CATEGORY
    cat = str(fv.setting("youtube_category", "") or "").strip()
    return cat if cat.isdigit() else TOOLDOJO_CATEGORY


def playlist_title(default: str) -> str:
    """A clone has one playlist, named by its own tagline (never ToolDojo's AI playlists)."""
    return str(fv.CHANNEL_TAGLINE) if fv.CHANNEL_ID else default


def shorts_meta(script: dict, hooks: list | None, n: int, tags: str) -> list[dict]:
    """Honest Shorts metadata: the Short's own hook, the long-form's title and its source.
    Pure: nothing here is model output that was not already checked with the video."""
    title = str(script.get("title") or "").strip()
    source = str(script.get("source_url") or "").strip()
    out = []
    for i in range(max(0, int(n))):
        hook = str(hooks[i]).strip() if hooks and i < len(hooks) and hooks[i] else ""
        head = hook or (title if n == 1 else f"{title[:70]} Part {i + 1}")
        lines = [f"From the documentary: {title}"]
        if source.startswith("https://"):
            lines.append(f"Source: {source}")
        lines.append(f"{tags} #Shorts".strip())
        out.append({"title": f"{head[:90].rstrip()} #Shorts", "description": "\n".join(lines)})
    return out
