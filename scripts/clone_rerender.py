"""Re-render one clone video from its gate record with the current code, then (a separate
step, after a person has checked the file) upload it and put it on the old one's slot.

    py -3 scripts/clone_rerender.py cl-world d9zN0HYePVQ --long          # render the long video
    py -3 scripts/clone_rerender.py cl-world d9zN0HYePVQ --board         # render a new board Short
    py -3 scripts/clone_rerender.py cl-world d9zN0HYePVQ --upload long   # upload private + schedule
    py -3 scripts/clone_rerender.py cl-world d9zN0HYePVQ --upload board  #   at the old video's time
    py -3 scripts/clone_rerender.py cl-world d9zN0HYePVQ --relink        # Shorts link the new one

The spoken text is the record's narration (it already passed the sentence check), cleaned by
clone_gate.clean_scenes; pictures are fetched again by the current search. Nothing is cut,
rewritten or published here: uploads are private (clone_ops.private_only) and the schedule is
the old video's own publishAt, read from state/<channel>/release.jsonl. The old video is
cancelled afterwards with scripts/clone_release.py --cancel (kept private, never deleted).
State: output/<channel>/gate/rerender_<old id>.json.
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
import clone_run  # noqa: E402

_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def base_description(desc: str) -> str:
    """The description without the blocks a render appends (chapters, image credits). PURE."""
    d = str(desc or "")
    for marker in ("\n\nChapters:", "\n\nImages:"):
        if marker in d:
            d = d.split(marker)[0]
    return d.rstrip()


def visual_queries(narrations: list, subject: str, ask=None) -> list:
    """One concrete picture query per scene (the search puts the subject in front of it).
    Falls back to the scene's two longest words. Never raises."""
    out = []
    try:
        prompt = ("For each numbered narration of a documentary about " + subject + ", give a "
                  "2-4 word picture search query naming a concrete object, place or person the "
                  "narration talks about (no abstract words). Return ONLY JSON "
                  '{"queries":[{"n":1,"q":"..."}]}\n\n' +
                  "\n".join(f"{i}. {t[:300]}" for i, t in enumerate(narrations, 1)))
        d = ask(prompt) if ask else None
        got = {int(x.get("n", 0)): str(x.get("q") or "").strip()
               for x in (d or {}).get("queries", []) if isinstance(x, dict)}
        out = [got.get(i, "") for i in range(1, len(narrations) + 1)]
    except Exception:  # noqa: BLE001
        out = []
    if len(out) != len(narrations):
        out = [""] * len(narrations)
    for i, t in enumerate(narrations):
        if not out[i]:
            words = sorted(set(re.findall(r"[A-Za-z]{5,}", t)), key=len, reverse=True)
            out[i] = " ".join(words[:2]) or "landscape"
    return out


def state_path(fv, old: str) -> Path:
    return fv.OUTPUT / "gate" / f"rerender_{old}.json"


def load_state(fv, old: str) -> dict:
    p = state_path(fv, old)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_state(fv, old: str, st: dict) -> None:
    state_path(fv, old).write_text(json.dumps(st, indent=2, ensure_ascii=False), encoding="utf-8")


def base_script(fv, old: str) -> tuple:
    rec = json.loads((fv.OUTPUT / "gate" / f"{old}.json").read_text(encoding="utf-8"))
    log = json.loads((fv.OUTPUT / "production_log.json").read_text(encoding="utf-8"))
    row = [e for e in log if old in str(e.get("youtube_url") or "")][-1]
    script = {"title": rec["title"], "source_url": rec["source_url"],
              "grounding": rec["grounding"], "description": base_description(row["description"]),
              "tags": list(row.get("tags") or []), "format": row.get("format") or "evergreen",
              "thumb_text": "",
              "scenes": [{"scene_num": i, "narration": n}
                         for i, n in enumerate(rec["narration"], 1)]}
    return script, rec, row


def render_long(old: str, skip_entities: list | None = None) -> int:
    from factverse import ai_pipeline as ap
    from factverse import clone_gate, l2, sources
    from factverse import config as fv
    if skip_entities:
        # a person read the frame sheet and named the article pools that gave wrong pictures
        _orig = sources.script_entities
        sources.script_entities = lambda *a, **k: [e for e in _orig(*a, **k)
                                                   if e not in skip_entities]
    script, rec, row = base_script(fv, old)
    script, dropped = clone_gate.clean_scenes(script)
    print(f"  scenes: {len(script['scenes'])} kept, dropped {dropped}", flush=True)
    qs = visual_queries([s["narration"] for s in script["scenes"]], rec["title"],
                        ask=lambda p: ap.llm.generate_json(p, max_tokens=3000, temperature=0.2))
    for sc, q in zip(script["scenes"], qs):
        sc["visual_query"] = q
    thumb = str(row.get("thumbnail") or "")
    thumb = thumb if thumb and Path(thumb).exists() else None
    ap._make_extras = lambda *a, **k: (thumb, [])      # only the long video is replaced
    ap.eng.IMAGE_CREDITS.clear()
    narration = " . . . ".join(sc["narration"] for sc in script["scenes"])
    r = ap._render_longform(script, narration, script["format"])
    if not r:
        print("  ❌ render failed")
        return 1
    desc = script["description"]
    if r.get("starts"):
        cold = l2._dur(fv.TEMP / "l2_cold.mp4") if (r.get("l2_rec") or {}).get("cold_open") else 0.0
        ch = ap.build_chapters(script, r["starts"], r["intro_shift"] + cold)
        if ch:
            desc = desc.rstrip() + "\n\n" + ch
    if ap.eng.IMAGE_CREDITS:
        desc = ap.image_credit_block(desc, ap.eng.IMAGE_CREDITS)
    st = load_state(fv, old)
    st["long"] = {"file": r["video"], "title": script["title"], "description": desc,
                  "tags": script["tags"], "thumb": thumb, "dropped_scenes": dropped,
                  "narration": [s["narration"] for s in script["scenes"]],
                  "queries": [s["visual_query"] for s in script["scenes"]]}
    save_state(fv, old, st)
    print(f"  ✅ long video {r['video']}")
    return 0


def render_board(old: str) -> int:
    from factverse import clone_short
    from factverse import config as fv
    script, rec, _ = base_script(fv, old)
    b = clone_short.make(script)
    if not b:
        print("  ❌ no board Short")
        return 1
    st = load_state(fv, old)
    st["board"] = {"file": b["path"], "hook": b["hook"], "window": b["window"],
                   "report": b["report"]}
    save_state(fv, old, st)
    print(f"  ✅ board Short {b['path']}")
    return 0


def render_board_from(old: str, spec_file: str) -> int:
    """Re-render a board that already passed the check (same title, labels and kept
    narration, read off the old Short) with a cue for every step. Refuses it unless every
    cue is spoken in order and every number on the board is spoken."""
    from factverse import clone_short, explainer
    from factverse import config as fv
    spec = json.loads(Path(spec_file).read_text(encoding="utf-8"))
    board = explainer.normalize(dict(spec, kind="steps"), max_steps=explainer.MAX_STEPS_V)
    narration = str(spec.get("narration") or "")
    if not board or not explainer.numbers_ok(board, narration)             or not clone_short.cues_in_order(board, narration):
        print("  ⛔ board spec refused (cues or numbers)")
        return 1
    path, window = clone_short._render(board, narration)
    if not path:
        print("  ❌ board render failed")
        return 1
    first = narration.split("?")[0] + "?"
    st = load_state(fv, old)
    st["board"] = {"file": path, "hook": first if len(first) <= 80 else board["title"],
                   "window": window, "from_spec": spec_file, "board": board}
    save_state(fv, old, st)
    print(f"  ✅ board Short {path}")
    return 0


def _old_publish_at(rows: list, vid: str) -> str:
    at = ""
    for r in rows:
        if r.get("video_id") == vid and r.get("action") == "scheduled":
            at = str(r.get("publish_at") or "")
    return at


def upload(old: str, what: str) -> int:
    from factverse import ai_pipeline as ap
    from factverse import clone_ops, clone_release
    from factverse import config as fv
    st = load_state(fv, old)
    rows = clone_release.read_log()
    if what == "long":
        item, kind, target = st.get("long") or {}, "long", old
    else:
        rec = json.loads((fv.OUTPUT / "gate" / f"{old}.json").read_text(encoding="utf-8"))
        target = next(s["id"] for s in rec["shorts"] if s.get("kind") == "board")
        item, kind = st.get("board") or {}, "short"
    if not item.get("file") or not Path(item["file"]).exists():
        print(f"  ⛔ nothing rendered for {what}")
        return 1
    if item.get("new_id"):
        print(f"  ⛔ already uploaded as {item['new_id']}")
        return 1
    at = _old_publish_at(rows, target)
    if not at:
        print(f"  ⛔ {target} has no scheduled time in the release log")
        return 1
    if what == "long":
        url = ap.eng.yt_upload(item["file"], item["title"], item["description"], item["tags"],
                               item.get("thumb"), publish_at=at)
    else:
        script, rec, _ = base_script(fv, old)
        meta = clone_ops.shorts_meta(script, [item["hook"]], 1, ap.CORE_TAGS)[0]
        long_url = (st.get("long") or {}).get("url") or rec["long"]["url"]
        sd = f"🎬 FULL VIDEO: {long_url}\n\n{meta['description']}"
        url = ap.eng.yt_upload(item["file"], meta["title"], sd, script["tags"] + ["Shorts"],
                               is_short=True, publish_at=at)
    if not url:
        print("  ❌ upload failed")
        return 1
    new = url.rstrip("/").split("=")[-1].split("/")[-1]
    item.update(new_id=new, url=f"https://youtube.com/watch?v={new}", replaces=target,
                publish_at=at)
    st[what] = item
    save_state(fv, old, st)
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", credentials=ap.eng.yt_auth())
    row = clone_release._schedule(yt, new, kind, at, [], False,
                                  {"replaces": target, "why": "re-render of a known defect"})
    print(f"  new {new} -> {row['action']} {row.get('detail', '')}")
    return 0 if row["action"] == "scheduled" else 1


def relink(old: str) -> int:
    """Point the other Shorts of this record at the new long video (their description's
    'FULL VIDEO' link would otherwise open a private video). Reads each one back."""
    from factverse import ai_pipeline as ap
    from factverse import config as fv
    st = load_state(fv, old)
    new_url = (st.get("long") or {}).get("url")
    if not new_url:
        print("  ⛔ the long video has not been uploaded yet")
        return 1
    rec = json.loads((fv.OUTPUT / "gate" / f"{old}.json").read_text(encoding="utf-8"))
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", credentials=ap.eng.yt_auth())
    rc = 0
    ids = [s["id"] for s in rec.get("shorts") or []] + [(st.get("board") or {}).get("new_id")]
    for vid in [v for v in ids if v]:
        items = yt.videos().list(part="snippet", id=vid).execute().get("items") or []
        if not items:
            continue
        sn = items[0]["snippet"]
        desc = str(sn.get("description") or "")
        fixed = re.sub(rf"https://(?:www\.)?youtube\.com/watch\?v={re.escape(old)}\b", new_url, desc)
        if fixed == desc:
            print(f"  {vid}: no link to {old}")
            continue
        body = {"id": vid, "snippet": {k: sn[k] for k in ("title", "categoryId", "tags",
                                                          "defaultLanguage", "defaultAudioLanguage")
                                       if k in sn}}
        body["snippet"]["description"] = fixed
        yt.videos().update(part="snippet", body=body).execute()
        back = yt.videos().list(part="snippet", id=vid).execute()["items"][0]["snippet"]
        ok = new_url in back.get("description", "") and old not in back.get("description", "")
        print(f"  {vid}: relinked -> {'read back OK' if ok else 'NOT confirmed'}")
        rc |= 0 if ok else 1
    return rc


def main(argv=None) -> int:
    ap_ = argparse.ArgumentParser(description="re-render one clone video from its gate record")
    ap_.add_argument("channel", choices=clone_run.CLONES)
    ap_.add_argument("old_id")
    ap_.add_argument("--long", action="store_true")
    ap_.add_argument("--board", action="store_true")
    ap_.add_argument("--board-json", default="")
    ap_.add_argument("--skip-entity", action="append", default=[])
    ap_.add_argument("--upload", choices=("long", "board"))
    ap_.add_argument("--relink", action="store_true")
    a = ap_.parse_args(argv)
    if not _ID.match(a.old_id):
        ap_.error("old_id must be an 11-character video id")
    env = clone_run.channel_env(a.channel, dict(os.environ), clone_run.own_keys(a.channel))
    heavy = a.long or a.board or bool(a.board_json)
    if heavy:
        ok, why = clone_run.wait_until(
            lambda: (clone_run.take_lock(), "another clone render holds the lock"), 45, every_s=3)
        if not ok:
            print(f"  ⛔ {why}")
            return 4
    try:
        if heavy:
            clone_run.heal_temp(a.channel)
        os.environ.clear()
        os.environ.update(env)
        sys.path.insert(0, str(ROOT))
        os.chdir(ROOT)
        rc = 0
        if a.long:
            rc |= render_long(a.old_id, a.skip_entity)
        if a.board:
            rc |= render_board(a.old_id)
        if a.board_json:
            rc |= render_board_from(a.old_id, a.board_json)
        if a.upload:
            rc |= upload(a.old_id, a.upload)
        if a.relink:
            rc |= relink(a.old_id)
        return rc
    finally:
        if heavy:
            clone_run.LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
