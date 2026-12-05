"""CI-only: swap the SCHEDULED ToolDojo Shorts for their re-timed (pace 0.98) files.

Runs in .github/workflows/pace_replace.yml (the ToolDojo OAuth token exists only in Actions
secrets). Reads promo/pace/plan.json ({"shorts": [{"file", "old_id"}]}), writes
promo/pace/result.json with the API's own read-back as proof.

YouTube cannot replace a video's file, so for each Short: upload the new file PRIVATE ->
give it the old video's publish time (read back) -> only then take the old one off the
schedule (read back). Title, description, tags and translations are copied from the old
video. The old video is never deleted: it stays private.

The schedule cannot be lost: every failure before the last step leaves the old video
scheduled. Nothing can publish twice: if the old one cannot be unscheduled, the new one is.
A video already public, no longer scheduled, or publishing within 45 minutes is left alone.
Idempotent: a done item is skipped, and an uploaded file is never uploaded again.
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MIN_LEAD_S = 45 * 60
KEEP = ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
WAIT_S, TRIES, PROCESS_TRIES = 5, 4, 36


def lead_seconds(publish_at: str, now: datetime) -> float:
    return (datetime.fromisoformat(publish_at.replace("Z", "+00:00")) - now).total_seconds()


def status_body(video_id: str, old: dict, publish_at: str | None) -> dict:
    """PURE. update replaces the whole status part, so the values already set are sent back.
    Private + publishAt = scheduled; private alone = off the schedule."""
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": False}
    for k in ("license", "embeddable", "publicStatsViewable"):
        if k in old:
            status[k] = old[k]
    if publish_at:
        status["publishAt"] = publish_at
    return {"id": video_id, "status": status}


def insert_body(old: dict) -> tuple[dict, str]:
    """PURE. The new video's metadata, copied from the old one; no publishAt yet."""
    sn = {k: old["snippet"][k] for k in KEEP if k in old["snippet"]}
    body = {"snippet": sn, "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False}}
    parts = "snippet,status"
    if old.get("localizations") and sn.get("defaultLanguage"):
        body["localizations"] = old["localizations"]
        parts += ",localizations"
    return body, parts


def read(yt, video_id: str) -> dict | None:
    items = yt.videos().list(part="snippet,status,localizations", id=video_id).execute()
    return (items.get("items") or [None])[0]


def set_publish_at(yt, video_id: str, publish_at: str | None, sleep=time.sleep) -> bool:
    """True only when the video READS BACK with that publish time (None = no publish time)."""
    try:
        now = read(yt, video_id)
        if not now or now["status"].get("privacyStatus") != "private":
            return False
        yt.videos().update(part="status",
                           body=status_body(video_id, now["status"], publish_at)).execute()
        for _ in range(TRIES):
            sleep(WAIT_S)
            got = str(read(yt, video_id)["status"].get("publishAt") or "")
            if got[:16] == (publish_at or "")[:16]:
                return True
    except Exception as e:  # noqa: BLE001 — the caller undoes the half step
        print(f"  status update failed for {video_id}: {type(e).__name__}: {str(e)[:200]}")
    return False


def swap_one(yt, item: dict, row: dict, upload, save, now: datetime, sleep=time.sleep) -> str:
    """One Short. `row` is its record in result.json; `upload(path, body, parts) -> id`.
    Returns the state written to row["state"]."""
    def done(state: str, **extra) -> str:
        row.update(state=state, **extra)
        save()
        return state

    if row.get("state") == "swapped":
        return "swapped"
    old_id = item["old_id"]
    old = read(yt, old_id)
    st = (old or {}).get("status") or {}
    if not old or st.get("privacyStatus") != "private" or not st.get("publishAt"):
        return done("left_alone", why=f"old video is not scheduled (privacy={st.get('privacyStatus')})")
    at = st["publishAt"]
    if lead_seconds(at, now) < MIN_LEAD_S:
        return done("left_alone", why=f"publishes at {at}, too close")
    row["publish_at"] = at
    if not row.get("new_id"):
        try:
            body, parts = insert_body(old)
            row["new_id"] = upload(item["file"], body, parts)
        except Exception as e:  # noqa: BLE001 — the old video stays scheduled
            return done("upload_failed", why=f"{type(e).__name__}: {str(e)[:300]}")
        save()                                  # before scheduling: never upload twice
    new_id = row["new_id"]
    state = None
    for _ in range(PROCESS_TRIES):
        got = read(yt, new_id)
        state = got["status"].get("uploadStatus") if got else None
        if state in ("processed", "rejected", "failed", "deleted"):
            break
        sleep(WAIT_S * 2)
    if state not in ("processed", "uploaded"):
        return done("new_unusable", why=f"uploadStatus={state}; old stays scheduled")
    if not set_publish_at(yt, new_id, at, sleep):
        set_publish_at(yt, new_id, None, sleep)
        return done("not_scheduled", why="new video did not take the slot; old stays scheduled")
    if not set_publish_at(yt, old_id, None, sleep):
        undone = set_publish_at(yt, new_id, None, sleep)
        return done("old_still_scheduled" if undone else "BOTH_SCHEDULED_CHECK_STUDIO",
                    why="could not unschedule the old video")
    row.pop("why", None)
    return done("swapped", old_id=old_id)


def main() -> int:
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    plan_p = Path(sys.argv[1])
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    res_p = plan_p.with_name("result.json")
    res = json.loads(res_p.read_text(encoding="utf-8")) if res_p.exists() else {}
    res.setdefault("shorts", {})
    with open(BASE / "youtube_token.pickle", "rb") as f:
        creds = pickle.load(f)
    if not creds.valid and creds.refresh_token:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds)

    def save():
        res_p.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")

    def upload(path, body, parts):
        media = MediaFileUpload(str(BASE / path), mimetype="video/mp4", resumable=True,
                                chunksize=5 * 1024 * 1024)
        req = yt.videos().insert(part=parts, body=body, media_body=media)
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
        return resp["id"]

    states = []
    for item in plan["shorts"]:
        row = res["shorts"].setdefault(item["file"], {})
        try:
            state = swap_one(yt, item, row, upload, save, datetime.now(timezone.utc))
        except Exception as e:  # noqa: BLE001 — one Short must not stop the rest
            state = "error"
            row.update(state=state, why=f"{type(e).__name__}: {str(e)[:300]}")
            save()
        print(item["old_id"], "->", row.get("new_id", "-"), state, row.get("why", ""))
        states.append(state)
    ids = [i["old_id"] for i in plan["shorts"]] + [r["new_id"] for r in res["shorts"].values()
                                                   if r.get("new_id")]
    try:
        got = yt.videos().list(part="status", id=",".join(ids)).execute()
        res["proof"] = [{"id": i["id"], "privacy": i["status"].get("privacyStatus"),
                         "publishAt": i["status"].get("publishAt")} for i in got.get("items", [])]
        for p in res["proof"]:
            print("proof", p)
    except Exception as e:  # noqa: BLE001
        print("read-back failed:", type(e).__name__)
    res["checked_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    save()
    return 0 if all(s in ("swapped", "left_alone") for s in states) else 1


if __name__ == "__main__":
    sys.exit(main())
