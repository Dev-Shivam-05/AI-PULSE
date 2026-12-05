"""Swap a SCHEDULED, not yet public clone Short for its re-timed (pace 0.98) file.

    py -3 scripts/pace_swap_clone.py <channel> <old_id> <new_file> [--dry-run]

YouTube cannot replace a video's file, so: upload the new file private -> give it the old
video's publish time (read back) -> only then take the old one off the schedule (read back).
The old video is never deleted: it stays private. Title, description, tags and translations
are copied from the old video, so nothing is rewritten.

The schedule cannot be lost: any failure before the last step leaves the old video
scheduled. It cannot publish twice: if the old one cannot be unscheduled, the new one is.
Idempotent through state/<channel>/pace_swap.json (an old id is uploaded once). A refused
upload (uploadLimitExceeded) is per day - run the same command another day.
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import clone_release as crs  # noqa: E402  (scripts/clone_release.py: enter_channel, client)

MIN_LEAD_S = 45 * 60          # upload + processing must finish well before the slot
KEEP = ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
WHY = "Shorts pace 0.98 (owner 2026-12-05)"


def lead_seconds(publish_at: str, now: datetime) -> float:
    at = datetime.fromisoformat(publish_at.replace("Z", "+00:00"))
    return (at - now).total_seconds()


def main() -> int:
    channel, old_id, new_file = sys.argv[1], sys.argv[2], Path(sys.argv[3]).resolve()
    dry = "--dry-run" in sys.argv
    crs.enter_channel(channel)
    yt = crs.client()
    from factverse import clone_release as cr
    from factverse import config as fv
    from googleapiclient.http import MediaFileUpload

    items = yt.videos().list(part="snippet,status,localizations", id=old_id).execute()["items"]
    old = items[0]
    st = old["status"]
    res_p = fv.BASE / "state" / channel / "pace_swap.json"
    res = json.loads(res_p.read_text(encoding="utf-8")) if res_p.exists() else {}
    row = res.get(old_id, {})
    at = row.get("publish_at") or st.get("publishAt")
    if st.get("privacyStatus") != "private" or not st.get("publishAt"):
        print(f"{old_id}: not scheduled any more (privacy={st.get('privacyStatus')}); nothing to do")
        return 1
    lead = lead_seconds(at, datetime.now(timezone.utc))
    if lead < MIN_LEAD_S:
        print(f"{old_id}: publishes in {lead / 60:.0f} min; too close, left as it is")
        return 1
    if not new_file.exists():
        print(f"missing file {new_file}")
        return 2
    sn = {k: old["snippet"][k] for k in KEEP if k in old["snippet"]}
    print(f"{old_id} '{sn['title']}' slot {at} (in {lead / 3600:.1f} h) -> {new_file.name}")
    if dry:
        return 0

    def save():
        res[old_id] = row
        res_p.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")

    if not row.get("new_id"):
        body = {"snippet": sn,
                "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False}}
        parts = "snippet,status"
        if old.get("localizations") and sn.get("defaultLanguage"):
            body["localizations"] = old["localizations"]
            parts += ",localizations"
        try:
            media = MediaFileUpload(str(new_file), mimetype="video/mp4", resumable=True,
                                    chunksize=5 * 1024 * 1024)
            req = yt.videos().insert(part=parts, body=body, media_body=media)
            resp = None
            while resp is None:
                _, resp = req.next_chunk()
        except Exception as e:  # noqa: BLE001 — the old video stays scheduled
            row.update(publish_at=at, error=f"{type(e).__name__}: {str(e)[:300]}")
            save()
            print(f"upload refused; {old_id} stays scheduled. {row['error'][:200]}")
            return 1
        row = {"new_id": resp["id"], "publish_at": at, "file": str(new_file), "channel": channel}
        save()                                          # before scheduling: never upload twice
    new_id = row["new_id"]
    for _ in range(30):                                 # a rejected upload must not replace a good one
        got = yt.videos().list(part="status", id=new_id).execute().get("items") or []
        state = got[0]["status"].get("uploadStatus") if got else None
        if state in ("processed", "rejected", "failed", "deleted"):
            break
        time.sleep(10)
    print(f"  new {new_id}: uploadStatus={state}")
    if state not in ("processed", "uploaded"):
        print(f"  new upload is not usable; {old_id} stays scheduled")
        return 1

    new_row = cr._schedule(yt, new_id, "short", at, [], False,
                           extra={"replaces": old_id, "why": WHY})
    if new_row["action"] != "scheduled":
        ok, detail = cr.set_publish_at(yt, new_id, None)
        print(f"  new video not scheduled ({detail}); {old_id} stays scheduled")
        return 1
    ok, detail = cr.set_publish_at(yt, old_id, None)
    cr.write_log({"video_id": old_id, "kind": "short", "detail": detail,
                  "action": "cancelled" if ok else "cancel_failed", "replaced_by": new_id})
    if not ok:
        ok2, detail2 = cr.set_publish_at(yt, new_id, None)     # never two public copies
        cr.write_log({"video_id": new_id, "kind": "short", "detail": detail2,
                      "action": "cancelled" if ok2 else "cancel_failed"})
        print(f"  old NOT unscheduled ({detail}); new one unscheduled again: {ok2} ({detail2})")
        return 1
    proof = yt.videos().list(part="status,localizations", id=f"{old_id},{new_id}").execute()["items"]
    row["proof"] = [{"id": i["id"], "privacy": i["status"].get("privacyStatus"),
                     "publishAt": i["status"].get("publishAt"),
                     "languages": sorted((i.get("localizations") or {}).keys())} for i in proof]
    row.pop("error", None)
    save()
    for p in row["proof"]:
        print("  proof", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
