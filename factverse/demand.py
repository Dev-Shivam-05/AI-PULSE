"""A1-1206b: S12 search-demand ranking and S13 packaging candidates
(docs/strategy/MONETIZATION-1206.md sections 3 and 4A).

S12 - our OWN YouTube search terms (the Analytics collector's `search_terms`, 28-day window)
decide the ORDER in which the tool lane tries its feed candidates. It never removes one and
never blocks a day (plan 4A: "a demand screen ... will RANK candidates, not block days"; D8:
only truth, rights and a usable render may block). A candidate whose distinctive words appear in
what viewers already typed to find us is tried before one that matches nothing; ties keep the
feed's order. Kill switch `demand_rank`.

S13 - which published videos are worth repackaging first. CTR exists only in the Reporting API
reach rows (`reach_rows`, v3-G.3); when no snapshot carries them the engine says so and ranks by
search demand alone. It proposes nothing the model did not already write: the A/B pair is the
ledger's `title` vs `title_alt`, plus a flag when the title lacks the top search phrase.

Pure functions plus two fail-soft seams; no network, no LLM.
"""
from __future__ import annotations

import re
from pathlib import Path

# Words that say nothing about WHICH tool a viewer wanted: they would tie every AI repo to
# every search. Lower-case; tokens shorter than MIN_TOKEN are ignored anyway.
GENERIC = frozenset("""
    the and for how can you are not use run get new now why its all any one top vs
    with from that this your what when which into have will been about free best using
    github huggingface install installation download tutorial guide setup
    open source model models tool tools agent agents local llms
    code python video videos review test tested fast faster
""".split())
MIN_TOKEN = 3
_WORD = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> set[str]:
    """Distinctive lower-case words of a title, URL or search phrase."""
    return {w for w in _WORD.findall(str(text or "").lower())
            if len(w) >= MIN_TOKEN and w not in GENERIC and not w.isdigit()}


def term_views(terms_snap) -> list[tuple[str, int]]:
    """[(search phrase, views)] summed over every video, most first. Accepts the
    collector's `search_terms` dict ({"videos": {id: [[term, views], ...]}})."""
    vids = (terms_snap or {}).get("videos") if isinstance(terms_snap, dict) else None
    acc: dict[str, int] = {}
    for rows in (vids if isinstance(vids, dict) else {}).values():
        for r in rows if isinstance(rows, list) else []:
            if not (isinstance(r, (list, tuple)) and len(r) >= 2):
                continue
            term = " ".join(str(r[0]).lower().split())
            try:
                n = int(float(r[1]))
            except (TypeError, ValueError):
                continue
            if term and n > 0:
                acc[term] = acc.get(term, 0) + n
    return sorted(acc.items(), key=lambda kv: (-kv[1], kv[0]))


def score(cand: dict, terms: list[tuple[str, int]]) -> int:
    """Search views of every phrase whose distinctive words ALL appear in the candidate's
    title or URL path (owner/repo or the HF model id).

    All, not any: measured on the 38 real candidates in state/shadow_queue.jsonl, a
    one-shared-word rule tied a bare-metal "UEFI" LLM to the "nv uefi unlocker" searches
    and a Claude UI skill to "claude black hole"."""
    cand = cand if isinstance(cand, dict) else {}
    url = str(cand.get("url") or "")
    path = url.split("://", 1)[-1].split("/", 1)[-1] if "://" in url else ""
    mine = tokens(f"{cand.get('title', '')} {path}")
    if not mine:
        return 0
    return sum(n for t, n in terms if tokens(t) and tokens(t) <= mine)


def rank(cands: list[dict], terms: list[tuple[str, int]]) -> list[dict]:
    """Stable reorder: higher demand first, the feed's order within a tie."""
    if not terms or not cands:
        return list(cands or [])
    scored = [(score(c, terms), i, c) for i, c in enumerate(cands)]
    return [c for s, i, c in sorted(scored, key=lambda t: (-t[0], t[1]))]


def rank_tools(cands: list[dict], analytics_path: Path | None = None) -> list[dict]:
    """The tool lane's seam. Off, no terms or any failure -> the input order, unchanged."""
    try:
        from factverse import config as fv
        if not fv.flag("demand_rank", False):
            return list(cands or [])
        from factverse import memory
        terms = term_views(memory.newest(memory.snapshots(analytics_path), "search_terms"))
        out = rank(cands, terms)
        moved = [c for c in out[:3] if score(c, terms) > 0 and c.get("kind") == "tool"]
        for c in moved:
            print(f"  🔎 demand rank: {c.get('title', '')[:60]!r} matches "
                  f"{score(c, terms)} of our search views")
        return out
    except Exception as e:  # noqa: BLE001 - ranking must never cost the day
        print(f"  ⚠️ demand rank skipped: {type(e).__name__}: {e}")
        return list(cands or [])


# ------------------------------------------------------------------ S13 packaging
def _vid(url) -> str:
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", str(url or ""))
    return m.group(1) if m else ""


def _num(v) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.0
    return f if f == f and f not in (float("inf"), float("-inf")) else 0.0


def reach_by_video(snaps: list[dict]) -> dict[str, dict]:
    """{video: {"impr", "ctr"}} summed over every snapshot's reach rows; CTR is the
    impression-weighted mean on the CSV's own scale. {} when no snapshot has them."""
    acc: dict[str, list[float]] = {}
    seen: set[tuple] = set()
    for snap in reversed(snaps or []):          # newest copy of a (date, video) wins
        heads, rows = snap.get("reach_headers"), snap.get("reach_rows")
        if not (isinstance(heads, list) and isinstance(rows, list)):
            continue
        try:
            idate, ivid = heads.index("date"), heads.index("video_id")
            iimp, ictr = (heads.index("video_thumbnail_impressions"),
                          heads.index("video_thumbnail_impressions_ctr"))
        except ValueError:
            continue
        for r in rows:
            if not (isinstance(r, list) and len(r) > max(idate, ivid, iimp, ictr)):
                continue
            key = (str(r[idate]), str(r[ivid]))
            if key in seen:
                continue
            seen.add(key)
            a = acc.setdefault(str(r[ivid]), [0.0, 0.0])
            a[0] += _num(r[iimp])
            a[1] += _num(r[iimp]) * _num(r[ictr])
    return {v: {"impr": int(a[0]), "ctr": (a[1] / a[0]) if a[0] else None} for v, a in acc.items()}


def packaging_candidates(rows: list[dict], snaps: list[dict], top: int = 5) -> dict:
    """The long-forms most worth a title/thumbnail test, best first.

    Opportunity = 28-day search views landing on the video (S2/S12: search is the one
    traffic source that has worked). A row is flagged `title_misses_query` when the title
    does not contain every distinctive word of the video's top search phrase."""
    terms_snap = None
    for s in reversed(snaps or []):
        if isinstance(s.get("search_terms"), dict):
            terms_snap = s["search_terms"]
            break
    vids = (terms_snap or {}).get("videos") or {}
    reach = reach_by_video(snaps)
    by_id = {}
    for r in rows or []:
        if isinstance(r, dict) and r.get("status") == "PUBLISHED" and _vid(r.get("youtube_url")):
            by_id[_vid(r.get("youtube_url"))] = r
    out = []
    for vid, qs in vids.items():
        row = by_id.get(vid)
        if not row or not isinstance(qs, list):
            continue
        qs = [q for q in qs if isinstance(q, (list, tuple)) and len(q) >= 2]
        if not qs:
            continue
        views = sum(int(_num(q[1])) for q in qs)
        top_q = str(qs[0][0])
        title = str(row.get("title") or "")
        out.append({
            "video": vid, "format": row.get("format"), "title": title,
            "title_alt": str(row.get("title_alt") or "") or None,
            "thumb_text": row.get("thumb_text"),
            "search_views_28d": views,
            "top_queries": [[str(q[0]), int(_num(q[1]))] for q in qs[:3]],
            "title_misses_query": bool(tokens(top_q) - tokens(title)),
            "impressions": (reach.get(vid) or {}).get("impr"),
            "ctr": (reach.get(vid) or {}).get("ctr"),
        })
    out.sort(key=lambda d: (-d["search_views_28d"], d["video"]))
    return {"window": [(terms_snap or {}).get("start"), (terms_snap or {}).get("end")],
            "ctr_available": bool(reach), "videos": out[:top]}
