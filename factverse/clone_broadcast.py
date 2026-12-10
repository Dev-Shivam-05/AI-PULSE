"""v3-CL.5: the YouTube side of a clone's live session (spec docs/spec/v3-CL.5-clone-schedule-live.md).

The lessons carried over from Radar Live:
  - a session reaches viewers only while a broadcast is BOUND to the stream key, so the broadcast
    is created and bound by the API, not left to whatever Studio had lying around;
  - auto-stop is OFF, so a restarted encoder resumes the same public broadcast; the runner ends
    it itself with a transition to "complete" (which is also what creates the archive);
  - "the encoder is running" is not "viewers can see it": liveness is read from the public page.

The API client is injected, so tests pass a fake and never reach the network. Nothing here prints
a stream key.
"""
from __future__ import annotations

import datetime as dt
import re

from factverse import live_broadcast as lb

PRIVACY = ("public", "unlisted", "private")
STREAM_TITLE = "{name} live encoder"


def not_enabled(exc: Exception) -> bool:
    """YouTube will not let this channel stream: never enabled (phone verification + up to 24 h),
    or "livePermissionBlocked" (Starward's answer on 2026-12-10, a day after enabling)."""
    return any(m in str(exc) for m in ("not enabled for live streaming", "liveStreamingNotEnabled",
                                       "blocked from live streaming", "livePermissionBlocked"))


def stream_body(name: str) -> dict:
    return {"snippet": {"title": STREAM_TITLE.format(name=name)},
            "cdn": {"frameRate": "30fps", "ingestionType": "rtmp", "resolution": "1080p"},
            "contentDetails": {"isReusable": True}}


def broadcast_body(title: str, description: str, privacy: str, now: dt.datetime) -> dict:
    if privacy not in PRIVACY:
        raise ValueError(f"privacy must be one of {PRIVACY}")
    start = (now + dt.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"snippet": {"title": re.sub(r"[<>]", "", title)[:100],
                        "description": re.sub(r"[<>]", "", description)[:4900],
                        "scheduledStartTime": start},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
            "contentDetails": {"enableAutoStart": True, "enableAutoStop": False,
                               "enableDvr": True}}


def ensure_stream(yt, name: str) -> tuple[str, str]:
    """(stream id, ingest URL with key) of this channel's reusable encoder stream."""
    want = STREAM_TITLE.format(name=name)
    items = lb._items(yt.liveStreams().list(part="id,snippet,cdn", mine=True, maxResults=50).execute())
    mine = next((s for s in items if (s.get("snippet") or {}).get("title") == want), None)
    if mine is None:
        mine = yt.liveStreams().insert(part="snippet,cdn,contentDetails",
                                       body=stream_body(name)).execute()
    info = ((mine or {}).get("cdn") or {}).get("ingestionInfo") or {}
    url = str(info.get("rtmpsIngestionAddress") or info.get("ingestionAddress") or "")
    key = str(info.get("streamName") or "")
    if not (mine.get("id") and url.startswith("rtmp") and key):
        raise RuntimeError("YouTube returned no ingest address for the stream")
    return str(mine["id"]), f"{url}/{key}"


def open_broadcast(yt, stream_id: str, title: str, description: str, privacy: str,
                   now: dt.datetime) -> str:
    """Resume the waiting/live broadcast with this title and privacy, else create and bind one."""
    body = broadcast_body(title, description, privacy, now)
    for status in ("active", "upcoming"):
        for b in lb._broadcasts(yt, status):
            if (lb.waiting_broadcast([b], stream_id)
                    and (b.get("snippet") or {}).get("title") == body["snippet"]["title"]
                    and (b.get("status") or {}).get("privacyStatus") == privacy):
                return str(b["id"])
    made = yt.liveBroadcasts().insert(part="snippet,status,contentDetails", body=body).execute()
    bid = str((made or {}).get("id") or "")
    if not bid:
        raise RuntimeError("YouTube returned no broadcast id")
    yt.liveBroadcasts().bind(part="id,contentDetails", id=bid, streamId=stream_id).execute()
    return bid


def close_broadcast(yt, broadcast_id: str) -> str:
    """End the broadcast. Returns "complete", or "" when YouTube refused (never started)."""
    try:
        yt.liveBroadcasts().transition(broadcastStatus="complete", id=broadcast_id,
                                       part="id,status").execute()
        return "complete"
    except Exception as exc:  # noqa: BLE001 — a broadcast that never went live cannot complete
        print(f"  ⚠️ could not end the broadcast: {type(exc).__name__}: {str(exc)[:140]}")
        return ""


def watch_url(broadcast_id: str) -> str:
    return f"https://www.youtube.com/watch?v={broadcast_id}"


def page_says_live(html: str) -> bool:
    return '"isLiveNow":true' in (html or "")


def public_is_live(broadcast_id: str, get=None) -> bool | None:
    """What a logged-out viewer's page says. None = the page could not be read (not "no")."""
    try:
        if get is None:
            import requests
            get = requests.get
        r = get(watch_url(broadcast_id), timeout=30, headers={"Accept-Language": "en-US"},
                cookies={"CONSENT": "YES+1"})
        if r.status_code != 200:
            return None
        return page_says_live(r.text)
    except Exception:  # noqa: BLE001
        return None
