"""growth C4: the "Watch next" line of a clone long video (channels/<id>.json
`watch_next_cluster`). It points at the long on the SAME channel that is closest in topic and
public before this one goes public, so the link is never dead. Read from the channel's own
uploads list, so videos made outside this pipeline (the explainer longs) count too.
"""
from __future__ import annotations

import re

MARK = "▶ Watch next"
DESC_BYTES = 5000                 # YouTube refuses a longer description
SHORT_MAX_S = 180                 # a Short is at most 3 minutes
_STOP = frozenset("""a an the of and or to in on for how why what when where who which is are was were
did does do it its this that you your they their them from with by at as be can could would has have
had explained explainer documentary evidence shows show story history really actually vs not""".split())


def terms(title: str) -> set:
    words = re.findall(r"[a-z0-9]+", str(title or "").lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in _STOP}


def seconds(iso: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", str(iso or ""))
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def pick(title: str, videos: list, public_by: str, exclude: str = "") -> dict | None:
    """PURE. The video public strictly before `public_by` that shares the most subject words
    with `title`; the newest among equals."""
    mine, best = terms(title), None
    for v in videos or []:
        at = str(v.get("public_at") or "")[:19]
        if not at or at >= str(public_by)[:19] or v.get("id") in (None, "", exclude):
            continue
        score = (len(mine & terms(v.get("title", ""))), at)
        if best is None or score > best[0]:
            best = (score, v)
    return best[1] if best else None


def add_line(description: str, video_id: str) -> str:
    """The line goes after the first paragraph, where it is seen. Unchanged when one is there
    already or when it would not fit."""
    desc = str(description or "")
    if not video_id or MARK in desc:
        return desc
    line = f"{MARK}: https://youtube.com/watch?v={video_id}"
    head, sep, tail = desc.partition("\n\n")
    out = f"{head}\n\n{line}\n\n{tail}" if sep else f"{desc.rstrip()}\n\n{line}"
    return out if len(out.encode("utf-8")) <= DESC_BYTES else desc


def channel_longs(yt) -> list:
    """The token's own channel: every public or scheduled long video, live archives left out."""
    ch = yt.channels().list(part="contentDetails", mine=True).execute()
    uploads = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50,
                                    pageToken=page).execute()
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        page = r.get("nextPageToken")
        if not page:
            break
    out = []
    for start in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,status,contentDetails,liveStreamingDetails",
                             id=",".join(ids[start:start + 50])).execute()
        for it in r.get("items", []):
            status = it.get("status", {})
            at = (it["snippet"].get("publishedAt") if status.get("privacyStatus") == "public"
                  else status.get("publishAt"))
            if (not at or it.get("liveStreamingDetails")
                    or seconds(it.get("contentDetails", {}).get("duration")) <= SHORT_MAX_S):
                continue
            out.append({"id": it["id"], "title": it["snippet"]["title"], "public_at": at})
    return out


def for_new_upload(auth, title: str, description: str, public_by: str) -> str:
    """The description with its Watch next line, or the description as it was. Never raises:
    it runs right before the upload."""
    try:
        from googleapiclient.discovery import build
        creds = auth()
        if not creds:
            return description
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        hit = pick(title, channel_longs(yt), public_by)
        if not hit:
            return description
        print(f"  ⏭️ Watch next: {hit['id']} ({hit['title'][:60]})")
        return add_line(description, hit["id"])
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ no Watch next link ({type(e).__name__}: {str(e)[:120]})")
        return description
