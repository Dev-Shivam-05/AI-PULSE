"""v3-L.7 core: keep one public broadcast waiting on the Radar Live stream key.

Why this exists (2026-11-24): a session pushed to the stream key reaches viewers only while
a broadcast is bound to that key. The morning session went out on the reused 10-05 broadcast,
auto-stop ended it, and the afternoon session streamed into the ingest for hours with
`@tooldojo/live` never going live — a new broadcast needs Studio's "Go live" (a human) or
`liveBroadcasts.insert` + `bind`. This module is the second route, run from CI where the
OAuth token lives.

    python -m factverse.live_broadcast        # ensure one upcoming/live broadcast (idempotent)

What it does on each run:
  1. Finds the stream the laptop pushes to (it cannot read the key: that lives only in the
     laptop's .env). Preference: the one stream whose data is arriving right now, then the
     stream bound to the newest broadcast, then the only stream.
  2. If a broadcast that is upcoming or live is already bound to it, does nothing.
  3. Otherwise inserts a PUBLIC broadcast with auto-start and auto-stop, and binds it. The
     next time data arrives, YouTube starts it by itself; when the session ends, auto-stop
     completes it and the next run makes a fresh one.

Unattended rules: never raises out of main() (the workflow stays green), the API client is
imported inside the function that uses it (CI's test job does not install it), and the
kill switch is `live_broadcast` in config.json.
"""
from __future__ import annotations

import datetime as dt
import pickle

from factverse import config as fv

# v3-L.7d (owner via the Director, 2026-12-01): the broadcast must rank for the searches
# "AI tools live", "new AI tools today", "AI news live" and a Hindi phrase. The old title
# ("ToolDojo Radar LIVE | AI Tools & Models | {date}", v3-L.7 row) matched none of them.
# The {date} stays: it is the IST day and keeps every session's broadcast distinct.
TITLE = "🔴 AI Tools LIVE: New AI Tools Today & AI News Live | ToolDojo Radar | {date}"
# Paragraph 3 is the v3-L.2 spec section 3 disclosure, verbatim; it must stay. The Hindi
# line says the narration is English, so the Hindi phrase never misdescribes the stream.
# The first three hashtags are the ones YouTube shows above the title.
DESCRIPTION = (
    "🔴 AI tools LIVE: new AI tools today, every few minutes. Trending GitHub repos and "
    "Hugging Face models and Spaces, ranked live with their stars, likes and what each tool "
    "does. AI news live, without the hype.\n\n"
    "नए AI टूल्स लाइव: आज GitHub और Hugging Face पर ट्रेंड कर रहे AI टूल्स, हर कुछ मिनट में "
    "(narration in English).\n\n"
    "An automated live board of AI tools trending right now. Data refreshes every "
    "15 minutes from the GitHub and Hugging Face public APIs; the narration is an "
    "AI voice. Nobody is watching chat during the stream; comments are read "
    "afterwards.\n\n"
    "Subscribe for new AI tools every day: https://www.youtube.com/@tooldojo?sub_confirmation=1\n\n"
    "#AItools #AInews #live")
# liveBroadcasts.insert has no tags field: they are set with videos.update right after the
# bind. 28 = Science & Technology, the category the long-forms use (factverse_engine.py).
TAGS = ["ai tools live", "new ai tools today", "ai news live", "ai tools", "new ai tools",
        "ai news today", "trending ai tools", "ai live stream", "github trending",
        "hugging face", "open source ai", "ai models", "ai tools hindi", "नए AI टूल्स",
        "AI टूल्स लाइव", "tooldojo"]
CATEGORY_ID = "28"
WAITING = ("created", "ready", "testing", "testStarting", "liveStarting", "live")


def enabled() -> bool:
    return fv.flag("live_broadcast", False)


def _youtube():
    """The Data API client from the CI token, or raise (caught by main)."""
    from googleapiclient.discovery import build  # noqa: PLC0415 — not in the test job
    with open(fv.BASE / "youtube_token.pickle", "rb") as f:
        creds = pickle.load(f)
    if creds and creds.expired and creds.refresh_token:
        from google.auth.transport.requests import Request  # noqa: PLC0415
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


# ------------------------------------------------------------------ pure decisions
def _items(resp) -> list:
    items = (resp or {}).get("items") if isinstance(resp, dict) else None
    return [i for i in (items or []) if isinstance(i, dict)]


def _when(b: dict) -> str:
    sn = b.get("snippet") if isinstance(b.get("snippet"), dict) else {}
    return str(sn.get("actualStartTime") or sn.get("scheduledStartTime")
               or sn.get("publishedAt") or "")


def pick_stream(streams: list, broadcasts: list) -> str:
    """The id of the stream the laptop uses, or "" when it cannot be told apart."""
    ids = [str(s.get("id") or "") for s in streams if s.get("id")]
    active = [str(s.get("id")) for s in streams if s.get("id")
              and ((s.get("status") or {}).get("streamStatus") == "active")]
    if len(active) == 1:
        return active[0]
    for b in sorted(broadcasts, key=_when, reverse=True):
        bound = str(((b.get("contentDetails") or {}).get("boundStreamId")) or "")
        if bound and bound in ids:
            return bound
    return ids[0] if len(ids) == 1 else ""


def waiting_broadcast(broadcasts: list, stream_id: str) -> str:
    """The id of an upcoming or live broadcast already bound to stream_id, or ""."""
    for b in broadcasts:
        status = str(((b.get("status") or {}).get("lifeCycleStatus")) or "")
        bound = str(((b.get("contentDetails") or {}).get("boundStreamId")) or "")
        if bound == stream_id and status in WAITING:
            return str(b.get("id") or "")
    return ""


def broadcast_body(now: dt.datetime) -> dict:
    """The insert body. The date in the title is the IST day (the show's audience day)."""
    ist = now + dt.timedelta(hours=5, minutes=30)
    start = (now + dt.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "snippet": {"title": TITLE.format(date=ist.strftime("%Y-%m-%d")),
                    "description": DESCRIPTION, "scheduledStartTime": start},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        # v3-L.2 section 3: auto-start, auto-stop, DVR on
        "contentDetails": {"enableAutoStart": True, "enableAutoStop": True,
                           "enableDvr": True},
    }


def video_body(bid: str, broadcast: dict) -> dict:
    """The videos.update body that adds the tags and category to a new broadcast. A snippet
    update REPLACES the whole snippet, so title and description are sent again unchanged."""
    sn = broadcast.get("snippet") or {}
    return {"id": bid, "snippet": {"title": sn.get("title", ""),
                                   "description": sn.get("description", ""),
                                   "tags": list(TAGS), "categoryId": CATEGORY_ID}}


# ------------------------------------------------------------------ API
def _broadcasts(yt, status: str) -> list:
    return _items(yt.liveBroadcasts().list(
        part="id,snippet,status,contentDetails", broadcastStatus=status,
        broadcastType="all", maxResults=50).execute())


def ensure(yt, now: dt.datetime) -> tuple:
    """(action, broadcast_id, stream_id); action is exists | created | no_stream."""
    streams = _items(yt.liveStreams().list(part="id,status", mine=True, maxResults=50).execute())
    open_ = _broadcasts(yt, "upcoming") + _broadcasts(yt, "active")
    recent = _broadcasts(yt, "all")
    stream_id = pick_stream(streams, open_ + recent)
    if not stream_id:
        return "no_stream", "", ""
    have = waiting_broadcast(open_, stream_id)
    if have:
        return "exists", have, stream_id
    body = broadcast_body(now)
    made = yt.liveBroadcasts().insert(part="snippet,status,contentDetails",
                                      body=body).execute()
    bid = str((made or {}).get("id") or "")
    if not bid:
        return "no_stream", "", stream_id
    yt.liveBroadcasts().bind(part="id,contentDetails", id=bid, streamId=stream_id).execute()
    # the bind is what puts the stream on air; tags are search polish, so their failure must
    # not turn a created broadcast into a "skipped" line
    try:
        yt.videos().update(part="snippet", body=video_body(bid, body)).execute()
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ live broadcast tags not set: {type(e).__name__}: {str(e)[:120]}")
    return "created", bid, stream_id


def main(argv=None) -> int:
    try:
        if not enabled():
            print("  📡 live broadcast: off (live_broadcast)")
            return 0
        action, bid, sid = ensure(_youtube(), dt.datetime.utcnow())
        if action == "no_stream":
            print("  ⚠️ live broadcast: no stream key could be identified; nothing created")
        else:
            print(f"  📡 live broadcast {action}: https://www.youtube.com/watch?v={bid} "
                  f"(stream {sid[:6]}…)")
    except Exception as e:  # noqa: BLE001 — never fail the workflow this lives in
        print(f"  ⚠️ live broadcast skipped: {type(e).__name__}: {str(e)[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
