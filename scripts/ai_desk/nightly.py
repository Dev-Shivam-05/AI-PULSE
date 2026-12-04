"""Nightly AI desk for the clone channels (spec docs/spec/v3-CL.3-engaging-visuals.md §3).

At night, if the PC is on and memory allows, it opens the shared ChatGPT Chrome (the /debate
window), writes the next script per clone in a TEMPORARY chat, then makes that script's
illustrations ONE AT A TIME (save -> delete chat -> next). Free tiers cover the rest: the
local/Aaziko Qwen server is the script fallback when ChatGPT is unavailable.

    py -3 scripts/ai_desk/nightly.py --dry-run                      # plan only, no browser
    py -3 scripts/ai_desk/nightly.py --channels cl-history --topic "Library of Alexandria" \
        --segment-seconds 80 --images 2                             # the 2026-12-04 test

Output (never in the repo; rendering happens on C:):
    <root>/<channel>/<YYYY-MM-DD>/script.json, grounding.txt, img_<ref>.<ext>, manifest.json
Every step fails soft: a failed channel is logged and the next one runs.
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO))

DEFAULT_ROOT = Path(os.environ.get("AI_DESK_ROOT", Path.home() / "AI-PULSE-desk"))
CLONES = ("cl-space", "cl-history", "cl-world")
MIN_AVAIL_GB = 3.0      # spec §3 row "RAM guard": free physical memory
MIN_COMMIT_GB = 4.0     # spec §3: free commit (Radar Live died at 1.6 GB free commit, 2026-11-26)
VISUAL_TYPES = ("illustration", "event_timeline", "key_number", "archival")
CAMERAS = ("push", "pull", "pan_left", "pan_right")


# ------------------------------------------------------------------ guards

class _MemStatus(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def memory_gb() -> tuple[float, float] | None:
    """(free physical GB, free commit GB) on Windows, else None."""
    try:
        st = _MemStatus()
        st.dwLength = ctypes.sizeof(_MemStatus)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return None
        g = 1024 ** 3
        return st.ullAvailPhys / g, st.ullAvailPageFile / g
    except Exception:
        return None


def ram_ok(mem: tuple[float, float] | None, min_avail: float = MIN_AVAIL_GB,
           min_commit: float = MIN_COMMIT_GB) -> tuple[bool, str]:
    """The guard decision, pure so it can be tested. Unknown memory = refuse (a live stream
    shares this PC; guessing wrong costs the stream)."""
    if mem is None:
        return False, "memory status unknown"
    avail, commit = mem
    if avail < min_avail:
        return False, f"free RAM {avail:.1f} GB < {min_avail} GB"
    if commit < min_commit:
        return False, f"free commit {commit:.1f} GB < {min_commit} GB"
    return True, f"free RAM {avail:.1f} GB, free commit {commit:.1f} GB"


# ------------------------------------------------------------------ prompts + parsing

def load_styles() -> dict:
    return json.loads((HERE / "styles.json").read_text(encoding="utf-8"))


def channel_conf(cid: str) -> dict:
    try:
        return json.loads((REPO / "channels" / f"{cid}.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def used_topics(cid: str) -> list[str]:
    try:
        v = json.loads((REPO / "channels" / cid / "used_topics.json").read_text(encoding="utf-8"))
        return [str(x) for x in v] if isinstance(v, list) else []
    except Exception:
        return []


def topic_prompt(cid: str, conf: dict, used: list[str]) -> str:
    name = conf.get("channel_name", cid)
    return (f"You pick the next documentary topic for the faceless YouTube channel '{name}' ({cid}). "
            "Answer with ONE line only: the exact title of an existing English Wikipedia article "
            "that makes a gripping 10-minute documentary with a clear central question. "
            f"Do not pick any of these already-used topics: {json.dumps(used[-40:])}")


def script_prompt(cid: str, conf: dict, topic: str, grounding: str,
                  segment_seconds: int | None) -> str:
    name = conf.get("channel_name", cid)
    if segment_seconds:
        words = round(segment_seconds * 2.4)
        length = (f"This is a {segment_seconds}-second SEGMENT (about {words - 5}-{words + 5} spoken "
                  f"words), {max(6, segment_seconds // 9)}-{max(7, segment_seconds // 8)} shots, "
                  "at most 5 illustrations (re-use one with another crop when needed), and exactly "
                  "one event_timeline shot of 10-15 s with 3-5 events.")
    else:
        length = ("Full video: 1,250-1,800 words, 20-24 scenes, 6-8 shots per minute, 12 illustrations "
                  "at most (re-use with other crops), one event_timeline per main chapter.")
    return f"""You are the head writer of the documentary channel '{name}'. Write the next script.
Topic: {topic}
{length}

STORY RULES: open with a surprising fact or question in the first 5 s, say why it matters by 15 s,
name the central mystery by 25 s; no channel intro or subscribe request before the hook; a new
discovery every 45-90 s; at most two open questions at a time; every question in the hook gets a
real payoff; causal explanations and comparisons, not disconnected facts; no fake suspense
phrases ("but wait", "you won't believe"). Use ONLY facts in the SOURCE below; never invent
numbers, dates, quotes or boundaries. Disputed facts are said to be disputed.

Return ONLY one JSON object, no prose, no code fence:
{{"title": str, "central_question": str,
  "scenes": [{{"scene_num": int, "story_function": "hook|foundation|discovery|mechanism|complication|consequence|payoff|conclusion",
              "narration": str,
              "shots": [{{"shot_id": "1A", "visual_type": "illustration|event_timeline|key_number",
                         "seconds": number, "image_ref": "A" or null,
                         "camera": "push|pull|pan_left|pan_right",
                         "key_text": str or null (3-8 words, max one every 20 s),
                         "sound": str}}]}}],
  "illustrations": [{{"ref": "A", "subject": str, "prompt": "what the painting shows, 25-45 words, period-accurate, no text"}}],
  "timeline": [{{"label": "e.g. c. 283 BCE", "event": "max 6 words", "status": "confirmed|disputed"}}]}}

SOURCE (Wikipedia, the only allowed facts):
{grounding[:9000]}
"""


def parse_json(text: str | None) -> dict | None:
    """The first JSON object in a model reply (code fences and chatter tolerated), or None."""
    if not text:
        return None
    t = re.sub(r"```(?:json)?", "", text)
    start = t.find("{")
    if start < 0:
        return None
    depth, in_str, esc = 0, False, False
    for i, ch in enumerate(t[start:], start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    v = json.loads(t[start:i + 1])
                    return v if isinstance(v, dict) else None
                except ValueError:
                    return None
    return None


def _as_list(v) -> list:
    return v if isinstance(v, list) else []


def clean_script(s: dict | None) -> dict | None:
    """Coerce raw model output into the desk schema; None when it is unusable.
    Raw LLM output is never type-safe (CLAUDE.md trap), so every field is checked."""
    if not isinstance(s, dict):
        return None
    scenes = []
    for i, sc in enumerate(_as_list(s.get("scenes")), 1):
        if not isinstance(sc, dict) or not str(sc.get("narration") or "").strip():
            continue
        shots = []
        for sh in _as_list(sc.get("shots")):
            if not isinstance(sh, dict):
                continue
            vt = str(sh.get("visual_type") or "illustration")
            try:
                secs = float(sh.get("seconds") or 0)
            except (TypeError, ValueError):
                secs = 0.0
            shots.append({
                "shot_id": str(sh.get("shot_id") or f"{i}{chr(64 + len(shots) + 1)}")[:8],
                "visual_type": vt if vt in VISUAL_TYPES else "illustration",
                "seconds": min(max(secs, 2.0), 16.0) if secs else 8.0,
                "image_ref": (str(sh["image_ref"])[:3] if sh.get("image_ref") else None),
                "camera": sh.get("camera") if sh.get("camera") in CAMERAS else "push",
                "key_text": (str(sh["key_text"])[:60] if sh.get("key_text") else None),
                "sound": str(sh.get("sound") or "")[:60],
            })
        scenes.append({"scene_num": i, "story_function": str(sc.get("story_function") or "")[:20],
                       "narration": str(sc["narration"]).strip(), "shots": shots})
    if not scenes:
        return None
    ills = []
    for il in _as_list(s.get("illustrations")):
        if isinstance(il, dict) and il.get("ref") and il.get("prompt"):
            ref = re.sub(r"[^A-Za-z0-9]", "", str(il["ref"]))[:3] or f"I{len(ills)}"
            ills.append({"ref": ref, "subject": str(il.get("subject") or "")[:80],
                         "prompt": str(il["prompt"])[:600]})
    tl = []
    for ev in _as_list(s.get("timeline")):
        if isinstance(ev, dict) and ev.get("label") and ev.get("event"):
            tl.append({"label": str(ev["label"])[:20], "event": str(ev["event"])[:48],
                       "status": "disputed" if ev.get("status") == "disputed" else "confirmed"})
    return {"title": str(s.get("title") or "")[:100],
            "central_question": str(s.get("central_question") or "")[:200],
            "scenes": scenes, "illustrations": ills, "timeline": tl[:5]}


def image_request(style: str, prompt: str) -> str:
    return f"{style}\n\nSubject: {prompt}"


# ------------------------------------------------------------------ free-tier fallback

def ask_qwen(prompt: str) -> str | None:
    """The Aaziko Ollama server (qwen3.8:27b), fail soft. The key is read from the environment
    and sent only as a Bearer header; it is never printed."""
    import requests
    url = os.environ.get("AAZIKO_OLLAMA_URL", "").rstrip("/")
    key = os.environ.get("AAZIKO_OLLAMA_API_KEY", "")
    if not url:
        return None
    try:
        r = requests.post(f"{url}/api/chat", timeout=(10, 600),
                          headers={"Authorization": f"Bearer {key}"} if key else {},
                          json={"model": "qwen3.8:27b", "stream": False, "format": "json",
                                "messages": [{"role": "user", "content": prompt}]})
        if r.ok:
            return (r.json().get("message") or {}).get("content")
        print(f"[desk] qwen HTTP {r.status_code}")
    except Exception as e:
        print(f"[desk] qwen failed: {type(e).__name__}")
    return None


# ------------------------------------------------------------------ the run

def run_channel(cid: str, args, styles: dict, day: str) -> dict:
    import chatgpt_desk as desk
    from factverse import sources
    conf = channel_conf(cid)
    out = Path(args.root) / cid / day
    out.mkdir(parents=True, exist_ok=True)
    rep: dict = {"channel": cid, "day": day, "script": None, "images": []}

    topic = args.topic
    if not topic and not args.dry_run:
        topic = (desk.ask_text(topic_prompt(cid, conf, used_topics(cid)), limit_s=300) or "").strip()
        topic = topic.splitlines()[0].strip(" *\"'") if topic else ""
    topic = topic or "(topic chosen by ChatGPT at run time)"
    rep["topic"] = topic

    grounding, url = ("", "") if args.dry_run else sources.wiki_extract(topic)
    if not args.dry_run and not grounding:
        rep["error"] = f"no Wikipedia article >= {sources.WIKI_MIN_CHARS} chars for {topic!r}"
        return rep
    (out / "grounding.txt").write_text(f"{url}\n\n{grounding}", encoding="utf-8")
    prompt = script_prompt(cid, conf, topic, grounding or "(fetched at run time)", args.segment_seconds)
    (out / "script_prompt.txt").write_text(prompt, encoding="utf-8")

    script = None
    if args.script_from and Path(args.script_from).is_file():
        script = clean_script(json.loads(Path(args.script_from).read_text(encoding="utf-8")))
        rep["script_source"] = "file"
    elif not args.dry_run and args.scripts > 0:
        raw = desk.ask_text(prompt)
        script = clean_script(parse_json(raw))
        rep["script_source"] = "chatgpt" if script else None
        if not script:
            script = clean_script(parse_json(ask_qwen(prompt)))
            rep["script_source"] = "qwen" if script else None
    if script:
        script["topic"], script["source_url"] = topic, url
        (out / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8")
        rep["script"] = str(out / "script.json")
        words = sum(len(s["narration"].split()) for s in script["scenes"])
        rep["script_words"] = words
        print(f"[desk] {cid}: script '{script['title']}' {len(script['scenes'])} scenes, {words} words, "
              f"{len(script['illustrations'])} illustrations, source={rep['script_source']}")

    ills = (script or {}).get("illustrations", [])[args.image_start:args.image_start + args.images]
    style = styles.get(cid, "")
    for il in ills:
        req = image_request(style, il["prompt"])
        if args.dry_run:
            print(f"[dry] {cid} img_{il['ref']}: {req[:120]}...")
            continue
        # strictly one at a time: make_image returns only after save + chat delete + Library purge
        res = desk.make_image(req, out / f"img_{il['ref']}")
        rep["images"].append({"ref": il["ref"], "subject": il["subject"], "prompt": req,
                              "provenance": f"ChatGPT image, generated {day} for {cid}",
                              **(res or {"error": "no image"})})
        print(f"[desk] {cid} img_{il['ref']}: {res}")
    man = out / "manifest.json"
    old = json.loads(man.read_text(encoding="utf-8")) if man.is_file() else {}
    rep["images"] = old.get("images", []) + rep["images"] if args.image_start else rep["images"]
    man.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--channels", default=",".join(CLONES))
    ap.add_argument("--topic", default="")
    ap.add_argument("--scripts", type=int, default=1, help="scripts per channel (0 = images only)")
    ap.add_argument("--images", type=int, default=12, help="illustrations per channel")
    ap.add_argument("--image-start", type=int, default=0, help="skip the first N illustrations")
    ap.add_argument("--script-from", default="", help="re-use an existing script.json")
    ap.add_argument("--segment-seconds", type=int, default=0)
    ap.add_argument("--day", default=(dt.date.today() + dt.timedelta(days=1)).isoformat())
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="skip the RAM guard (supervised runs only)")
    ap.add_argument("--min-commit-gb", type=float, default=MIN_COMMIT_GB,
                    help="supervised runs may lower the commit floor; never below 2.0 (stream dies ~1.6)")
    args = ap.parse_args(argv)

    ok, why = ram_ok(memory_gb(), min_commit=max(args.min_commit_gb, 2.0))
    print(f"[desk] RAM guard: {'OK' if ok else 'REFUSED'} - {why}")
    if not ok and not args.force and not args.dry_run:
        return 3
    styles = load_styles()
    reports = []
    for cid in [c.strip() for c in args.channels.split(",") if c.strip()]:
        if cid not in CLONES:
            print(f"[desk] unknown channel {cid!r} - skipped")
            continue
        try:
            reports.append(run_channel(cid, args, styles, args.day))
        except Exception as e:   # one channel's failure never costs the others
            print(f"[desk] {cid} failed: {type(e).__name__}: {str(e)[:200]}")
            reports.append({"channel": cid, "error": type(e).__name__})
    print(json.dumps([{k: r.get(k) for k in ("channel", "topic", "script", "script_words", "error")}
                      for r in reports], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
