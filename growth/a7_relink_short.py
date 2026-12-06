"""A7: point one Short in an upload plan at the long video id now held in a work dir's upload.json.

    py -3 growth/a7_relink_short.py <upload_plan.json> <key> <work>/upload.json [--dry-run]

Only that key's long_id changes (the Short's description links "Full video: youtu.be/<long_id>").
Refuses when upload.json holds no scheduled video, or when the key was already uploaded
(<plan>.results.json): a Short that is up would keep linking the old long.
Exit codes: 0 done (or would be done), 2 refused.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path


def relink(plan: dict, key: str, rec: dict, results: dict) -> tuple[dict | None, str]:
    """-> (new plan, message); plan None when refused. PURE."""
    if key not in plan:
        return None, f"{key} is not in the plan"
    new = rec.get("video_id")
    if not new or (rec.get("release_row") or {}).get("action") != "scheduled":
        return None, "upload.json holds no scheduled long yet - run the long upload first"
    if (results.get(key) or {}).get("video_id"):
        if plan[key].get("long_id") == new:      # a rerun after everything succeeded
            return plan, f"{key}: already linked to {new} and uploaded as {results[key]['video_id']}"
        return None, f"{key} was already uploaded as {results[key]['video_id']} linking {plan[key].get('long_id')}"
    out = {k: dict(v) for k, v in plan.items()}
    old = out[key].get("long_id")
    out[key]["long_id"] = new
    return out, f"{key}: long_id {old} -> {new}"


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    dry = "--dry-run" in argv
    args = [a for a in argv if a != "--dry-run"]
    if len(args) != 3:
        print(__doc__)
        return 2
    plan_p, key, rec_p = Path(args[0]), args[1], Path(args[2])
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    res_p = plan_p.with_suffix(".results.json")
    results = json.loads(res_p.read_text(encoding="utf-8")) if res_p.exists() else {}
    rec = json.loads(rec_p.read_text(encoding="utf-8")) if rec_p.exists() else {}
    new, msg = relink(plan, key, rec, results)
    if new is None:
        print(("DRY RUN - " if dry else "") + "REFUSED: " + msg)
        return 2
    if dry:
        print("DRY RUN - would set " + msg)
        return 0
    shutil.copy(plan_p, plan_p.with_name(plan_p.stem + ".before_a7.json"))
    plan_p.write_text(json.dumps(new, indent=1, ensure_ascii=False), encoding="utf-8")
    print(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
