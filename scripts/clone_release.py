"""v3-CL.6: gate a clone run's private uploads and schedule what passes.

    py -3 scripts/clone_release.py cl-space                      # newest gate record
    py -3 scripts/clone_release.py cl-space --record <file> --dry-run
    py -3 scripts/clone_release.py cl-space --approve long:ID --approve short:ID --approved-by "..."
    py -3 scripts/clone_release.py cl-space --cancel ID          # back to private, no schedule

--approve skips the gate for a video a person has looked at; who approved it is written to
state/<channel>/release.jsonl. The never-publish list is not skippable.

Exit codes: 0 the long video is scheduled (or the cancel worked), 1 nothing was scheduled,
2 bad usage, 3 the channel is not ready.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "ai_desk"))
import clone_run  # noqa: E402 — one way to build a clone's environment

_APPROVE = re.compile(r"^(long|short):([A-Za-z0-9_-]{11})$")
_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def parse_approvals(items: list) -> list:
    """["long:<id>", "short:<id>"] -> [(kind, id)]; anything else raises ValueError."""
    out = []
    for item in items or []:
        m = _APPROVE.match(str(item).strip())
        if not m:
            raise ValueError(f"expected long:<id> or short:<id>, got {item!r}")
        out.append((m.group(1), m.group(2)))
    return out


def enter_channel(cid: str) -> None:
    """The process becomes that channel's. Must run BEFORE any factverse import."""
    env = clone_run.channel_env(cid, dict(os.environ), clone_run.own_keys(cid))
    os.environ.clear()
    os.environ.update(env)
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)


def client():
    from googleapiclient.discovery import build
    from factverse import ai_pipeline
    creds = ai_pipeline.eng.yt_auth()
    return build("youtube", "v3", credentials=creds) if creds else None


def add_to_playlist(video_id: str) -> None:
    from factverse import ai_pipeline, clone_ops
    ai_pipeline.eng.yt_playlist_add(f"https://www.youtube.com/watch?v={video_id}",
                                    clone_ops.playlist_title(""))


def gate_and_release(record_path: Path, dry: bool = False) -> list:
    """Used by clone_run right after an upload, and by hand. Call after enter_channel."""
    from factverse import clone_ops, clone_release
    from factverse import config as fv
    record = json.loads(Path(record_path).read_text(encoding="utf-8"))
    print(f"  🔎 Gate: looking at {record['long']['id']} and {len(record.get('shorts') or [])} "
          f"Short(s)", flush=True)
    checked = clone_release.inspect(record, fv.OUTPUT / "gate" / "frames")
    Path(record_path).with_suffix(".qa.json").write_text(
        json.dumps(checked, indent=2, ensure_ascii=False), encoding="utf-8")
    yt = client()
    if yt is None:
        print("  ⛔ no YouTube login — everything stays private")
        return []
    rows = clone_release.release(record, checked, yt, clone_ops.armed(), dry=dry)
    if not dry and rows and rows[0]["action"] == "scheduled":
        add_to_playlist(record["long"]["id"])
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="gate + schedule a clone's private uploads")
    ap.add_argument("channel", choices=clone_run.CLONES)
    ap.add_argument("--record", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--approve", action="append", default=[])
    ap.add_argument("--approved-by", default="")
    ap.add_argument("--cancel", action="append", default=[])
    a = ap.parse_args(argv)
    try:
        approvals = parse_approvals(a.approve)
    except ValueError as e:
        ap.error(str(e))
    if approvals and not a.approved_by.strip():
        ap.error("--approve needs --approved-by")
    if any(not _ID.match(v) for v in a.cancel):
        ap.error("--cancel needs an 11-character video id")
    if clone_run.missing_steps(a.channel):
        print(f"  ⛔ {a.channel} is not ready")
        return 3

    enter_channel(a.channel)
    from factverse import clone_ops, clone_release, scheduling
    from factverse import config as fv

    if a.cancel:
        yt, ok_all = client(), True
        for vid in a.cancel:
            ok, detail = clone_release.set_publish_at(yt, vid, None)
            kind = next((r.get("kind") for r in clone_release.read_log()
                         if r.get("video_id") == vid), "long")
            clone_release.write_log({"video_id": vid, "kind": kind, "detail": detail,
                                     "action": "cancelled" if ok else "cancel_failed"})
            print(f"  {vid}: {'cancelled' if ok else 'NOT cancelled'} ({detail})")
            ok_all = ok_all and bool(ok)
        return 0 if ok_all else 1

    if approvals:
        if not clone_ops.armed():
            print("  ⛔ channel not armed (upload_privacy is not 'schedule')")
            return 1
        yt = client()
        long_at = scheduling.long_slot()
        shorts = [v for k, v in approvals if k == "short"]
        slots = scheduling.shorts_slots_after_long(len(shorts), long_at) if shorts else []
        plan = [("long", v, long_at) for k, v in approvals if k == "long"][:1]
        plan += [("short", v, at) for v, at in zip(shorts, slots)]
        done = []
        for kind, vid, at in plan:
            holder = clone_release.scheduled_long(clone_release.read_log(), at[:10])
            why = ([f"{holder} already holds {at[:10]}"]
                   if kind == "long" and holder and holder != vid else [])
            row = clone_release._schedule(yt, vid, kind, at, why, a.dry_run,
                                          {"approved_by": a.approved_by.strip()[:200]})
            done.append(row)
            if row["action"] == "scheduled" and kind == "long":
                add_to_playlist(vid)
        return 0 if any(r["action"] != "kept_private" for r in done) else 1

    record = Path(a.record) if a.record else max(
        (p for p in (fv.OUTPUT / "gate").glob("*.json") if not p.name.endswith(".qa.json")),
        key=lambda p: p.stat().st_mtime, default=None)
    if not record or not record.exists():
        print("  ⛔ no gate record")
        return 1
    rows = gate_and_release(record, a.dry_run)
    return 0 if rows and rows[0]["action"] in ("scheduled", "would_schedule") else 1


if __name__ == "__main__":
    sys.exit(main())
