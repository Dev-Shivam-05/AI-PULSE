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
  3. Otherwise inserts a PUBLIC broadcast with auto-start (auto-stop OFF since 2026-11-30), and binds it. The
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

# growth-C6 (owner brief 2026-12-05, docs/growth/DIAGNOSIS-2026-12-05.md): the old title
# ("ToolDojo Radar LIVE | AI Tools & Models | date") and a description that opened with
# "An automated live board ... Nobody is watching chat" told a stranger nothing about what they
# would get and read as a bot. The title now leads with the searched phrase ("new ai tools",
# ~197K searches/month, vidIQ 2026-12-05) plus the "free / open source" hook; the AI-voice
# disclosure stays, moved to the end. OLD_TITLE_PREFIX lets refresh_meta() fix a broadcast the
# keeper created before this change, without clobbering a title a person typed in Studio.
TITLE = "New AI Tools Today: Free & Open-Source Picks Trending on GitHub + Hugging Face | {date}"
OLD_TITLE_PREFIX = "ToolDojo Radar LIVE"
DESCRIPTION = (
    "Which new AI tools are worth trying today? This live show walks through the free and "
    "open-source AI tools trending right now on GitHub and Hugging Face: what each one does, "
    "who it is for, and where to get it.\n\n"
    "Every tool we have covered, with links and install steps: "
    "https://dev-shivam-05.github.io/AI-PULSE/\n"
    "Full tutorials: https://www.youtube.com/@tooldojo/videos\n"
    "Shorts: https://www.youtube.com/@tooldojo/shorts\n\n"
    "The board updates every 15 minutes with fresh data from the public GitHub and Hugging Face "
    "APIs. Comments are read every day - tell us which tool you want explained next.\n\n"
    "Narration uses an AI voice.\n\n"
    "#AITools #OpenSource #HuggingFace")
TAGS = ["new ai tools", "ai tools", "free ai tools", "open source ai tools", "latest ai tools",
        "ai tools to try", "trending ai tools", "github trending", "hugging face",
        "ai tools today", "best free ai tools", "ai news"]
CATEGORY_ID = "28"          # Science & Technology, same as the channel's uploads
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


def title_for(ist: dt.datetime) -> str:
    """The title for an IST day: '... | Dec 5' (no year: shorter, and it is always this year)."""
    return TITLE.format(date=f"{ist.strftime('%b')} {ist.day}")


def wanted_snippet(current: dict, start_iso: str) -> dict | None:
    """PURE. The videos.update snippet for a broadcast still carrying the OLD keeper title,
    or None when it needs nothing (already new, or a person retitled it in Studio)."""
    title = str((current or {}).get("title") or "")
    if not title.startswith(OLD_TITLE_PREFIX):
        return None
    try:
        start = dt.datetime.strptime(str(start_iso)[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        start = dt.datetime.utcnow()
    ist = start + dt.timedelta(hours=5, minutes=30)
    return {"title": title_for(ist), "description": DESCRIPTION, "tags": TAGS,
            "categoryId": CATEGORY_ID, "defaultLanguage": "en", "defaultAudioLanguage": "en"}


def redated_snippet(current: dict, now: dt.datetime) -> dict | None:
    """PURE. The videos.update snippet that moves the keeper's own title to today's IST date, or
    None when it is already today's or a person retitled it in Studio. Why: auto-stop is off, so
    one broadcast stays live for days (LlioKtGeUm4 still read "Dec 6" on Dec 10). Only the title
    changes; description, tags and category are sent back as they are."""
    title = str((current or {}).get("title") or "")
    if not title.startswith(TITLE.split("{date}")[0]):
        return None
    today = title_for(now + dt.timedelta(hours=5, minutes=30))
    if title == today:
        return None
    keep = {k: current[k] for k in ("description", "tags", "defaultLanguage",
                                    "defaultAudioLanguage") if current.get(k)}
    return {**keep, "title": today, "categoryId": current.get("categoryId") or CATEGORY_ID}


def broadcast_body(now: dt.datetime) -> dict:
    """The insert body. The date in the title is the IST day (the show's audience day)."""
    ist = now + dt.timedelta(hours=5, minutes=30)
    start = (now + dt.timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "snippet": {"title": title_for(ist),
                    "description": DESCRIPTION, "scheduledStartTime": start},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        # v3-L.2 section 3 had auto-stop on. Owner 2026-11-30 ("jab tak laptop chal raha hai"):
        # OFF, because auto-stop completed the broadcast at every session restart (lag watchdog,
        # 6 h cap) and the next session had nothing to go live on until someone ran this job.
        # With it off, a reconnecting session resumes the same public broadcast.
        "contentDetails": {"enableAutoStart": True, "enableAutoStop": False,
                           "enableDvr": True},
    }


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
    made = yt.liveBroadcasts().insert(part="snippet,status,contentDetails",
                                      body=broadcast_body(now)).execute()
    bid = str((made or {}).get("id") or "")
    if not bid:
        return "no_stream", "", stream_id
    yt.liveBroadcasts().bind(part="id,contentDetails", id=bid, streamId=stream_id).execute()
    return "created", bid, stream_id


def refresh_meta(yt, bid: str, now: dt.datetime | None = None) -> bool:
    """Give a broadcast the keeper made under the old title the new title/description/tags/
    category, or move a running one's title to today's date (videos.update). True when it
    changed something. Callers catch everything."""
    items = _items(yt.videos().list(part="snippet,liveStreamingDetails", id=bid).execute())
    if not items:
        return False
    v = items[0]
    sn = v.get("snippet") if isinstance(v.get("snippet"), dict) else {}
    lsd = v.get("liveStreamingDetails") if isinstance(v.get("liveStreamingDetails"), dict) else {}
    start = lsd.get("actualStartTime") or lsd.get("scheduledStartTime") or sn.get("publishedAt") or ""
    want = wanted_snippet(sn, start) or redated_snippet(sn, now or dt.datetime.utcnow())
    if not want:
        return False
    yt.videos().update(part="snippet", body={"id": bid, "snippet": want}).execute()
    return True


def main(argv=None) -> int:
    try:
        if not enabled():
            print("  📡 live broadcast: off (live_broadcast)")
            return 0
        yt = _youtube()
        action, bid, sid = ensure(yt, dt.datetime.utcnow())
        if action == "no_stream":
            print("  ⚠️ live broadcast: no stream key could be identified; nothing created")
        else:
            print(f"  📡 live broadcast {action}: https://www.youtube.com/watch?v={bid} "
                  f"(stream {sid[:6]}…)")
            try:
                # the insert sets title + description only; tags/category need videos.update,
                # and a broadcast made before 2026-12-05 still has the old title
                if action == "created":
                    yt.videos().update(part="snippet", body={"id": bid, "snippet": {
                        "title": title_for(dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)),
                        "description": DESCRIPTION, "tags": TAGS, "categoryId": CATEGORY_ID,
                        "defaultLanguage": "en", "defaultAudioLanguage": "en"}}).execute()
                    print("  🏷️ live metadata: tags + category set")
                elif refresh_meta(yt, bid):
                    print("  🏷️ live metadata: title refreshed")
            except Exception as e:  # noqa: BLE001 — metadata is cosmetic; never fail the run
                print(f"  ⚠️ live metadata skipped: {type(e).__name__}")
    except Exception as e:  # noqa: BLE001 — never fail the workflow this lives in
        print(f"  ⚠️ live broadcast skipped: {type(e).__name__}: {str(e)[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
