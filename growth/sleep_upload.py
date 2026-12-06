"""A2b: upload a finished sleep edition to its clone channel as PRIVATE (never scheduled).

    py -3 growth/sleep_upload.py --clones E:/House/E/YOUTUBE/AI-PULSE-clones \
        --plan growth/sleep/silk_road.json --work C:/a2work/silk_road [--check-only]

Uses ONLY the channel's existing token (channels/<id>/youtube_token.pickle in the clones
worktree): no browser, no login. Guards, in order, each before any upload slot is spent:
- the token must belong to the channel the plan names (`channel_id`);
- a video over 15 minutes needs `longUploadsStatus == "allowed"`; "eligible" means the owner
  has not verified the channel by phone yet and YouTube would reject the file for length;
- `upload.json` in --work must not already hold a video id (a rerun never uploads twice).
Exit codes: 0 uploaded (or check passed), 2 blocked by a guard, 1 API error.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

LONG_S = 15 * 60


def upload_body(meta: dict) -> dict:
    """videos.insert body. PURE. Private, not scheduled; altered/synthetic content declared
    (the narration is an AI voice), not made for kids."""
    return {
        "snippet": {"title": meta["title"][:100], "description": meta["description"],
                    "tags": meta.get("tags", []), "categoryId": meta.get("category", "27"),
                    "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": bool(meta.get("synthetic", True))},
    }


def guard(channel: dict, want_id: str, duration_s: float) -> str | None:
    """None when the upload may go ahead, else the reason it may not. PURE."""
    if channel.get("id") != want_id:
        return f"token belongs to {channel.get('id')}, plan names {want_id}"
    if duration_s > LONG_S and channel.get("status", {}).get("longUploadsStatus") != "allowed":
        return ("longUploadsStatus is " + str(channel.get("status", {}).get("longUploadsStatus"))
                + ": videos over 15 minutes need the channel verified by phone (youtube.com/verify)")
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clones", required=True, type=Path)
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args(argv)
    plan = json.loads(a.plan.read_text(encoding="utf-8"))
    meta = json.loads((a.work / "meta.json").read_text(encoding="utf-8"))
    video = a.work / f"{plan['slug']}.mp4"
    rec_p = a.work / "upload.json"
    rec = json.loads(rec_p.read_text(encoding="utf-8")) if rec_p.exists() else {}
    if rec.get("video_id"):
        print(f"already uploaded: {rec['video_id']} - not uploading again")
        return 2

    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    tok = a.clones / "channels" / plan["channel"] / "youtube_token.pickle"
    with open(tok, "rb") as f:
        creds = pickle.load(f)
    if not creds.valid:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    items = yt.channels().list(part="snippet,status", mine=True).execute().get("items", [])
    channel = items[0] if items else {}
    import subprocess
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                "default=nw=1:nk=1", str(video)], capture_output=True, text=True).stdout)
    why = guard(channel, plan["channel_id"], dur)
    print(f"channel {channel.get('id')} {channel.get('snippet', {}).get('title')} "
          f"longUploadsStatus={channel.get('status', {}).get('longUploadsStatus')} video={dur / 60:.1f} min")
    if why:
        rec.update({"status": "blocked", "reason": why, "checked": time.strftime("%Y-%m-%d %H:%M:%S")})
        rec_p.write_text(json.dumps(rec, indent=2), encoding="utf-8")
        print("BLOCKED:", why)
        return 2
    if a.check_only:
        print("check passed")
        return 0

    req = yt.videos().insert(part="snippet,status", body=upload_body(meta),
                             media_body=MediaFileUpload(str(video), mimetype="video/mp4",
                                                        resumable=True, chunksize=8 * 1024 * 1024))
    resp, last = None, 0
    while resp is None:
        try:
            st, resp = req.next_chunk()
            if st and int(st.progress() * 100) >= last + 10:
                last = int(st.progress() * 100)
                print(f"{last}%", flush=True)
        except Exception as exc:  # noqa: BLE001 - network blips resume the same session
            text = str(exc)
            if any(k in text for k in ("uploadLimitExceeded", "quotaExceeded", "invalid_grant", "403", "401")):
                rec.update({"status": "refused", "reason": text[:400]})
                rec_p.write_text(json.dumps(rec, indent=2), encoding="utf-8")
                print("REFUSED:", text[:400])
                return 1
            print("retry:", text[:200], flush=True)
            time.sleep(10)
    vid = resp["id"]
    # record the id the moment it exists: a rerun must never upload a second copy
    rec.update({"status": "uploaded", "video_id": vid, "uploaded": time.strftime("%Y-%m-%d %H:%M:%S"),
                "studio": f"https://studio.youtube.com/video/{vid}/edit"})
    rec_p.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("uploaded", vid)
    thumb = a.work / "thumb.jpg"
    if thumb.exists():
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb), mimetype="image/jpeg")).execute()
            rec["thumbnail"] = "set"
        except Exception as exc:  # noqa: BLE001 - custom thumbnails need a verified channel
            rec["thumbnail"] = f"not set: {str(exc)[:200]}"
    for _ in range(5):            # videos.list lags the insert by seconds
        got = yt.videos().list(part="status,contentDetails", id=vid).execute().get("items", [])
        if got:
            rec["readback"] = {"privacy": got[0]["status"]["privacyStatus"],
                               "upload": got[0]["status"]["uploadStatus"],
                               "synthetic": got[0]["status"].get("containsSyntheticMedia"),
                               "publishAt": got[0]["status"].get("publishAt")}
            break
        time.sleep(5)
    rec_p.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print(json.dumps(rec, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
