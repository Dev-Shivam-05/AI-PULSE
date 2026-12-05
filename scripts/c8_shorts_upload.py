"""growth C8 (2026-12-05): CI-only uploader for ToolDojo Shorts cut from its top long videos.

Runs in .github/workflows/c8_shorts_upload.yml (the ToolDojo OAuth token exists only in
Actions secrets; this PC has no token and no Studio login). Reads promo/c8/plan.json and
writes promo/c8/result.json with the API's own read-back as proof.

Every Short is uploaded PRIVATE with publishAt (YouTube holds the release). A slot that has
already passed when the run happens (the branch was pushed late) moves the WHOLE plan by the
same number of days, so the order and the 2-3 h stagger are kept.
Translated title + first paragraph come from factverse/localize.py (config
upload_languages: hi ur id vi ru), the same seam yt_upload uses; fail-soft (None = English
only). Idempotent: a file already in result.json with an id is never uploaded again.

plan.json: {"shorts": [{"file", "title", "description", "tags", "publish_at"}]}
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
LEAD_MIN = 30


def _t(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def shift_days(slots: list, now: datetime) -> int:
    """PURE. Whole days to add to EVERY slot so the earliest is >= now + LEAD_MIN. One shift
    for the whole plan keeps the order and the 2-3 h stagger (a per-slot shift could stack
    two Shorts on one time)."""
    first = min(_t(s) for s in slots)
    days = 0
    while first + timedelta(days=days) < now + timedelta(minutes=LEAD_MIN):
        days += 1
    return days


def slot(publish_at: str, days: int) -> str:
    return (_t(publish_at) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def creds():
    from google.auth.transport.requests import Request
    with open(BASE / "youtube_token.pickle", "rb") as f:
        c = pickle.load(f)
    if not c.valid and c.refresh_token:
        c.refresh(Request())
    return c


def body(s: dict, at: str) -> tuple[dict, str]:
    b = {"snippet": {"title": s["title"][:100], "description": s["description"][:4900],
                     "tags": s.get("tags", []), "categoryId": "28",
                     "defaultLanguage": "en", "defaultAudioLanguage": "en"},
         "status": {"privacyStatus": "private", "publishAt": at,
                    "selfDeclaredMadeForKids": False}}
    parts = "snippet,status"
    try:
        from factverse import localize
        locs = localize.localizations(b["snippet"]["title"], b["snippet"]["description"])
    except Exception as e:  # noqa: BLE001 - a Short must never fail over a translation
        print("localize failed:", type(e).__name__)
        locs = None
    if locs:
        b["localizations"] = locs
        parts += ",localizations"
    return b, parts


def main():
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    plan_p = Path(sys.argv[1])
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    res_p = plan_p.with_name("result.json")
    res = json.loads(res_p.read_text(encoding="utf-8")) if res_p.exists() else {}
    res.setdefault("shorts", {})
    yt = build("youtube", "v3", credentials=creds())
    todo = [s for s in plan["shorts"] if not res["shorts"].get(s["file"], {}).get("id")]
    days = shift_days([s["publish_at"] for s in todo], datetime.now(timezone.utc)) if todo else 0
    if days:
        print(f"the plan's first slot has passed: every slot moves {days} day(s) later")
    for s in todo:
        key = s["file"]
        at = slot(s["publish_at"], days)
        try:
            b, parts = body(s, at)
            media = MediaFileUpload(str(BASE / key), mimetype="video/mp4", resumable=True,
                                    chunksize=5 * 1024 * 1024)
            req = yt.videos().insert(part=parts, body=b, media_body=media)
            resp = None
            while resp is None:
                _, resp = req.next_chunk()
            res["shorts"][key] = {"id": resp["id"], "publish_at": at,
                                  "url": f"https://www.youtube.com/shorts/{resp['id']}",
                                  "languages": sorted(b.get("localizations", {}))}
            print("uploaded", key, resp["id"], at)
        except Exception as e:  # noqa: BLE001
            res["shorts"][key] = {"error": f"{type(e).__name__}: {str(e)[:400]}"}
            print("upload failed", key, str(e)[:300])
        res_p.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    ids = [v["id"] for v in res["shorts"].values() if v.get("id")]
    if ids:
        time.sleep(10)   # videos.list lags insert by seconds
        got = yt.videos().list(part="status,snippet,localizations", id=",".join(ids)).execute()
        res["proof"] = [{"id": i["id"], "title": i["snippet"]["title"],
                         "privacy": i["status"].get("privacyStatus"),
                         "publishAt": i["status"].get("publishAt"),
                         "languages": sorted((i.get("localizations") or {}).keys())}
                        for i in got.get("items", [])]
        for p in res["proof"]:
            print("proof", p)
    res["checked_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    res_p.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
