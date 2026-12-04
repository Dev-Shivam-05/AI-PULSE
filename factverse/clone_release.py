"""v3-CL.6: the ONLY place a clone video is made public (spec docs/spec/v3-CL.6-release-gate.md).

The pipeline always uploads a clone PRIVATE. This module reads the run's gate record, looks at
the finished files, and gives a publish time only to what passed:

  facts    every spoken sentence checked, title and thumbnail supported, router not on hold
  pictures sampled frames on topic, no cut-off text

Anything else stays private and the reasons are written to state/<channel>/release.jsonl.
"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path

from factverse import clone_gate
from factverse import config as fv
from factverse import scheduling

# Director 2026-12-05: the first cl-space dry uploads are never published
NEVER = frozenset({"R_t92-TSs-g", "s5QwjbATUKY"})
# videos.list lags videos.update by seconds (first release, 2026-12-05: nothing read back,
# the publish time was there a minute later)
READBACK_TRIES, READBACK_WAIT_S = 8, 5
HOLDS_DAY = ("scheduled", "unconfirmed")


def log_path() -> Path:
    return fv.STATE / "release.jsonl"


def read_log(path: Path | None = None) -> list[dict]:
    try:
        lines = (path or log_path()).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def write_log(row: dict, path: Path | None = None) -> None:
    p = path or log_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    row = {"at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **row}
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def scheduled_long(rows: list[dict], day: str) -> str | None:
    """The long video that already holds this publish day (last word per video wins, so a
    cancelled one no longer counts). One long per channel per day."""
    state: dict = {}
    for r in rows:
        if r.get("kind") == "long" and r.get("video_id"):
            if r.get("action") in HOLDS_DAY:
                state[r["video_id"]] = str(r.get("publish_at") or "")[:10]
            elif r.get("action") == "cancelled":
                state.pop(r["video_id"], None)
    return next((v for v, d in state.items() if d == day), None)


def long_reasons(record: dict, qa: dict | None) -> list[str]:
    """Why the long video stays private; [] = it may be published. PURE."""
    claims = record.get("claims") or {}
    out = []
    if record.get("long", {}).get("id") in NEVER:
        out.append("on the never-publish list")
    if not claims.get("verified"):
        out.append(f"fact check did not finish: {claims.get('why') or 'no report'}")
    if claims.get("unsupported_packaging"):
        out.append(f"title/thumbnail not supported by the source: {claims['unsupported_packaging']}")
    if record.get("routing") == "hold":
        out.append("confidence router: hold")
    return out + clone_gate.qa_reasons(qa, "long")


def short_reasons(record: dict, short: dict, qa: dict | None, hook_ok: bool | None) -> list[str]:
    """A cropped Short repeats the long's words, so it needs the long's fact check; a board
    Short has its own. PURE."""
    claims = (short.get("claims") if short.get("kind") == "board" else record.get("claims")) or {}
    out = []
    if short.get("id") in NEVER:
        out.append("on the never-publish list")
    if not claims.get("verified"):
        out.append("its sentences are not verified")
    if hook_ok is False:
        out.append("its hook is not supported by the source")
    elif hook_ok is None:
        out.append("its hook could not be verified")
    return out + clone_gate.qa_reasons(qa, "short")


def hook_supported(record: dict, hook: str, asker=None) -> bool | None:
    if not str(hook or "").strip():
        return True
    got, answered = clone_gate.check_sentences([hook], str(record.get("grounding") or ""), asker)
    return got[hook] in clone_gate.GOOD if answered else None


def status_body(video_id: str, old: dict, publish_at: str | None) -> dict:
    """The videos.update body. Private + publishAt = scheduled; private alone = cancelled.
    update replaces the whole status part, so the values already set are sent back. PURE."""
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": False}
    for k in ("license", "embeddable", "publicStatsViewable"):
        if k in old:
            status[k] = old[k]
    if publish_at:
        status["publishAt"] = publish_at
    return {"id": video_id, "status": status}


def set_publish_at(youtube, video_id: str, publish_at: str | None, sleep=time.sleep) -> tuple:
    """(ok, detail). Reads the video back: a 200 from update is not proof. ok is None when the
    update was sent but the read-back never showed it: the video MAY go public."""
    if video_id in NEVER and publish_at:
        return False, "on the never-publish list"
    sent = False
    try:
        items = youtube.videos().list(part="status", id=video_id).execute().get("items") or []
        if not items:
            return False, "video not found on this channel"
        old = items[0]["status"]
        if old.get("privacyStatus") != "private":
            return False, f"video is already {old.get('privacyStatus')}"
        youtube.videos().update(part="status",
                                body=status_body(video_id, old, publish_at)).execute()
        sent = True
        want = (publish_at or "")[:16]
        for attempt in range(READBACK_TRIES):
            sleep(READBACK_WAIT_S if attempt else 1)
            new = youtube.videos().list(part="status", id=video_id).execute()["items"][0]["status"]
            got = str(new.get("publishAt") or "")
            if got[:16] == want:
                return True, f"read back {got or 'no publish time'}"
        return None, f"sent, but the read-back still shows {got or 'no publish time'}"
    except Exception as e:  # noqa: BLE001 — never lose the run's log
        return (None if sent else False), f"{type(e).__name__}: {str(e)[:200]}"


def _schedule(youtube, video_id: str, kind: str, publish_at: str, reasons: list,
              dry: bool, extra: dict | None = None) -> dict:
    if reasons:
        row = {"video_id": video_id, "kind": kind, "action": "kept_private", "reasons": reasons}
    elif dry:
        row = {"video_id": video_id, "kind": kind, "action": "would_schedule",
               "publish_at": publish_at}
    else:
        ok, detail = set_publish_at(youtube, video_id, publish_at)
        action = {True: "scheduled", False: "kept_private", None: "unconfirmed"}[ok]
        row = {"video_id": video_id, "kind": kind, "publish_at": publish_at,
               "action": action, "detail": detail}
        if not ok:
            row["reasons"] = [detail]
    row.update(extra or {})
    write_log(row)
    print(f"  🚦 {kind} {video_id}: {row['action']} "
          f"{row.get('publish_at', '') if row['action'] != 'kept_private' else row.get('reasons')}")
    return row


def inspect(record: dict, work: Path, judge=None, asker=None) -> dict:
    """The frame checks and hook checks for one run: {video id: {"qa", "hook_ok"}}."""
    subject = str(record.get("subject") or record.get("title") or "")
    out = {}
    vid = record["long"]["id"]
    out[vid] = {"qa": clone_gate.frame_qa(record["long"]["file"], subject, clone_gate.LONG_FRAMES,
                                          work / vid, judge)}
    for s in record.get("shorts") or []:
        out[s["id"]] = {"qa": clone_gate.frame_qa(s["file"], subject, clone_gate.SHORT_FRAMES,
                                                  work / s["id"], judge),
                        "hook_ok": hook_supported(record, s.get("hook", ""), asker)}
    return out


def release(record: dict, checked: dict, youtube, armed: bool, dry: bool = False,
            now: dt.datetime | None = None) -> list[dict]:
    """Schedule what passed; log why the rest stays private."""
    long_id = record["long"]["id"]
    long_at = scheduling.long_slot(now)
    qa = (checked.get(long_id) or {}).get("qa")
    reasons = long_reasons(record, qa)
    if not armed:
        reasons.append("channel not armed (upload_privacy is not 'schedule')")
    holder = scheduled_long(read_log(), long_at[:10])
    if holder and holder != long_id:
        reasons.append(f"{holder} already holds {long_at[:10]}")
    rows = [_schedule(youtube, long_id, "long", long_at, reasons, dry, {"qa": _brief(qa)})]
    long_ok = rows[0]["action"] in ("scheduled", "would_schedule")

    passed = []
    for s in record.get("shorts") or []:
        c = checked.get(s["id"]) or {}
        why = short_reasons(record, s, c.get("qa"), c.get("hook_ok"))
        if not armed:
            why.append("channel not armed")
        if not long_ok:
            why.append("its long video is not scheduled")
        if why:
            rows.append(_schedule(youtube, s["id"], "short", "", why, dry,
                                  {"qa": _brief(c.get("qa"))}))
        else:
            passed.append((s, c))
    if passed:
        slots = scheduling.shorts_slots_after_long(len(passed), long_at)
        for (s, c), at in zip(passed, slots):
            rows.append(_schedule(youtube, s["id"], "short", at, [], dry,
                                  {"qa": _brief(c.get("qa")), "style": s.get("kind")}))
    return rows


def _brief(qa: dict | None) -> dict:
    if not qa:
        return {}
    return {"judged": f"{qa['judged']}/{qa['frames']}", "off_topic": qa["off_topic"][:8],
            "cut_text": qa["cut_text"][:8]}
