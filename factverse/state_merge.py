"""
Union-merge pipeline state with origin/main so the CI state-save can never lose
a race again.

The old approach (commit, then pull --rebase on conflict) breaks precisely when
it matters: two runs appending to the same JSON files produce rebase conflicts
git cannot resolve, the push retries exhaust, and the day's topic history is
lost — which later causes duplicate published videos.

This module knows the merge semantics of every state file:
  * used_topics.json / used_urls.json  -> ordered union of two lists
  * state/failed_topics.json           -> per-key max of two count dicts
  * state/l2_usage.json                -> per-kind ordered union of used names
  * state/stock_ledger.json            -> ordered line/entry union
  * output/production_log.json         -> union of entries by (timestamp, title)
  * state/runs.jsonl / analytics.jsonl -> ordered line union
  * state/shadow_queue.jsonl           -> ordered line union
  * state/tools_index.json             -> union by page name, later entry wins
  * state/pilot_b.json                 -> dict: origin/main's draw wins, days unioned
  * state/pilot_a.json                 -> frozen design from main; members union, first wins
  * state/first_seen.json              -> per url, earliest signal / evidence time

Usage (from the repo root, typically in CI after `git checkout -B main origin/main`):
    python -m factverse.state_merge <incoming_dir>
where <incoming_dir> holds this run's versions of the files (saved aside before
the checkout). Files missing on either side are handled gracefully.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from factverse import config as fv

FILES = (
    "used_topics.json",
    "used_urls.json",
    "state/failed_topics.json",
    "output/production_log.json",
    "state/runs.jsonl",
    "state/analytics.jsonl",
    # Both are TRACKED and written by the run. A tracked state file that is not
    # stashed AND merged is reverted by `git checkout -B main origin/main` on
    # every CI run: l2_usage would let the same human clip be injected into every
    # video, and stock_ledger would forget the 30-day stock repeat guard.
    "state/l2_usage.json",
    "state/stock_ledger.json",
    # v3-F.1: the site catalog. Every docs/*.html file is DERIVED from this, so
    # losing it to `checkout -B main origin/main` would silently empty the site
    # index on the next rebuild. Basenames must stay unique — main() reads the
    # incoming copy by basename, not by path.
    "state/tools_index.json",
    # v3-F.2/F.3: the video URLs already announced, one list per surface. Lists of
    # strings, so the generic ordered union below is already the right semantics.
    # Losing either to `checkout -B main origin/main` would re-post the same video
    # every day; sharing ONE list between the surfaces would mark a video done for
    # X because Telegram took it, and then X would never post it at all.
    "state/notified.json",
    "state/notified_x.json",
    # v3-F.4: the same treatment again for IG and FB Reels. The count of files
    # this trap applies to grows with every surface, and the reason two surfaces
    # never share one list is the F.3 one: whichever posted first would retire
    # the video for the other, which would then never post it at all.
    "state/notified_ig.json",
    "state/notified_fb.json",
    # v3-M.1 row 16: the second-slot shadow queue, one line per automatic run. A
    # .jsonl, so the ordered line union below is already its merge semantics.
    "state/shadow_queue.jsonl",
    # v3-S.1: Pilot B's assignment and pairs. A DICT, so the generic list union
    # would raise on it; pilot_b.merge keeps origin/main's random draw (earlier days
    # were assigned under it) and unions the days, later `recorded_at` winning.
    "state/pilot_b.json",
    # v3-K.1: task alerts, the fifth surface and its own list (event ids, not video
    # URLs). Written by notify.yml; stashed by publish.yml too, like its siblings.
    "state/notified_tasks.json",
    # v3-P.2: the Pilot A design (frozen once: pairs, arm order, AVD baseline) plus
    # the members run() appends after an upload, and the first-seen timestamps.
    # Both are dicts — the generic list union would RAISE on them under bash -e.
    "state/pilot_a.json",
    "state/first_seen.json",
    # v3-R D11: the viewer comments already answered (or judged not a question). A
    # DICT keyed by comment id — the generic list union would wipe it to [] — and
    # losing it would answer the same comment again on every run.
    "state/replied.json",
)


def _read_text(p: Path) -> str | None:
    try:
        return p.read_text(encoding="utf-8") if p.exists() else None
    except OSError:
        return None


def _merge_list(a, b) -> list:
    # A side that is not a list (a corrupt/hand-edited body: a dict, a scalar) used
    # to raise TypeError here — inside the ONE CI step with no `|| true`, where
    # `bash -e` then kills the state-save and loses ALL state, not just this file.
    # _merge_index got this guard in v3-F.1; the generic fallback never had it.
    a = a if isinstance(a, list) else []
    b = b if isinstance(b, list) else []
    seen, out = set(), []
    for item in a + b:
        key = json.dumps(item, ensure_ascii=False, sort_keys=True)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _merge_counts(a, b) -> dict:
    out = dict(a or {})
    for k, v in (b or {}).items():
        try:
            out[k] = max(int(out.get(k, 0)), int(v))
        except (TypeError, ValueError):
            out.setdefault(k, v)
    return out


def _merge_log(a, b) -> list:
    seen, out = set(), []
    for e in (a or []) + (b or []):
        key = (e.get("timestamp", ""), e.get("title", "")) if isinstance(e, dict) else str(e)
        if key not in seen:
            seen.add(key)
            out.append(e)
    out.sort(key=lambda e: e.get("timestamp", "") if isinstance(e, dict) else "")
    return out[-400:]


def _merge_used(a, b) -> dict:
    """state/l2_usage.json: kind -> list of clip names. Per-key ordered union.

    A name that appears on either side is consumed: an L2 clip is usable at most
    once, so the union must never lose one.
    """
    out = {k: list(v) for k, v in (a or {}).items() if isinstance(v, list)}
    for k, v in (b or {}).items():
        if not isinstance(v, list):
            continue
        cur = out.setdefault(k, [])
        for name in v:
            if name not in cur:
                cur.append(name)
    return out


def _merge_seen(a, b) -> dict:
    """state/stock_ledger.json: clip id -> ISO timestamp. Union, latest wins.

    The ledger answers "did we use this stock clip in the last 30 days", so a
    later sighting is the one that matters and no id may be dropped.
    """
    out = dict(a or {})
    for k, v in (b or {}).items():
        if k not in out or str(v) > str(out[k]):
            out[k] = v
    return out


def _merge_index(a, b) -> list:
    """state/tools_index.json: union keyed by `page`, later entry wins.

    The generic list union dedups on exact equality, so a retry that re-uploads
    the same tool with a different video_url would print that tool TWICE on the
    index. `page` is the identity (one page per tool video); between two rows
    with that key the later date wins, and on an equal date the side that has a
    video_url does (a page written before the upload carries none).
    """
    out: dict[str, dict] = {}
    order: list[str] = []
    # `list(a or [])` raises TypeError on a scalar, and merge_file's caller in CI has
    # no `|| true` — under `bash -e` that would abort the whole state-save step.
    for e in ((a if isinstance(a, list) else []) + (b if isinstance(b, list) else [])):
        if not isinstance(e, dict) or not e.get("page"):
            continue
        key = str(e["page"])
        cur = out.get(key)
        if key not in out:
            order.append(key)
        if cur is None or (str(e.get("date", "")), bool(e.get("video_url"))) >= (
                str(cur.get("date", "")), bool(cur.get("video_url"))):
            out[key] = e
    return [out[k] for k in order]


def _merge_pilot(a, b) -> dict:
    """state/pilot_a.json. The design is frozen: origin/main's copy wins whenever it
    has one (a run can never redraw the assignment). Members are unioned by
    (pair_id, arm); the FIRST record of a slot is the true one."""
    a = a if isinstance(a, dict) else {}
    b = b if isinstance(b, dict) else {}
    base = dict(a) if a.get("pairs") else dict(b)
    seen, mem = set(), []
    for m in list(a.get("members") or []) + list(b.get("members") or []):
        if not isinstance(m, dict):
            continue
        key = (str(m.get("pair_id")), str(m.get("arm")))
        if key not in seen:
            seen.add(key)
            mem.append(m)
    base["members"] = mem
    return base


def _merge_first_seen(a, b) -> dict:
    """state/first_seen.json: url -> {signal, evidence}; the EARLIEST of each wins."""
    out: dict = {}
    for side in (a if isinstance(a, dict) else {}, b if isinstance(b, dict) else {}):
        for url, e in side.items():
            if not isinstance(e, dict):
                continue
            cur = out.setdefault(url, {})
            for k in ("signal", "evidence"):
                v = e.get(k)
                if v and (not cur.get(k) or str(v) < str(cur[k])):
                    cur[k] = v
    return out


def _merge_jsonl(a: str | None, b: str | None) -> str:
    seen, out = set(), []
    for text in (a, b):
        for line in (text or "").splitlines():
            line = line.strip()
            if line and line not in seen:
                seen.add(line)
                out.append(line)
    return "\n".join(out) + ("\n" if out else "")


def merge_file(rel: str, ours_text: str | None, theirs_text: str | None) -> str | None:
    """Return merged file content (text), or None if neither side has it."""
    if ours_text is None and theirs_text is None:
        return None
    if rel.endswith(".jsonl"):
        return _merge_jsonl(theirs_text, ours_text)
    try:
        ours = json.loads(ours_text) if ours_text else None
        theirs = json.loads(theirs_text) if theirs_text else None
    except json.JSONDecodeError:
        # one side corrupt: keep whichever parses; ours wins ties
        for t in (ours_text, theirs_text):
            try:
                json.loads(t or "")
                return t
            except json.JSONDecodeError:
                continue
        return ours_text or theirs_text
    if rel == "state/failed_topics.json":
        merged = _merge_counts(theirs, ours)
    elif rel == "output/production_log.json":
        merged = _merge_log(theirs, ours)
    elif rel == "state/l2_usage.json":
        merged = _merge_used(theirs, ours)
    elif rel == "state/stock_ledger.json":
        merged = _merge_seen(theirs, ours)
    elif rel == "state/tools_index.json":
        merged = _merge_index(theirs, ours)
    elif rel == "state/pilot_b.json":
        from factverse import pilot_b  # noqa: PLC0415
        merged = pilot_b.merge(theirs, ours)
    elif rel == "state/pilot_a.json":
        merged = _merge_pilot(theirs, ours)
        return json.dumps(merged, ensure_ascii=False, indent=2) + "\n"
    elif rel == "state/first_seen.json":
        merged = _merge_first_seen(theirs, ours)
    elif rel == "state/replied.json":
        from factverse import replies  # noqa: PLC0415
        merged = replies.merge(theirs, ours)
    else:
        merged = _merge_list(theirs, ours)
    return json.dumps(merged, ensure_ascii=False, indent=(2 if "production_log" in rel else None))


def channel_path(rel: str, cid: str = "") -> str:
    """v3-CL: where a clone keeps the file ToolDojo keeps at `rel` (fv.DATA / STATE /
    OUTPUT): used_topics.json -> channels/<id>/used_topics.json, state/x -> state/<id>/x,
    output/x -> output/<id>/x. The merge SEMANTICS stay keyed by the canonical `rel`."""
    cid = cid if cid else fv.CHANNEL_ID
    if not cid:
        return rel
    top, _, rest = rel.partition("/")
    return f"channels/{cid}/{rel}" if not rest else f"{top}/{cid}/{rest}"


def main(incoming_dir: str) -> int:
    inc = Path(incoming_dir)
    base = fv.BASE
    changed = 0
    for rel in FILES:
        path = channel_path(rel)
        ours = _read_text(inc / Path(rel).name)          # this run's version (saved aside)
        theirs = _read_text(base / path)                  # origin/main's version (checked out)
        merged = merge_file(rel, ours, theirs)
        if merged is None:
            continue
        dest = base / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if _read_text(dest) != merged:
            dest.write_text(merged, encoding="utf-8")
            changed += 1
    print(f"state-merge: {changed} file(s) updated")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "state_incoming"))
