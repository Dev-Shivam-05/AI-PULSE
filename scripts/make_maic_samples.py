"""
Proof renders for spec docs/spec/ai-pulse-maic.md. Nothing is uploaded, no state or
ledger file is written.

  py -3 scripts/make_maic_samples.py long  [clips_dir | capture]
      A news-format long-form through the REAL render path (_render_longform):
      voice (config default) -> whisper timings -> explainer.place -> step5_build ->
      captions -> lower third -> brand sting. The script is a fixture written from
      the RemoveMacAI README (no LLM key on this machine); the footage is AI Pulse's
      own screen recording of that README (no Pexels key either).
  py -3 scripts/make_maic_samples.py short
      A 45-60 s vertical "AI hack" learning Short: the explainer board in 1080x1920,
      the same voice, karaoke captions, the brand end card.

Run ONE at a time (each launches Chromium + ffmpeg). Outputs: output/maic/.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import os  # noqa: E402
os.environ.setdefault("RECOVERY_COHORT", "0")     # the sample shows the full brand pack
os.environ.setdefault("PILOT_A", "0")

from factverse import config as fv                 # noqa: E402

OUT = fv.OUTPUT / "maic"

NEWS = {
    "format": "news", "title": "RemoveMacAI turns off Apple Intelligence, and undoes it",
    "source_url": "https://github.com/omlahore/RemoveMacAI",
    "signal_title": "omlahore/RemoveMacAI",
    "explainer": {
        "scene_num": 4, "kind": "steps", "title": "How every change is undone",
        "steps": [
            {"label": "Locked settings", "detail": "go in one profile you approve", "cue": "locked settings"},
            {"label": "Other settings", "detail": "old value saved in a journal first", "cue": "every other setting"},
            {"label": "Undo", "detail": "puts back exactly the old value", "cue": "undo reads"}]},
    "scenes": [
        {"scene_num": 1, "narration": "If you would rather your Mac did not run Apple Intelligence, a free, "
         "open source app called RemoveMacAI turns it off, along with analytics, ads and pop ups. And every "
         "change it makes can be undone."},
        {"scene_num": 2, "narration": "RemoveMacAI is on GitHub under the MIT licence. It is a native Mac app "
         "plus a command line tool, and its own README calls it a way to debloat macOS."},
        {"scene_num": 3, "narration": "Installing it is one line in Terminal. The script downloads the latest "
         "release, checks its SHA-256 checksum, and puts the app in your Applications folder."},
        {"scene_num": 4, "narration": "So how can every change be undone? It works in three steps. First, "
         "locked settings go into one configuration profile that you approve in System Settings, and removing "
         "that profile undoes all of them. Second, for every other setting, it records the previous value in "
         "a journal file before it writes anything. Third, undo reads that journal and puts back exactly the "
         "old value."},
        {"scene_num": 5, "narration": "Apple's AI models are removed through Apple's own asset service, and "
         "storage cleanup moves files to the Trash, so nothing is gone until you empty it."},
        {"scene_num": 6, "narration": "System Integrity Protection stays on, nothing under the System folder "
         "is modified, and the project says the app collects no data."},
        {"scene_num": 7, "narration": "What it will not do is delete Apple's built in apps. Those live on the "
         "sealed system volume, and the README warns that removing them needs System Integrity Protection "
         "turned off."},
        {"scene_num": 8, "narration": "If you want Apple Intelligence off with a clean way back, it is worth a "
         "look. Read the undo section before you run it."}],
}

HACK = {
    "title": "Find where the AI is guessing", "kicker": "AI HACK",
    "narration": ("Here is a ten second habit that shows you exactly where a chatbot is guessing. "
                  "Step one. Get your answer the way you normally would. "
                  "Step two. Ask it, which three parts of this are you least sure about, and why? "
                  "Step three. Check only those parts, or ask it to show a source for each one. "
                  "Here is why it works. A chatbot sounds just as confident when it is guessing as when "
                  "it knows, so you cannot tell the difference from the tone. When you ask it to rank "
                  "its own doubts, the weak spots usually come up first. For example, ask for a travel "
                  "plan, then ask what it is least sure about. It will often point at opening hours and "
                  "prices, which are exactly the things that change. "
                  "So you stop re-reading the whole answer, and you fix just the weak spots. "
                  "It works the same way in ChatGPT, Gemini and Claude. "
                  "Save this for the next time an answer sounds a little too confident."),
    "board": {"kind": "steps", "title": "Find where the AI is guessing",
              "steps": [{"label": "Get the answer", "detail": "the way you normally would", "cue": "step one"},
                        {"label": "Ask what is shaky", "detail": "which three parts are you least sure about?",
                         "cue": "step two"},
                        {"label": "Check only those", "detail": "or ask for a source for each one",
                         "cue": "step three"},
                        {"label": "Why it works", "detail": "a guess sounds as confident as a fact",
                         "cue": "why it works"},
                        {"label": "Try a travel plan", "detail": "it flags opening hours and prices",
                         "cue": "for example"},
                        {"label": "Fix the weak spots", "detail": "in ChatGPT, Gemini or Claude",
                         "cue": "so you stop"}]},
}


def _clips(clips_dir: Path, n: int) -> list:
    found = sorted(clips_dir.glob("piece_*.mp4"))
    if not found:
        raise SystemExit(f"no piece_*.mp4 in {clips_dir}")
    return [[str(found[i % len(found)])] for i in range(n)]


def _captured(script: dict) -> list:
    """MAIC.1b: the page footage the way the readable path makes it - phone-readable
    stills of the README with camera moves (push-in + cursor), cut per scene."""
    from factverse import screencap
    os.environ["RECOVERY_COHORT"] = "1"          # readable stills ride this switch
    try:
        cap = screencap.capture(script)
    finally:
        os.environ["RECOVERY_COHORT"] = "0"
    if not cap:
        raise SystemExit("capture failed")
    return cap["scene_clips"]


def long_sample(clips_dir: Path) -> int:
    from factverse import ai_pipeline as ap
    script = json.loads(json.dumps(NEWS))
    narration = " . . . ".join(s["narration"] for s in script["scenes"])
    if str(clips_dir) == "capture":
        clips = _captured(script)
        ap.eng.step3_download = lambda s: clips
    else:
        ap.eng.step3_download = lambda s: _clips(clips_dir, len(s["scenes"]))
    ap.l2.inject = lambda video, at, cold_open=True: (video, {})          # no L2 batch use
    ap.record_run = lambda **k: print("  (record_run skipped in sample)", k.get("status"))
    ap.mark_failed = lambda *a, **k: None
    ap._make_extras = lambda *a, **k: (None, [])                          # no thumbnail/Shorts
    res = ap._render_longform(script, narration, "news")
    if not res:
        print("render failed")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    dst = OUT / "sample_news_explainer.mp4"
    shutil.copy2(res["video"], dst)
    meta = {"video": str(dst), "audio_dur": res["audio_dur"], "durs": res["durs"],
            "starts": res["starts"], "intro_shift": res["intro_shift"],
            "voice": fv.VOICE, "rate": fv.RATE, "provider": fv.TTS_PROVIDER}
    (OUT / "sample_news_explainer.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("SAMPLE:", dst)
    return 0


def short_sample() -> int:
    from factverse import brandpack, captions
    from factverse import explainer as ex
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = fv.TEMP / "learning_short"
    tmp.mkdir(parents=True, exist_ok=True)
    from factverse import ai_pipeline as ap
    reuse = fv.TEMP / "voice.wav"
    if os.environ.get("MAIC_REUSE_VOICE") == "1" and reuse.exists():   # re-mux only
        voice, edge_words = str(reuse), None
    else:
        voice, edge_words = ap.synthesize_voice(HACK["narration"], {})
    if not voice:
        print("voice failed")
        return 1
    words = captions.correct_words(captions.transcribe_words(voice) or edge_words or [],
                                   HACK["narration"])
    ff, fp = fv.FFMPEG or "ffmpeg", fv.FFPROBE or "ffprobe"
    adur = float(subprocess.run([fp, "-v", "error", "-show_entries", "format=duration", "-of",
                                 "csv=p=0", voice], capture_output=True, text=True).stdout.strip())
    board = ex.normalize(HACK["board"], max_steps=ex.MAX_STEPS_V)
    length = round(adur + 0.5, 3)
    reveals = ex.reveal_times(board, length, words, 0.0)
    clip = ex.render(board, length, str(tmp / "board.mp4"), reveals, vertical=True, kicker=HACK["kicker"])
    end = brandpack.end_card(str(tmp / "end.mp4"), vertical=True)
    if not clip or not end:
        print("board or end card failed")
        return 1
    ass = captions.build_ass(words, str(tmp / "captions.ass"), play_w=1080, play_h=1920,
                             fontsize=66, max_words=3, margin_v=380, box=True,
                             max_gap=captions.PHRASE_GAP)
    out = OUT / "sample_learning_short.mp4"
    # MAIC.1b: the bed ducked under the voice, a whoosh on each step reveal, one grade.
    from factverse import camera, sounddesign as sd
    eng = ap.eng
    total = length + brandpack.END_S
    bed = eng.pick_bed(eng.bed_tracks(), 0)
    sfx = sd.sfx_track([r_ for r_ in (reveals or []) if isinstance(r_, (int, float))],
                       length, str(tmp / "sfx.wav"))
    ins = ["-i", str(tmp / "board.mp4"), "-i", voice, "-i", str(tmp / "end.mp4")]
    bed_l = sfx_l = None
    if bed:
        ins += ["-i", bed]
        bed_l = f"{len(ins) // 2 - 1}:a"
    if sfx:
        ins += ["-i", sfx]
        sfx_l = f"{len(ins) // 2 - 1}:a"
    # board + voice (padded to the board), captions burned, then the end card; the
    # mixed audio runs over both (the bed fades out under the end card)
    graph = (f"[0:v]ass=captions.ass[bv];[2:v]setsar=1[ev];[bv][ev]concat=n=2:v=1:a=0,"
             f"{camera.GRADE_VF}[v];[1:a]apad,atrim=0:{total:.3f}[vpad];"
             + sd.duck_graph("vpad", bed_l, sfx_l, total))
    r = subprocess.run([ff, "-y", "-loglevel", "error", *ins, "-filter_complex", graph,
                        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "fast", "-crf", "19",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                        str(out)], cwd=str(tmp), capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        print("mux failed:", r.stderr[-400:])
        return 1
    (OUT / "sample_learning_short.json").write_text(json.dumps(
        {"video": str(out), "voice_seconds": adur, "board_seconds": length,
         "total_seconds": round(length + brandpack.END_S, 2), "reveals": reveals,
         "voice": fv.VOICE, "rate": fv.RATE, "words": len(words)}, indent=2), encoding="utf-8")
    print("SAMPLE:", out)
    return 0


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "long":
        default = Path(r"E:\House\E\YOUTUBE\AI-PULSE\output\demo\b5\screencap")
        raise SystemExit(long_sample(Path(sys.argv[2]) if len(sys.argv) > 2 else default))
    if what == "short":
        raise SystemExit(short_sample())
    print(__doc__)
