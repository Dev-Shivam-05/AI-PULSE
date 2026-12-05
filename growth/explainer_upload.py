"""A3: upload a finished, verified clone explainer PRIVATE with a publishAt on the channel's
own long-form slot, then read it back and record it in the clone release log.

    py growth/explainer_upload.py --clones E:/House/E/YOUTUBE/AI-PULSE-clones \
        --channel cl-space --work C:/a3work/<slug> --date 2026-12-06 [--check-only]

Uses ONLY the channel's existing token (channels/<id>/youtube_token.pickle in the clones
worktree): no browser, no login. Guards, each before any upload slot is spent:
- verified.json in --work: a person read the script against its two-source evidence and the
  contact sheet (the automatic gate has passed false claims and wrong pictures before);
- qa.json: loudness between -18 and -12 LUFS, no black segment longer than a card, at most 15 minutes unless the
  channel's longUploadsStatus is "allowed";
- the token belongs to the channel the profile names;
- the date's slot (channels/<id>.json longform_slot_utc) is not already held in
  state/<id>/release.jsonl, and is at least 30 minutes away;
- upload.json must not already hold a video id (a rerun never uploads twice).
Exit codes: 0 scheduled (or check passed), 2 blocked by a guard, 1 API refusal/error.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pickle
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explainer_a3 as ex  # noqa: E402

LONG_S = 15 * 60


def upload_body(meta: dict, publish_at: str) -> dict:
    """videos.insert body. PURE. Private + publishAt = scheduled. The AI narration is
    disclosed in the description; no realistic synthetic scene exists, so the altered-content
    flag stays off (docs/strategy/MONETIZATION-1206.md section 10)."""
    return {
        "snippet": {"title": meta["title"][:100], "description": meta["description"],
                    "tags": meta.get("tags", [])[:15], "categoryId": meta.get("category", "27"),
                    "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": "private", "publishAt": publish_at,
                   "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": bool(meta.get("synthetic", False))},
    }


def slot_for(date: str, slot_utc: str) -> str:
    """'2026-12-06' + '14:00' -> '2026-12-06T14:00:00Z'. PURE."""
    hh, mm = (slot_utc.split(":") + ["0"])[:2]
    return f"{date}T{int(hh):02d}:{int(mm):02d}:00Z"


def held_dates(rows: list[dict]) -> dict:
    """{date: video id} of long videos whose latest row says scheduled. PURE."""
    last: dict = {}
    for r in rows:
        if r.get("kind") == "long" and r.get("video_id"):
            last[r["video_id"]] = r
    return {str(r.get("publish_at", ""))[:10]: vid for vid, r in last.items()
            if r.get("action") == "scheduled" and r.get("publish_at")}


def qa_problems(qa: dict, long_ok: bool) -> list[str]:
    """Why a render may not be scheduled. PURE."""
    out = []
    try:
        lufs = float(qa.get("integrated_lufs"))
        if not -18.0 <= lufs <= -12.0:
            out.append(f"loudness {lufs} LUFS")
    except (TypeError, ValueError):
        out.append("no loudness measurement")
    # The chapter and end cards are near-black slates with one line of text, so blackdetect
    # reports them; a segment no longer than the end card is a card, anything longer is a hole.
    card_max = max(ex.CARD_S, ex.END_S) + 0.3
    holes = [s for s in qa.get("black_segments_over_1s") or []
             if float(s[1]) - float(s[0]) > card_max]
    if holes:
        out.append(f"black segments {holes}")
    dur = float(qa.get("duration_min") or 0) * 60
    if dur > LONG_S and not long_ok:
        out.append("over 15 minutes and the channel is not verified")
    if dur < 60:
        out.append("no video")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clones", required=True, type=Path)
    ap.add_argument("--channel", required=True, choices=sorted(ex.PROFILES))
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--date", required=True, help="publish date YYYY-MM-DD (channel slot time)")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--supersedes", default="", help="id of the held video this corrected render replaces")
    a = ap.parse_args(argv)
    prof = ex.PROFILES[a.channel]
    plan = json.loads((a.work / "plan.json").read_text(encoding="utf-8"))
    meta = json.loads((a.work / "meta.json").read_text(encoding="utf-8"))
    qa = json.loads((a.work / "qa.json").read_text(encoding="utf-8"))
    video = a.work / f"{plan['slug']}.mp4"
    rec_p = a.work / "upload.json"
    rec = json.loads(rec_p.read_text(encoding="utf-8")) if rec_p.exists() else {}

    def stop(why: str, code: int = 2) -> int:
        rec.update({"status": "blocked" if code == 2 else "refused", "reason": why,
                    "checked": time.strftime("%Y-%m-%d %H:%M:%S")})
        rec_p.write_text(json.dumps(rec, indent=2), encoding="utf-8")
        print("BLOCKED:" if code == 2 else "REFUSED:", why)
        return code

    if rec.get("video_id"):
        print(f"already uploaded: {rec['video_id']} - not uploading again")
        return 2
    ver = ex.load_json(a.work / "verified.json", {}) or {}
    if not ver.get("verified_by"):
        return stop("no verified.json (script + contact sheet not signed off)")
    ch_cfg = json.loads((a.clones / "channels" / f"{a.channel}.json").read_text(encoding="utf-8"))
    publish_at = slot_for(a.date, ch_cfg.get("longform_slot_utc", "16:45"))
    when = dt.datetime.strptime(publish_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    if when < dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=30):
        return stop(f"slot {publish_at} is too close or past")
    log_p = a.clones / "state" / a.channel / "release.jsonl"
    rows = [json.loads(ln) for ln in log_p.read_text(encoding="utf-8").splitlines() if ln.strip()] if log_p.exists() else []
    holder = held_dates(rows).get(a.date)
    if holder:
        return stop(f"{holder} already holds {a.date}")

    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    with open(a.clones / "channels" / a.channel / "youtube_token.pickle", "rb") as f:
        creds = pickle.load(f)
    if not creds.valid:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    items = yt.channels().list(part="snippet,status", mine=True).execute().get("items", [])
    channel = items[0] if items else {}
    if channel.get("id") != prof["channel_id"]:
        return stop(f"token belongs to {channel.get('id')}, profile names {prof['channel_id']}")
    long_ok = channel.get("status", {}).get("longUploadsStatus") == "allowed"
    probs = qa_problems(qa, long_ok)
    if probs:
        return stop("; ".join(probs))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                "default=nw=1:nk=1", str(video)], capture_output=True, text=True).stdout)
    print(f"channel {channel['snippet']['title']} long={channel['status'].get('longUploadsStatus')} "
          f"video={dur / 60:.2f} min slot={publish_at}")
    if a.check_only:
        print("check passed")
        return 0

    req = yt.videos().insert(part="snippet,status", body=upload_body(meta, publish_at),
                             media_body=MediaFileUpload(str(video), mimetype="video/mp4",
                                                        resumable=True, chunksize=8 * 1024 * 1024))
    resp, last, tries = None, 0, 0
    while resp is None:
        try:
            st, resp = req.next_chunk()
            if st and int(st.progress() * 100) >= last + 20:
                last = int(st.progress() * 100)
                print(f"{last}%", flush=True)
        except Exception as exc:  # noqa: BLE001 - network blips resume the same session
            text = str(exc)
            if any(k in text for k in ("uploadLimitExceeded", "quotaExceeded", "invalid_grant",
                                       "forbidden", "403", "401", "400")) or tries >= 6:
                return stop(text[:500], 1)
            tries += 1
            print("retry:", text[:200], flush=True)
            time.sleep(10 * tries)
    vid = resp["id"]
    # record the id the moment it exists: a rerun must never upload a second copy
    rec.update({"status": "uploaded", "video_id": vid, "uploaded": time.strftime("%Y-%m-%d %H:%M:%S"),
                "publish_at": publish_at, "channel": a.channel})
    rec_p.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("uploaded", vid)
    thumb = a.work / "thumb.jpg"
    try:
        yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb), mimetype="image/jpeg")).execute()
        rec["thumbnail"] = "set"
    except Exception as exc:  # noqa: BLE001 - custom thumbnails need a phone-verified channel
        rec["thumbnail"] = f"not set: {str(exc)[:240]}"
    got_at = ""
    for _ in range(8):            # videos.list lags the insert by seconds
        got = yt.videos().list(part="status,contentDetails", id=vid).execute().get("items", [])
        if got and got[0]["status"].get("publishAt"):
            s = got[0]["status"]
            got_at = s.get("publishAt", "")
            rec["readback"] = {"privacy": s["privacyStatus"], "upload": s["uploadStatus"],
                               "publishAt": got_at}
            break
        time.sleep(6)
    ok = got_at[:16] == publish_at[:16]
    row = {"at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "video_id": vid,
           "kind": "long", "publish_at": publish_at, "action": "scheduled" if ok else "unconfirmed",
           "detail": f"read back {got_at or 'no publish time'}", "source": "growth A3 explainer",
           "verified_by": ver.get("verified_by"), "evidence": f"growth/explainers/{plan['slug']}.json"}
    with open(log_p, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        if ok and a.supersedes:   # the held original stays private; this row says why
            f.write(json.dumps({"at": row["at"], "video_id": a.supersedes, "kind": "long",
                                "action": "kept_private", "source": "growth A3 explainer",
                                "reasons": [f"superseded by corrected re-render {vid}"]}) + "\n")
    rec["release_row"] = row
    rec_p.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print(json.dumps(rec, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
