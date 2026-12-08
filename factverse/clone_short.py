"""v3-CL.6 (spec rows 19-22): the clone's second Short is a BOARD explainer — the OpenMAIC
idea ported from branch feat/maic-explainers: a question, a drawn board whose steps appear on
the words that speak them, and a check question at the end. factverse/explainer.py and
assets/explainer/ are byte-identical copies of that branch's files.

Every spoken sentence and every board label is checked against the video's source. Anything
unsupported, or any failure, returns None and the run keeps a second cut of the long video.
"""
from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

from factverse import captions, cinematic, clone_gate, explainer, llm, pace
from factverse import config as fv

MIN_SPOKEN, MAX_SPOKEN = 55, 140          # words after the check (the writer is asked 90-110)
TRIES = 3
KICKER = "HOW IT WORKS"
CAPTION_MARGIN_V = 380                    # captions sit below the board (it ends at y=1400)


def subject(script: dict) -> str:
    """growth C4 (`shorts_name_subject`): what this Short is about, or "" (switch off)."""
    if not fv.flag("shorts_name_subject", False):
        return ""
    from factverse import shorts            # imported late: shorts pulls in the engine
    return shorts.subject_of(script)


def prompt(title: str, grounding: str, name: str = "") -> str:
    return f"""Write one vertical learning Short for a documentary titled "{title}".
It answers ONE concrete how or why question from the SOURCE with a drawn board.

Rules:
- Every fact, name, date and number MUST be stated in the SOURCE. Never add one.
- Say it in your own words, in short spoken sentences. Never copy a sentence from the SOURCE.
- narration: 100-120 words. Start with the question. Explain the steps in order. End with a
  short check question the viewer can answer ("Which step ...?").
- Nothing about plans, schedules or future missions.{_name_rule(name)}
- A number may appear in title, label or detail only if the narration says that same number
  in digits. Simplest: put no numbers there.
- title: the board's headline, at most 6 words.
- steps: 3 to 5. label at most 4 words, detail at most 10 words, cue = 2 consecutive words
  copied exactly from the narration where that step is first said.

Return ONLY JSON:
{{"title":"...","narration":"...","steps":[{{"label":"...","detail":"...","cue":"..."}}]}}

SOURCE:
{grounding[:9000]}"""


def _name_rule(name: str) -> str:
    return (f'\n- The first sentence of narration names "{name}": a viewer who hears only that\n'
            "  sentence knows what the Short is about." if name else "")


def check(raw, grounding: str, asker=None) -> tuple:
    """(board, narration, report). board is None when anything is not supported."""
    report = {"checked": 0, "removed": [], "verified": False}
    if not isinstance(raw, dict):
        return None, "", dict(report, why="no JSON")
    board = explainer.normalize(dict(raw, kind="steps"), max_steps=explainer.MAX_STEPS_V)
    said = clone_gate.sentences(raw.get("narration") if isinstance(raw.get("narration"), str) else "")
    if not board or not said:
        return None, "", dict(report, why="board or narration missing")
    labels = [board["title"]] + [f"{s['label']}: {s['detail']}".rstrip(": ") for s in board["steps"]]
    got, answered = clone_gate.check_sentences(said + labels, grounding, asker)
    report["checked"] = len(said) + len(labels)
    if not answered:
        return None, "", dict(report, why="verifier did not answer")
    bad_labels = [t for t in labels if got[t] not in clone_gate.GOOD]
    if bad_labels:
        return None, "", dict(report, removed=bad_labels, why="a board label is not supported")
    report["removed"] = [s for s in said if got[s] not in clone_gate.GOOD]
    narration = " ".join(s for s in said if got[s] in clone_gate.GOOD)
    if not MIN_SPOKEN <= len(narration.split()) <= MAX_SPOKEN:
        return None, "", dict(report, why=f"{len(narration.split())} supported words")
    if not explainer.numbers_ok(board, narration):
        return None, "", dict(report, why="a number on the board is not spoken")
    if not cues_in_order(board, narration):
        return None, "", dict(report, why="a step's cue is not spoken in order")
    report["verified"] = True
    return board, narration, report


def _toks(text: str) -> list[str]:
    return [t.strip(".'") for t in explainer._norm_words(text) if t.strip(".'")]


def cues_in_order(board: dict, narration: str) -> bool:
    """Every step's cue is spoken, in step order, before the closing question. A step whose
    cue is missing is revealed on the even fallback slot, and the last slot is the board's
    end: in bPnOu3z8KpM (2026-12-05) step 4's cue was in a sentence the check had cut, so
    the fourth box appeared only as the Short ended. PURE."""
    said = clone_gate.sentences(narration)
    if len(said) > 1 and said[-1].endswith("?"):
        said = said[:-1]                     # the check question repeats step words
    toks, pos = _toks(" ".join(said)), 0
    for s in board.get("steps") or []:
        cue = _toks(s.get("cue", ""))
        if not cue:
            return False
        hit = next((i for i in range(pos, len(toks) - len(cue) + 1)
                    if toks[i:i + len(cue)] == cue), None)
        if hit is None:
            return False
        pos = hit + len(cue)
    return True


def _copied(narration: str, grounding: str) -> bool:
    """The long video's own rule against reading the article out (imported late: the
    pipeline imports this module)."""
    from factverse import ai_pipeline as ap
    return ap.verbatim_overlap(narration, grounding) > ap.MAX_OVERLAP


def mux_args(board_mp4: str, voice: str, ass_name: str, length: float, out: str,
             look: str = "") -> list:
    """PURE. Run with cwd = the folder holding the .ass file. `look` (cinematic
    grade/vignette/grain, never a letterbox) goes under the captions."""
    return [fv.FFMPEG or "ffmpeg", "-y", "-loglevel", "error", "-i", str(board_mp4),
            "-i", str(voice), "-filter_complex",
            f"[0:v]{look + ',' if look else ''}ass={ass_name}[v];[1:a]apad,atrim=0:{length:.3f}[a]",
            "-map", "[v]", "-map", "[a]", "-t", f"{length:.3f}", "-c:v", "libx264",
            "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", str(out)]


def _render(board: dict, narration: str, kicker: str = KICKER) -> tuple:
    tmp = fv.TEMP / "learning_short"
    tmp.mkdir(parents=True, exist_ok=True)
    voice = tmp / "voice.mp3"
    words = captions.synth_with_words(narration, fv.VOICE,
                                      pace.edge_rate(fv.RATE, pace.pace()), str(voice))
    probe = subprocess.run([fv.FFPROBE or "ffprobe", "-v", "error", "-show_entries",
                            "format=duration", "-of", "csv=p=0", str(voice)],
                           capture_output=True, text=True, timeout=60)
    length = round(float(probe.stdout.strip()) + 0.6, 3)
    reveals = explainer.reveal_times(board, length, words, 0.0)
    clip = explainer.render(board, length, str(tmp / "board.mp4"), reveals, vertical=True,
                            kicker=kicker)
    if not clip or not words:
        return None, ""
    captions.build_ass(words, str(tmp / "learn.ass"), play_w=1080, play_h=1920, fontsize=66,
                       max_words=3, margin_v=CAPTION_MARGIN_V)
    out = fv.SHORTS / f"short_board_{dt.datetime.now():%Y%m%d_%H%M%S}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    look = cinematic.short_look(cinematic.current())
    args = mux_args(clip, voice, "learn.ass", length, out, look)
    if look:
        args = fv.gpu_args(args)
    r = subprocess.run(args, cwd=str(tmp), capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not out.exists() or out.stat().st_size < 10000:
        print(f"  ↻ board Short mux failed: {(r.stderr or '')[-200:]}")
        return None, ""
    return str(out), " ".join(str(w[2]) for w in words)


def make(script: dict, asker=None) -> dict | None:
    """{"path", "hook", "window", "report"} or None. Never raises."""
    try:
        grounding = str(script.get("grounding") or "")
        if not grounding:
            return None
        why, name = "", subject(script)
        for _ in range(TRIES):
            raw = llm.generate_json(prompt(str(script.get("title") or ""), grounding, name),
                                    max_tokens=2048, temperature=0.4)
            board, narration, report = check(raw, grounding, asker)
            if board and _copied(narration, grounding):
                board, report = None, dict(report, why="narration copies the source")
            if board:
                break
            why = report.get("why", "")
            print(f"  ↻ board Short draft refused: {why} {report['removed'][:2]}")
        else:
            print(f"  ↻ no board Short today ({why}) — keeping a second cut instead")
            return None
        # the board's top line is the first thing on screen: the subject, when we have it
        path, window = (_render(board, narration, name.upper()) if name
                        else _render(board, narration))
        if not path:
            return None
        first = clone_gate.sentences(narration)[0]
        hook = first if first.endswith("?") and len(first) <= 80 else board["title"]
        if name:
            from factverse import shorts
            hook = shorts.name_subject(hook, name)
        print(f"    ✅ board Short {Path(path).name}")
        return {"path": path, "hook": hook, "window": window, "report": report}
    except Exception as e:  # noqa: BLE001 — a bonus Short must never cost the run
        print(f"  ↻ board Short failed: {type(e).__name__}: {str(e)[:160]}")
        return None
