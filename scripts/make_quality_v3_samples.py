"""
Proof renders for spec docs/spec/ai-pulse-quality-v3.md. Nothing is uploaded, no state or
ledger file is written. Topic: how RAG works (scripts/quality_v3_fixture.py).

  py -3 scripts/make_quality_v3_samples.py long    -> output/quality_v3/sample_long.mp4
  py -3 scripts/make_quality_v3_samples.py short   -> output/quality_v3/sample_short.mp4

Both run with quality_v3 ON and the text check STRICT (a text box under the minimum size,
over two lines or overflowing raises and the sample fails). The voice is the cached raw
Chatterbox narration from `quality_v3_fixture.py voice` when it exists, else edge Emma
(the CI fallback); the pipeline's voice polish runs on either.

long: the REAL _render_longform path (voice polish -> whisper timings -> diagram placement
-> step5_build with eased crossfades -> caption text check -> lower third -> sting), with
the footage injected per scene: phone-readable stills of the page each scene talks about,
with camera moves (push-in + cursor) - Wikipedia's RAG article, the 2020 RAG paper and the
2023 "Lost in the Middle" paper. No Pexels or Gemini key on this machine.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

os.environ.update({"QUALITY_V3": "1", "EXPLAINERS": "1", "BRAND_PACK": "1", "REALISM": "1",
                   "CAMERA_MOVES": "1", "TRANSITIONS": "1"})
os.environ.setdefault("RECOVERY_COHORT", "0")
os.environ.setdefault("PILOT_A", "0")

from factverse import config as fv          # noqa: E402
import quality_v3_fixture as fx             # noqa: E402

OUT = fv.OUTPUT / "quality_v3"
WIKI = "https://en.wikipedia.org/wiki/Retrieval-augmented_generation"
PAPER = "https://arxiv.org/abs/2005.11401"
LITM = "https://arxiv.org/abs/2307.03172"
# which page each scene shows (scene 3 is replaced by the diagram)
SCENE_PAGES = [WIKI, PAPER, WIKI, WIKI, LITM, WIKI, PAPER]
CLIP_S = 8.0          # one still's camera-move clip; a scene gets enough of them that its
                      # equal share never exceeds this (step5_build cuts, never loops)
EST_WPS = 3.4         # spec "Voice v2": pooled Chatterbox pace, only used to size the clip count


def _cached(name: str) -> str | None:
    p = fx.CACHE / f"voice_{name}_raw.wav"
    return str(p) if p.exists() and p.stat().st_size > 10000 else None


def _page_stills(url: str, d: Path, seconds: float) -> list[str]:
    from factverse import screencap
    d.mkdir(parents=True, exist_ok=True)
    stills, _shot = screencap._shoot_pages([url], str(d), seconds)
    return stills


def _scene_clips(script: dict) -> list:
    """Per scene: k camera-move clips of that scene's page, k sized from its word count."""
    from factverse import camera
    tmp = fv.TEMP / "qv3_pages"
    shutil.rmtree(tmp, ignore_errors=True)
    stills = {u: _page_stills(u, tmp / str(i), 90.0) for i, u in enumerate(dict.fromkeys(SCENE_PAGES))}
    used = {u: 0 for u in stills}
    clips = []
    for i, sc in enumerate(script["scenes"]):
        est = len(sc["narration"].split()) / EST_WPS + 0.5
        k = max(1, math.ceil(est / (CLIP_S - 0.5)))
        url = SCENE_PAGES[i]
        mine = []
        for j in range(k):
            pool = stills[url]
            if not pool:
                raise SystemExit(f"no stills for {url}")
            png = pool[used[url] % len(pool)]
            used[url] += 1
            dst = str(tmp / f"scene{i}_{j}.mp4")
            if not camera.render_moves([png], CLIP_S, dst):
                raise SystemExit(f"camera move failed for {png}")
            mine.append(dst)
        clips.append(mine)
        print(f"  scene {i + 1}: {k} clip(s) of {url}")
    return clips


def long_sample() -> int:
    from factverse import ai_pipeline as ap
    from factverse import flowanim
    script = json.loads(json.dumps(fx.LONG))
    narration = fx.narration_of(script)
    clips = _scene_clips(script)
    ap.eng.step3_download = lambda s: clips
    raw = _cached("long")
    if raw:
        ap.synthesize_voice = lambda n, s=None: (raw, None)
    ap.l2.inject = lambda video, at, cold_open=True: (video, {})          # no L2 batch use
    ap.record_run = lambda **k: print("  (record_run skipped in sample)", k.get("status"))
    ap.mark_failed = lambda *a, **k: None
    ap._make_extras = lambda *a, **k: (None, [])                          # no thumbnail/Shorts
    # the sample is strict: a diagram that fails the text check fails the sample
    real_render = flowanim.render
    flowanim.render = lambda *a, **k: real_render(*a, **{**k, "strict": True,
                                                          "report_out": str(OUT / "long_diagram_text.json")})
    placed = {}
    real_place = flowanim.place
    flowanim.place = lambda *a: placed.setdefault("r", real_place(*a))
    real_check = ap.check_captions

    def strict_captions(ass, words):
        from factverse import captions, textcheck
        out = real_check(ass, words)
        textcheck.enforce(textcheck.check_ass(out, int(fv.VIDEO_W), int(fv.VIDEO_H)) + textcheck.check_ass_band(out, int(fv.VIDEO_H), captions.BAND_ALPHA, captions.band_top_px(int(fv.VIDEO_H))), "long captions (size, band, contrast)", True)
        return out
    ap.check_captions = strict_captions
    OUT.mkdir(parents=True, exist_ok=True)
    res = ap._render_longform(script, narration, "evergreen")
    if not res:
        print("render failed")
        return 1
    if not placed.get("r"):
        print("the diagram was not placed")
        return 1
    dst = OUT / "sample_long.mp4"
    shutil.copy2(res["video"], dst)
    meta = {"video": str(dst), "audio_dur": res["audio_dur"], "durs": res["durs"],
            "starts": res["starts"], "intro_shift": res["intro_shift"], "diagram": placed["r"],
            "voice": "chatterbox (cached raw) + polish" if raw else f"edge {fv.VOICE} {fv.RATE} + polish",
            "description": ap._validate_script(json.loads(json.dumps(fx.LONG)), fx.LONG["title"],
                                               fx.LONG["source_url"])["description"]}
    (OUT / "sample_long.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("SAMPLE:", dst)
    return 0


def short_sample() -> int:
    from factverse import ai_pipeline as ap
    from factverse import brandpack, camera, captions, flowanim, textcheck, voicepolish
    from factverse import sounddesign as sd
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = fv.TEMP / "qv3_short"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    raw = _cached("short")
    voice, edge_words = (raw, None) if raw else ap.synthesize_voice(fx.SHORT["narration"], {})
    if not voice:
        print("voice failed")
        return 1
    voice = voicepolish.polish(voice, str(tmp / "voice.wav")) or voice
    words = captions.correct_words(captions.transcribe_words(voice) or edge_words or [],
                                   fx.SHORT["narration"])
    ff, fp = fv.FFMPEG or "ffmpeg", fv.FFPROBE or "ffprobe"
    adur = float(subprocess.run([fp, "-v", "error", "-show_entries", "format=duration", "-of",
                                 "csv=p=0", voice], capture_output=True, text=True).stdout.strip())
    board = flowanim.normalize(fx.SHORT["board"], vertical=True)
    length = round(adur + 0.5, 3)
    reveals = flowanim.reveal_times(board, length, words, 0.0)
    clip = flowanim.render(board, length, str(tmp / "board.mp4"), reveals, vertical=True,
                           kicker=fx.SHORT["kicker"], strict=True,
                           report_out=str(OUT / "short_diagram_text.json"))
    end = brandpack.end_card(str(tmp / "end.mp4"), vertical=True)
    if not clip or not end:
        print("board or end card failed")
        return 1
    ass = captions.build_ass(words, str(tmp / "captions.ass"), play_w=1080, play_h=1920,
                             fontsize=66, max_words=3, margin_v=380, box=True,
                             max_gap=captions.PHRASE_GAP)
    textcheck.enforce(textcheck.check_ass(ass, 1080, 1920, vertical=True), "short captions", True)
    eng = ap.eng
    total = length + brandpack.END_S
    bed = eng.pick_bed(eng.bed_tracks(), 0)
    sfx = sd.sfx_track([r for r in reveals if isinstance(r, (int, float))], length, str(tmp / "sfx.wav"))
    ins = ["-i", str(tmp / "board.mp4"), "-i", voice, "-i", str(tmp / "end.mp4")]
    bed_l = sfx_l = None
    if bed:
        ins += ["-i", bed]
        bed_l = f"{len(ins) // 2 - 1}:a"
    if sfx:
        ins += ["-i", sfx]
        sfx_l = f"{len(ins) // 2 - 1}:a"
    xd = eng.SMOOTH_XFADE_S
    # board (captions burned) dissolves into the end card with the eased crossfade
    graph = (f"[0:v]ass=captions.ass,setpts=PTS-STARTPTS,fps=30,format=yuv420p,settb=AVTB[bv];"
             f"[2:v]setsar=1,setpts=PTS-STARTPTS,fps=30,format=yuv420p,settb=AVTB,"
             f"tpad=start_mode=clone:start_duration={xd}[ev];"
             f"[bv][ev]xfade=transition=custom:expr='{eng.EASE_EXPR}':duration={xd}:"
             f"offset={length - xd:.3f},{camera.GRADE_VF}[v];"
             f"[1:a]apad,atrim=0:{total:.3f}[vpad];"
             + sd.duck_graph("vpad", bed_l, sfx_l, total))
    out = OUT / "sample_short.mp4"
    r = subprocess.run([ff, "-y", "-loglevel", "error", *ins, "-filter_complex", graph,
                        "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "libx264", "-preset",
                        "fast", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                        "-movflags", "+faststart", str(out)], cwd=str(tmp), capture_output=True, text=True,
                       timeout=900)
    if r.returncode != 0:
        print("mux failed:", r.stderr[-600:])
        return 1
    (OUT / "sample_short.json").write_text(json.dumps(
        {"video": str(out), "voice_seconds": adur, "board_seconds": length, "total_seconds": round(total, 2),
         "reveals": reveals, "voice": "chatterbox (cached raw) + polish" if raw else
         f"edge {fv.VOICE} {fv.RATE} + polish", "words": len(words)}, indent=2), encoding="utf-8")
    print("SAMPLE:", out)
    return 0


if __name__ == "__main__":
    what = (sys.argv[1:] or [""])[0]
    if what == "long":
        raise SystemExit(long_sample())
    if what == "short":
        raise SystemExit(short_sample())
    print(__doc__)
