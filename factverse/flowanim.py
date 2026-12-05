"""
Motion diagrams (spec docs/spec/ai-pulse-quality-v3.md, "Diagrams").

A flow or architecture is drawn the way a teacher draws it: boxes appear on the word that
names them, arrows draw from the box that feeds them, data packets travel along the live
arrows, and the newest box is highlighted while older ones dim. A viewer with the sound
off still follows the flow.

Input is the writer's existing `explainer` field (already in `_CARRY`, zero extra LLM
calls), extended with an optional graph:

    {"title", "kind": "architecture"|"flow"|"steps",
     "nodes": [{"id", "label", "sub", "cue", "row"?, "col"?}],   # narrative order
     "edges": [["from_id", "to_id"], ...]}                       # none = a chain

The MAIC.1 shape ({"steps": [{label, detail, cue}]}) is accepted too and drawn as a chain.
`normalize` also returns `steps` mirrors so explainer.pick_scene / numbers_ok /
reveal_times work unchanged.

Every text box is checked by factverse/textcheck.py after layout: a box under the minimum
size, over two lines or overflowing means NO diagram (fail soft), or TextCheckError in
strict mode (the sample renders). Playwright is imported inside render() only.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import time
from pathlib import Path

from factverse import config as fv
from factverse import explainer as ex
from factverse import textcheck

PAGE = fv.ASSETS / "explainer" / "flow.html"
FPS = 30                       # packets move continuously: every frame is captured
MIN_NODES, MAX_NODES, MAX_NODES_V = 3, 8, 5
LABEL_WORDS, SUB_WORDS, TITLE_WORDS = 4, 5, 6
MAX_SCENE_S = 60.0             # spec "Diagrams": a whole pipeline may need a long scene
# start/min px per role (spec "Text": long body >= 44, titles >= 72; Shorts >= 56)
SIZES = {False: {"kicker": 44, "title_start": 84, "title_min": 72,
                 "label_start": 52, "label_min": 44, "sub_start": 46, "sub_min": 44},
         True: {"kicker": 56, "title_start": 92, "title_min": 72,
                "label_start": 68, "label_min": 56, "sub_start": 58, "sub_min": 56}}
RECAP_S = 1.2


def _text(v, n: int) -> str:
    return ex._text(v, n)


def normalize(raw, vertical: bool = False) -> dict | None:
    """Coerce the writer's field into {kind, title, scene_num, nodes, edges(index pairs),
    steps}. None when it cannot be drawn. Raw LLM output is never type-safe."""
    if not isinstance(raw, dict):
        return None
    nodes_in = raw.get("nodes")
    if not isinstance(nodes_in, list) or not nodes_in:
        st = raw.get("steps")
        if isinstance(st, str):
            st = [p for p in re.split(r"\s*(?:->|→|;|\n)\s*", st) if p.strip()]
        if not isinstance(st, list):
            return None
        nodes_in = [{"label": s} if isinstance(s, str) else
                    {"label": s.get("label"), "sub": s.get("detail") or s.get("sub"), "cue": s.get("cue")}
                    for s in st if isinstance(s, (str, dict))]
    nodes, ids = [], {}
    for k, nd in enumerate(nodes_in):
        if isinstance(nd, str):
            nd = {"label": nd}
        if not isinstance(nd, dict):
            continue
        label = _text(nd.get("label"), LABEL_WORDS)
        if not label:
            continue
        item = {"label": label, "sub": _text(nd.get("sub") or nd.get("detail"), SUB_WORDS),
                "cue": _text(nd.get("cue"), 4)}
        try:
            r, c = nd.get("row"), nd.get("col")
            if r is not None and c is not None and 0 <= int(r) < 3 and 0 <= int(c) < 6:
                item["row"], item["col"] = int(r), int(c)
        except (TypeError, ValueError):
            pass
        ids[str(nd.get("id") or f"n{k}")] = len(nodes)
        nodes.append(item)
    hi = MAX_NODES_V if vertical else MAX_NODES
    if not (MIN_NODES <= len(nodes) <= hi):
        return None
    if vertical:                              # one column, top to bottom
        for nd in nodes:
            nd.pop("row", None), nd.pop("col", None)
    elif any("row" in nd for nd in nodes) and not all("row" in nd for nd in nodes):
        for nd in nodes:
            nd.pop("row", None), nd.pop("col", None)
    if not vertical and all("row" in nd for nd in nodes):
        cells = [(nd["row"], nd["col"]) for nd in nodes]
        if len(set(cells)) != len(cells):     # two boxes in one cell: auto layout instead
            for nd in nodes:
                nd.pop("row"), nd.pop("col")
    edges = []
    for e in raw.get("edges") or []:
        if isinstance(e, dict):
            e = [e.get("from"), e.get("to")]
        if not isinstance(e, (list, tuple)) or len(e) != 2:
            continue
        a, b = ids.get(str(e[0])), ids.get(str(e[1]))
        if a is not None and b is not None and a != b and [a, b] not in edges:
            edges.append([a, b])
    if not edges or vertical:
        edges = [[i, i + 1] for i in range(len(nodes) - 1)]
    title = _text(raw.get("title"), TITLE_WORDS)
    if not title:
        return None
    kind = str(raw.get("kind") or "flow").strip().lower()
    try:
        scene_num = int(raw.get("scene_num") or raw.get("scene") or 0)
    except (TypeError, ValueError):
        scene_num = 0
    return {"kind": kind if kind in ("architecture", "flow", "steps") else "flow", "title": title,
            "scene_num": scene_num, "nodes": nodes, "edges": edges,
            "steps": [{"label": n["label"], "detail": n["sub"], "cue": n["cue"]} for n in nodes]}


def payload(board: dict, dur: float, reveals: list[float], vertical: bool, kicker: str) -> dict:
    return {"title": board["title"], "kicker": kicker, "vertical": vertical,
            "nodes": [{k: v for k, v in n.items() if k in ("label", "sub", "row", "col")}
                      for n in board["nodes"]],
            "edges": board["edges"], "reveals": reveals, "length": round(dur, 3),
            "sizes": SIZES[bool(vertical)]}


def frame_times(dur: float, fps: int = FPS) -> list[float]:
    n = int(dur * fps)
    return [round(i / fps, 4) for i in range(n)]


def render(board: dict, dur: float, out_mp4: str, reveals: list[float], vertical: bool = False,
           kicker: str = "HOW IT WORKS", strict: bool = False, report_out: str | None = None) -> str | None:
    """Seek the page frame by frame and encode. Returns out_mp4, or None on any failure
    (strict: TextCheckError when a text box fails the check)."""
    t0 = time.monotonic()
    fdir = fv.TEMP / ("flow_frames_v" if vertical else "flow_frames")
    vw, vh = (1080, 1920) if vertical else (1920, 1080)
    try:
        from playwright.sync_api import sync_playwright
        shutil.rmtree(fdir, ignore_errors=True)
        fdir.mkdir(parents=True, exist_ok=True)
        frames = []
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=1)
                page.goto(PAGE.resolve().as_uri())
                page.wait_for_function("window.__ready === true", timeout=15000)
                rep = page.evaluate("b => window.__load(b)", payload(board, dur, reveals, vertical, kicker))
                if report_out:
                    import json
                    Path(report_out).write_text(json.dumps(rep, indent=1), encoding="utf-8")
                if not textcheck.enforce(textcheck.check_report(rep, vertical),
                                         f"diagram '{board['title']}'", strict):
                    return None
                for i, t in enumerate(frame_times(dur)):
                    page.evaluate("t => window.__seek(t)", t)
                    path = fdir / f"{i:05d}.jpg"
                    page.screenshot(path=str(path), type="jpeg", quality=93)
                    frames.append((str(path), t))
            finally:
                browser.close()
        lst = fdir / "list.txt"
        lst.write_text(ex.concat_list(frames, dur), encoding="utf-8")
        r = subprocess.run(ex.encode_args(str(lst), str(out_mp4), vw, vh, dur),
                           capture_output=True, text=True, timeout=900)
        if r.returncode != 0 or not Path(out_mp4).exists() or Path(out_mp4).stat().st_size < 10000:
            print(f"  ↻ diagram encode failed: {(r.stderr or '')[-200:]}")
            return None
        print(f"  🧭 Diagram rendered: {dur:.1f}s, {len(frames)} frames, {time.monotonic() - t0:.0f}s")
        return str(out_mp4)
    except textcheck.TextCheckError:
        raise
    except Exception as e:  # noqa: BLE001 — a diagram must never cost the video
        print(f"  ↻ diagram render failed: {type(e).__name__}: {str(e)[:160]}")
        return None
    finally:
        shutil.rmtree(fdir, ignore_errors=True)


def place(script: dict, scene_clips: list, durs: list | None, words: list | None) -> dict | None:
    """quality_v3 replacement for explainer.place: same scene choice, same truth gate,
    drawn as a motion diagram. Returns {"scene", "seconds", "path"} or None."""
    try:
        if not isinstance(script, dict):
            return None
        board = normalize(script.get("explainer"))
        if not board or not scene_clips or not durs or len(durs) != len(scene_clips):
            return None
        i = ex.pick_scene(script, board)
        if i is None:
            print("  🧭 Diagram: no scene matches the board — skipped.")
            return None
        if not ex.numbers_ok(board, str(script["scenes"][i].get("narration", ""))):
            print("  🧭 Diagram: a number on the board is not spoken in its scene — skipped.")
            return None
        dur = float(durs[i])
        if not (ex.MIN_SCENE_S <= dur <= MAX_SCENE_S):
            print(f"  🧭 Diagram: scene {i + 1} is {dur:.1f}s — skipped.")
            return None
        start = sum(float(d) for d in durs[:i])
        sw = ex.scene_words(words or [], start, start + dur)
        reveals = reveal_times(board, dur, sw, start)
        out = render(board, dur, str(fv.TEMP / "diagram_slot.mp4"), reveals)
        if not out:
            return None
        scene_clips[i] = [out]
        print(f"  🧭 Diagram '{board['title']}' replaces scene {i + 1} ({dur:.1f}s)")
        return {"scene": i, "seconds": round(dur, 3), "path": out}
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ diagram placement failed ({type(e).__name__}: {e})")
        return None


def reveal_times(board: dict, dur: float, sw: list | None, start: float) -> list[float]:
    """explainer.reveal_times, with the recap window this page uses."""
    saved = ex.OUTRO_S
    try:
        ex.OUTRO_S = RECAP_S
        return ex.reveal_times(board, dur, sw, start)
    finally:
        ex.OUTRO_S = saved


WRITER_RULE = (
    "- explainer: ONE diagram of the mechanism, drawn over the scene that explains it (never scene 1,\n"
    "  never the last scene). {\"scene_num\": N, \"kind\": \"architecture\" | \"flow\" | \"steps\",\n"
    f"  \"title\": <= {TITLE_WORDS} words, \"nodes\": {MIN_NODES}-{MAX_NODES} boxes in the order the narration names them,\n"
    f"  each {{\"id\": short id, \"label\": <= {LABEL_WORDS} words, \"sub\": <= {SUB_WORDS} words, "
    "\"cue\": 1-3 words copied from that scene's narration where the box is named},\n"
    "  \"edges\": [[from_id, to_id], ...] = what feeds what (omit for a straight chain)}.\n"
    "  Every number on the diagram must be spoken in that scene, written in digits.")
