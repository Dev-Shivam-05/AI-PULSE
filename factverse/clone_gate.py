"""v3-CL.6: what a clone video must pass before it may go public (spec
docs/spec/v3-CL.6-release-gate.md).

  1. Facts, before the render: EVERY spoken sentence is checked against the source article.
     An unsupported sentence is removed, never published.
  2. Pictures, after the render: sampled frames are judged; too many off topic, or any cut-off
     text, keeps the video private.

An answer that did not arrive is never a pass.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from factverse import config as fv
from factverse import vision

BATCH = 12                    # sentences per verifier call
EXCERPT_CHARS = 12000
MAX_REMOVED_SHARE = 0.40      # more than this removed: what is left no longer holds together
LONG_FRAMES, SHORT_FRAMES = 24, 8
LONG_MAX_OFF, SHORT_MAX_OFF = 4, 1      # v3-CL.2's bar, "at least 10 of 12 frames on topic"
GOOD = ("supported", "no_claim")

_ABBREV = ("St.", "Mt.", "Mr.", "Mrs.", "Dr.", "vs.", "ca.", "c.", "e.g.", "i.e.", "U.S.", "No.")


_ROLE_LABEL = re.compile(r"^(filter|hook|intro|outro|cta|narrator)\s*:\s*", re.I)


def sentences(text: str) -> list[str]:
    t = " ".join(str(text or "").split())
    if not t:
        return []
    for a in _ABBREV:
        t = re.sub(rf"(?<![A-Za-z]){re.escape(a)}", a.replace(".", "\x00"), t)
    parts = re.split(r"(?<=[.!?])\s+(?=[\"“'(]?[A-Z0-9])", t)
    # a writer sometimes types the scene's role into the narration, and the voice reads it
    # out ("Filter: It is not a single road", 2026-12-05)
    parts = (_ROLE_LABEL.sub("", p.replace("\x00", ".").strip()) for p in parts)
    return [p for p in parts if p]


# ------------------------------------------------------------------ spoken text clean-up
_LABEL_IN_TEXT = re.compile(r"(^|[.!?]\s+)(?:filter|hook|intro|outro|cta|narrator)\s*:\s*", re.I)
_DUP_STOP = {"that", "this", "with", "from", "into", "were", "have", "their", "they", "them",
             "then", "than", "when", "what", "which", "while", "where", "there", "these",
             "those", "been", "being", "also", "only", "just", "more", "most", "such", "very",
             "over", "under", "about", "after", "before", "between", "through", "because",
             "could", "would", "should", "will", "other", "some", "each", "every", "both"}
DUP_SHARED, DUP_OVERLAP = 12, 0.45   # 5 Dec calibration: the Aswan money paragraph x3 = 14-29
                                      # shared stems at 0.45-0.76; no real scene pair >= both


def strip_labels(text: str) -> str:
    """Role labels the writer typed into the narration, wherever a sentence starts. The
    sentence check strips them only from a script it verified; a script that went out
    unverified still had them, and the voice said "Filter:" (plg60HrLYdE, 2026-12-05). PURE."""
    return _LABEL_IN_TEXT.sub(lambda m: m.group(1), str(text or "")).strip()


def _stems(text: str) -> set:
    return {w[:6] for w in re.findall(r"[a-z]+", str(text).lower())
            if len(w) > 3 and w not in _DUP_STOP}


def repeats(earlier: str, later: str) -> bool:
    """`later` says again what `earlier` said: enough shared content words, and most of the
    shorter one. PURE."""
    a, b = _stems(earlier), _stems(later)
    if not a or not b:
        return False
    shared = len(a & b)
    return shared >= DUP_SHARED and shared / min(len(a), len(b)) >= DUP_OVERLAP


def clean_scenes(script: dict) -> tuple:
    """(script, dropped scene numbers). Strips spoken role labels and drops a scene that
    repeats an earlier one — the length top-up wrote the Aswan financing paragraph three
    times (d9zN0HYePVQ, 2026-12-05). Scene 1 is never dropped. PURE, never raises."""
    try:
        kept, dropped = [], []
        for i, sc in enumerate(script.get("scenes") or [], 1):
            if not isinstance(sc, dict):
                continue
            text = strip_labels(sc.get("narration", ""))
            if not text or (kept and any(repeats(k["narration"], text) for k in kept)):
                dropped.append(i)
                continue
            kept.append(dict(sc, narration=text))
        if not kept:
            return script, []
        for n, sc in enumerate(kept, 1):
            sc["scene_num"] = n
        return dict(script, scenes=kept), dropped
    except Exception:  # noqa: BLE001 — a clean-up must never cost the run
        return script, []


_PLAN = re.compile(r"\b(scheduled|slated|upcoming|(due|planned|set) (to|for) (launch|arrive|fly)|"
                   r"will (launch|arrive)|on (its|their) way to|next mission|as of 20\d\d|"
                   r"currently (planned|en route))\b", re.I)


def dated(sentence: str, today: dt.date | None = None) -> bool:
    """A plan, or something from this year or later: an encyclopedia article can say it and it
    can still be wrong by the time it is watched ("scheduled for 2026", first Venus render,
    2026-12-05, when the maker's own date was "to be confirmed")."""
    year = (today or dt.date.today()).year
    return bool(_PLAN.search(sentence)) or any(
        year <= int(y) <= year + 30 for y in re.findall(r"\b(20\d\d)\b", sentence))


def _words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", str(text).lower().replace(",", ""))
            if len(w) > 3 or w.isdigit()}


def excerpts(source: str, about: str, budget: int = EXCERPT_CHARS) -> str:
    """The paragraphs of the source that share the most words with `about`, in article order.
    The old check read only the first 12,000 characters, so a true fact from a later section
    was called unsupported."""
    paras = [p.strip() for p in str(source or "").split("\n") if p.strip()]
    if sum(len(p) + 1 for p in paras) <= budget:
        return "\n".join(paras)
    want = _words(about)
    score = {i: sum(3 if w.isdigit() else 1 for w in want & _words(p)) for i, p in enumerate(paras)}
    picked, used = [], 0
    for i in [0] + sorted(range(1, len(paras)), key=lambda i: (-score[i], i)):
        if used + len(paras[i]) + 1 <= budget:
            picked.append(i)
            used += len(paras[i]) + 1
    return "\n".join(paras[i] for i in sorted(picked))


def verdicts(batch: list[str], source: str, asker) -> list[str] | None:
    """One verdict per sentence, matched by NUMBER (matching by text lost verdicts whenever the
    model re-typed a space). None when the verifier did not answer at all."""
    numbered = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(batch))
    d = asker(
        "Check each numbered sentence of a documentary script against the SOURCE.\n"
        "supported: every fact in it (name, number, date, cause, event) is stated in the source or "
        "follows directly from it.\n"
        "no_claim: a question, a transition, an address to the viewer, or an interpretation that "
        "adds no new fact.\n"
        "unsupported: it states a fact the source does not contain.\n"
        "contradicted: the source says otherwise.\n"
        "Be strict about these. A cause must be the cause the source gives: if the source says X "
        "causes A and Y causes B, then 'X causes B' is contradicted. A size comparison, or a "
        "claim about what an old object can still do today, is a fact: unsupported unless the "
        "source says it.\n"
        'Return ONLY JSON {"results":[{"n":1,"verdict":"supported|no_claim|unsupported|contradicted"}]} '
        "with one entry per sentence.\n\n"
        f"SENTENCES:\n{numbered}\n\nSOURCE:\n{excerpts(source, ' '.join(batch))}")
    if not isinstance(d, dict) or not isinstance(d.get("results"), list):
        return None
    got = {}
    for r in d["results"]:
        try:
            got[int(r["n"])] = str(r["verdict"]).strip().lower()
        except (KeyError, TypeError, ValueError):
            continue
    return [got.get(i + 1, "unverified") for i in range(len(batch))]


def check_sentences(items: list[str], source: str, asker=None, cache: dict | None = None) -> tuple:
    """({sentence: verdict}, answered). A sentence with no answer is 'unverified'; a dated one
    is 'dated' whatever the source says."""
    asker = asker or vision.ask
    cache = {} if cache is None else cache
    todo = [s for s in dict.fromkeys(items) if s not in cache]
    answered = True
    batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]
    with ThreadPoolExecutor(max_workers=vision.WORKERS) as pool:
        results = list(pool.map(lambda b: verdicts(b, source, asker), batches))
    for batch, got in zip(batches, results):
        if got is None:
            answered = False
            continue
        cache.update(zip(batch, got))
    return {s: "dated" if dated(s) else cache.get(s, "unverified") for s in items}, answered


def prune_script(script: dict, source: str, asker=None, cache: dict | None = None) -> tuple:
    """Remove every spoken sentence the source does not support. Returns (script, report).
    With no source or no verifier the script is returned unchanged and report['verified'] is
    False, which the release gate reads as 'stays private'."""
    per_scene = [sentences(sc.get("narration", "")) for sc in script.get("scenes") or []]
    flat = [s for group in per_scene for s in group]
    report = {"checked": len(flat), "removed": [], "verified": False, "share_removed": 0.0}
    if not str(source or "").strip() or not flat:
        report["why"] = "no source text" if flat else "no narration"
        return script, report
    got, answered = check_sentences(flat, source, asker, cache)
    if not answered:
        report["why"] = "verifier did not answer"
        return script, report
    scenes = []
    for sc, group in zip(script["scenes"], per_scene):
        keep = [s for s in group if got[s] in GOOD]
        report["removed"] += [s for s in group if got[s] not in GOOD]
        if keep:
            scenes.append(dict(sc, narration=" ".join(keep)))
    report["share_removed"] = round(len(report["removed"]) / len(flat), 3)
    if len(scenes) < 3 or report["share_removed"] > MAX_REMOVED_SHARE:
        report["why"] = "too much of the script is unsupported"
        return script, report
    for i, sc in enumerate(scenes, 1):
        sc["scene_num"] = i
    report["verified"] = True
    return dict(script, scenes=scenes), report


def check_packaging(script: dict, source: str, asker=None) -> list[str]:
    """Title and thumbnail words the source does not support (non-empty = stays private).
    Unsupported sentences of the description's first paragraph are simply removed."""
    head = [str(script.get(k) or "").strip() for k in ("title", "thumb_text")]
    head = [h for h in head if h]
    desc = str(script.get("description") or "")
    first, sep, rest = desc.partition("\n\n")
    parts = sentences(first)
    got, answered = check_sentences(head + parts, source, asker)
    if not answered:
        return ["packaging could not be verified"]
    if parts:
        script["description"] = " ".join(p for p in parts if got[p] in GOOD) + sep + rest
    return [h for h in head if got[h] not in GOOD]


# ------------------------------------------------------------------ repair before the gates
REPAIR_ROUNDS = 2
REPAIR_BATCH = 10             # sentences per writer call: the answer must stay short


def _rewrites(batch: list[tuple], source: str, writer) -> dict:
    """{sentence: replacement} for [(sentence, verdict)]; "" = drop it. A missing or malformed
    answer leaves the sentence out, so the gates still see the original."""
    numbered = "\n".join(f"{i + 1}. [{v}] {s}" for i, (s, v) in enumerate(batch))
    d = writer(
        "A fact-checker refused these sentences of a documentary script: the SOURCE does not state "
        "them, or they carry a date that will age. Rewrite each one so that EVERY fact in it (name, "
        "number, date, cause, comparison) is stated in the SOURCE. Say less rather than guess. Keep "
        "it one spoken sentence, in your own words, never copied from the source. If the source has "
        "nothing for it, return an empty string.\n"
        "An item that starts with TITLE: is the video's title: return a new title of at most 70 "
        "characters. One that starts with THUMB: is the thumbnail text: return 2-4 words. Every "
        "number in those two must be in the source, and neither may be empty.\n"
        'Return ONLY JSON {"rewrites":[{"n":1,"text":"..."}]}\n\n'
        f"SENTENCES:\n{numbered}\n\nSOURCE:\n{excerpts(source, ' '.join(s for s, _ in batch), 9000)}",
        max_tokens=4096, temperature=0.2)
    out = {}
    rows = d.get("rewrites") if isinstance(d, dict) else None
    for r in rows if isinstance(rows, list) else []:
        try:
            i = int(r["n"]) - 1
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= i < len(batch) and isinstance(r.get("text"), str):
            text = re.sub(r"^(?:TITLE|THUMB):\s*", "", " ".join(r["text"].split()))
            out[batch[i][0]] = re.sub(r"^\[\w+\]\s*", "", text)
    return out


def _states(sentence: str, claims) -> bool:
    """The sentence is where one of these refused claims was spoken. PURE."""
    have = _words(sentence)
    return any(w and len(w & have) >= 0.6 * len(w) for w in map(_words, claims))


def repair_script(script: dict, writer, asker=None, rounds: int = REPAIR_ROUNDS,
                  refused=()) -> tuple:
    """Order 1225e: ask the writer to correct what the source does not support, BEFORE the gates.
    It decides nothing: the fact check, prune_script and check_packaging judge the result as
    before. `refused` = claims the fact gate just refused: the sentences that state them are
    corrected whatever the sentence check says. Any failure returns the script as it was.
    Returns (script, counts); counts["open"] = refused claims whose sentence was not found or is
    still there word for word (anything but 0 = the refusal stands)."""
    counts = {"flagged": 0, "rewritten": 0, "dropped": 0, "left": 0, "open": len(refused)}
    source = str(script.get("grounding") or "")
    if not source.strip():
        return script, counts
    try:
        from factverse import gates
        cache: dict = {}
        out = dict(script, scenes=[dict(sc) for sc in script.get("scenes") or []])
        spoken: dict = {}                    # refused claim -> the sentences that state it
        for n in range(rounds + 1):
            title, thumb = str(out.get("title") or "").strip(), str(out.get("thumb_text") or "").strip()
            flat = [s for sc in out["scenes"] for s in sentences(sc.get("narration", ""))]
            got, answered = check_sentences([x for x in (title, thumb) if x] + flat, source, asker, cache)
            if not answered:
                break
            if n == 0 and refused:
                spoken = {c: [s for s in got if _states(s, [c])] for c in refused}
                got.update({s: "unsupported" for group in spoken.values() for s in group})
            bad = [s for s in dict.fromkeys(flat) if got[s] not in GOOD]
            heads = [(f"{k}: {x}", got[x]) for k, x in (("TITLE", title), ("THUMB", thumb))
                     if x and got[x] not in GOOD]
            counts["left"] = len(bad) + len(heads)
            if n == 0:
                counts["flagged"] = counts["left"]
                if len(bad) > MAX_REMOVED_SHARE * len(flat):
                    # prune_script's own limit, on the script as it was WRITTEN: correcting a script
                    # that is mostly invented would walk it past that limit (cl-world proof, 25 Dec:
                    # 62 sentences refused, then "verified"). It goes to the gates as it is.
                    return script, counts
            if n == rounds or not counts["left"]:
                break
            todo = heads + [(s, got[s]) for s in bad]
            new: dict = {}
            for i in range(0, len(todo), REPAIR_BATCH):
                new.update(_rewrites(todo[i:i + REPAIR_BATCH], source, writer))
            t, h = new.pop(f"TITLE: {title}", ""), new.pop(f"THUMB: {thumb}", "")
            if t and len(t) <= 95:
                out["title"] = t
                counts["rewritten"] += 1
            if h and gates.thumb_fits(h):
                out["thumb_text"] = h
                counts["rewritten"] += 1
            if not new and not t and not h:
                break
            scenes = []
            for sc in out["scenes"]:
                kept = [new.get(s, s) for s in sentences(sc.get("narration", ""))]
                kept = [s for s in kept if s]
                if kept:
                    scenes.append(dict(sc, narration=" ".join(kept)))
            if len(scenes) < 3:
                break
            counts["rewritten"] += sum(1 for v in new.values() if v)
            counts["dropped"] += sum(1 for v in new.values() if not v)
            for i, sc in enumerate(scenes, 1):
                sc["scene_num"] = i
            out["scenes"] = scenes
        now = {str(out.get("title") or "").strip(), str(out.get("thumb_text") or "").strip()}
        now |= {s for sc in out["scenes"] for s in sentences(sc.get("narration", ""))}
        counts["open"] = sum(1 for c in refused if not spoken.get(c) or now & set(spoken[c]))
        return out, counts
    except Exception as e:  # noqa: BLE001 - a failed repair leaves the gates their original
        print(f"  ⚠️ source repair skipped ({type(e).__name__})")
        return script, {"flagged": 0, "rewritten": 0, "dropped": 0, "left": 0, "open": len(refused)}


def _word_count(script: dict) -> int:
    return sum(len(str(sc.get("narration", "")).split()) for sc in script.get("scenes") or [])


def prepare_script(script: dict, min_words: int, grow, asker=None) -> tuple:
    """The whole pre-render check: cut unsupported sentences, grow a script that got too
    short (and check what was added), then check title and thumbnail. Never raises."""
    source = str(script.get("grounding") or "")
    try:
        cache: dict = {}
        out, report = prune_script(script, source, asker, cache)
        if report["verified"] and _word_count(out) < 0.85 * min_words:
            grown = grow(out, min_words)
            if grown is not out:
                again, second = prune_script(grown, source, asker, cache)
                if second["verified"]:
                    out = again
                    report["removed"] += second["removed"]
                    report["checked"] = max(report["checked"] + len(second["removed"]),
                                            second["checked"])
        out = dict(out)
        report["unsupported_packaging"] = check_packaging(out, source, asker)
        return out, report
    except Exception as e:  # noqa: BLE001 — unverified means private, never a lost day
        return script, {"checked": 0, "removed": [], "verified": False, "share_removed": 0.0,
                        "unsupported_packaging": [], "why": f"check failed: {type(e).__name__}"}


# ------------------------------------------------------------------ frames
def frame_times(duration: float, n: int) -> list[float]:
    return [round((i + 0.5) * duration / n, 2) for i in range(n)] if duration > 0 else []


def _duration(path: str) -> float:
    try:
        r = subprocess.run([fv.FFPROBE or "ffprobe", "-v", "error", "-show_entries",
                            "format=duration", "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except Exception:  # noqa: BLE001
        return 0.0


def frame_qa(video: str, subject: str, n: int, work: Path, judge=None) -> dict:
    """`judge(paths, subject) -> [verdict or None]`."""
    judge = judge or vision.judge_frames
    work.mkdir(parents=True, exist_ok=True)
    times = frame_times(_duration(video), n)
    frames = []
    for i, t in enumerate(times):
        out = work / f"qa_{i:02d}.jpg"
        out.unlink(missing_ok=True)
        subprocess.run([fv.FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i",
                        str(video), "-frames:v", "1", "-vf", "scale=768:-2", str(out)],
                       capture_output=True, timeout=120)
        frames.append((t, out))
    made = [str(f) for _, f in frames if f.exists()]
    verdict = dict(zip(made, judge(made, subject)))
    got = [verdict.get(str(f)) for _, f in frames]
    res = {"video": str(video), "frames": n, "judged": 0, "off_topic": [], "cut_text": []}
    for (t, _), v in zip(frames, got):
        if v is None:
            continue
        res["judged"] += 1
        if not v["on_topic"] and not v["card"]:
            res["off_topic"].append({"t": t, "shows": v["shows"]})
        if v["cut_text"]:
            res["cut_text"].append({"t": t, "shows": v["shows"]})
    return res


def qa_reasons(qa: dict | None, kind: str) -> list[str]:
    """Why a video may not go public on its pictures; [] = pass."""
    if not qa:
        return ["no frame check"]
    limit = LONG_MAX_OFF if kind == "long" else SHORT_MAX_OFF
    out = []
    if qa["judged"] < qa["frames"] or not qa["frames"]:
        out.append(f"only {qa['judged']} of {qa['frames']} frames judged")
    if len(qa["off_topic"]) > limit:
        out.append(f"{len(qa['off_topic'])} of {qa['frames']} frames off topic (limit {limit})")
    if qa["cut_text"]:
        out.append(f"{len(qa['cut_text'])} frame(s) with cut-off text")
    return out


# ------------------------------------------------------------------ the run's record
def build_record(script: dict, claims: dict | None, conf: dict, long_url: str, video: str,
                 short_files: list, hooks: list, boards: dict) -> dict:
    """PURE. `short_files` is [(url, file, index)]; `boards` maps a board Short's file to its
    own fact report (clone_short)."""
    from factverse import learn
    title = str(script.get("title") or "")
    source = str(script.get("source_url") or "")
    article = source.rsplit("/", 1)[-1].replace("_", " ") if "/wiki/" in source else ""
    shorts = []
    for url, path, i in short_files:
        entry = {"id": learn.video_id(url), "url": url, "file": str(path),
                 "hook": str(hooks[i]) if i < len(hooks) else "", "kind": "crop"}
        board = (boards or {}).get(str(path))
        if board:
            entry.update(kind="board", claims=board)
        shorts.append(entry)
    narration = [str(sc.get("narration") or "") for sc in script.get("scenes") or []]
    return {"title": title, "source_url": source, "narration": narration,
            "subject": f"{title} (source article: {article})" if article else title,
            "grounding": str(script.get("grounding") or ""), "claims": claims or {},
            "routing": str((conf or {}).get("routing") or ""),
            "long": {"id": learn.video_id(long_url), "url": long_url, "file": str(video)},
            "shorts": shorts}


def record_run_files(*args) -> Path | None:
    """Called after the upload: it may never raise."""
    try:
        return write_record(build_record(*args))
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ gate record not built ({type(e).__name__}) — the video stays private")
        return None


def write_record(record: dict, out_dir: Path | None = None) -> Path | None:
    """output/<channel>/gate/<video id>.json. Called after the upload, so it may never raise."""
    try:
        d = out_dir or (fv.OUTPUT / "gate")
        d.mkdir(parents=True, exist_ok=True)
        path = d / f"{record['long']['id']}.json"
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        return path
    except Exception as e:  # noqa: BLE001
        print(f"  ⚠️ gate record not written ({type(e).__name__}) — the video stays private")
        return None
