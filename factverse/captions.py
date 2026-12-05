"""
Word-level voiceover + "live caption" generation.

Uses the edge-tts Python API (not the CLI) to get per-WORD timings, then builds
an ASS subtitle file with karaoke highlighting: each word lights up (cyan) exactly
as it's spoken. This is the modern, mute-friendly, high-retention caption style.
"""
from __future__ import annotations

import asyncio
import os
import re
import subprocess
from pathlib import Path

import edge_tts

from factverse import config as fv

_LEAD = re.compile(r"^[^0-9A-Za-z]+", re.UNICODE)
_TRAIL = re.compile(r"[^0-9A-Za-z%]+$", re.UNICODE)


def _clean_word(w: str) -> str:
    """Strip ANY leading/trailing punctuation (incl. unicode), keep a trailing %."""
    return _TRAIL.sub("", _LEAD.sub("", w or ""))


def _to_words(raw):
    """raw = list of (type, offset_s, dur_s, text). Expand to per-word (start,end,word)."""
    words = []
    for (typ, off, dur, txt) in raw:
        toks = []
        for w in txt.split():
            c = _clean_word(w)
            if any(ch.isalnum() for ch in c):
                toks.append(c)
        if not toks:
            continue
        if typ == "WordBoundary" and len(toks) == 1:
            words.append((off, off + dur, toks[0]))
            continue
        # distribute the sentence's duration across its words, weighted by length
        total = sum(len(w) for w in toks) or 1
        cur = off
        for w in toks:
            wd = dur * (len(w) / total)
            words.append((cur, cur + wd, w))
            cur += wd
    return words


def synth_with_words(text: str, voice: str, rate: str, out_mp3: str):
    """Synthesize speech AND capture per-word timings (via Word/SentenceBoundary)."""
    async def _run():
        comm = edge_tts.Communicate(text, voice, rate=rate)
        raw = []
        with open(out_mp3, "wb") as f:
            async for ch in comm.stream():
                t = ch.get("type")
                if t == "audio":
                    f.write(ch["data"])
                elif t in ("WordBoundary", "SentenceBoundary"):
                    raw.append((t, ch["offset"] / 1e7, ch["duration"] / 1e7,
                                (ch.get("text") or "").strip()))
        return raw

    try:
        return _to_words(asyncio.run(_run()))
    except Exception as e:
        print(f"   ⚠️ tts error: {e}")
        return []


_WMODEL = None


def _decode16k(path: str):
    """The audio as 16 kHz mono float32 via ffmpeg, so whisper never opens the file
    with PyAV: on this PC PyAV 19 rejects faster-whisper 1.2.1's `metadata_errors`
    argument and every caption fell back to the edge estimate (MAIC.1 known issue).
    Any decode failure returns the path, i.e. today's behaviour."""
    try:
        import numpy as np
        r = subprocess.run([fv.FFMPEG or "ffmpeg", "-v", "error", "-i", str(path), "-ac", "1",
                            "-ar", "16000", "-f", "f32le", "-"], capture_output=True, timeout=600)
        if r.returncode == 0 and len(r.stdout) > 16000:
            return np.frombuffer(r.stdout, dtype=np.float32).copy()
    except Exception:
        pass
    return str(path)


def transcribe_words(mp3: str):
    """Accurate word timings by transcribing the audio itself (free, local whisper).

    Captions derived from the real audio = perfect sync. Returns [] on any failure
    so the caller can fall back to the edge-tts estimate.
    """
    global _WMODEL
    try:
        if _WMODEL is None:
            from faster_whisper import WhisperModel
            _WMODEL = WhisperModel("base", device="cpu", compute_type="int8")
        segments, _ = _WMODEL.transcribe(_decode16k(str(mp3)), word_timestamps=True,
                                         beam_size=1)
        words = []
        for seg in segments:
            for w in (getattr(seg, "words", None) or []):
                txt = _clean_word(w.word or "")
                if any(c.isalnum() for c in txt):
                    words.append((float(w.start), float(w.end), txt))
        return words
    except Exception as e:
        print(f"   ⚠️ whisper align unavailable: {e}")
        return []


def correct_words(words, script_text: str):
    """Overwrite whisper's TEXT with the script's own tokens where they align 1:1.

    We know exactly what was spoken — we synthesized it — so the script is ground
    truth for SPELLING ("Haapoja", "GPT-5.6"); whisper stays ground truth for
    TIMING. Conservative by design: only equal-length aligned blocks are replaced;
    anything unequal (numbers spoken as words, split tokens) keeps whisper's text.
    Timings are never touched, so scene sync and Shorts cut points are unaffected.
    """
    if not words or not script_text:
        return words
    import difflib
    script_toks = []
    for w in script_text.split():
        c = _clean_word(w)
        if any(ch.isalnum() for ch in c):
            script_toks.append(c)
    if not script_toks:
        return words
    a = [w.lower() for (_, _, w) in words]
    b = [t.lower() for t in script_toks]
    out = list(words)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or (tag == "replace" and (i2 - i1) == (j2 - j1)):
            # equal blocks still adopt the script token ("OpenAI", not "openai")
            for k in range(i2 - i1):
                st, en, _w = out[i1 + k]
                out[i1 + k] = (st, en, script_toks[j1 + k])
    return out


def _ts(t: float) -> str:
    # integer centiseconds first, so 59.999s can't format as the invalid "0:00:60.00"
    cs = max(0, int(round(t * 100)))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, c = divmod(rem, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{c:02d}"


# v3-G.4: the caption LAYOUT space. libass scales PlayRes coordinates to the real
# video, so a 1080p burn keeps today's caption size and position while rasterising
# sharper. Passing the 1920x1080 canvas here instead would shrink every caption
# (fontsize 50, margin 70) to two thirds of its locked size.
LAYOUT_W, LAYOUT_H = 1280, 720


def boxed_style(font: str, fontsize: int, margin_v: int) -> str:
    """spec ai-pulse-maic (review item 3): captions over a screen recording collided with
    page text and avatars. BorderStyle 3 draws an opaque box behind each line in the
    OUTLINE colour (libass): black at alpha 0x50 (~69% opaque), padding 9."""
    return (f"Style: Live,{font},{fontsize},&H0000D7FF,&H00FFFFFF,&H50000000,&H00000000,"
            f"-1,0,0,0,100,100,0,0,3,9,0,2,80,80,{margin_v},1\n\n")


# v3-MAIC.1b (spec R9): with `realism` on, a pause of PHRASE_GAP s starts a new caption
# phrase. Measured on the Chatterbox learning Short: sentence ends leave 0.32-0.6 s, commas
# 0.28-0.44 s, so 0.7 s never split and phrases ran across sentences ("would Step two").
PHRASE_GAP = 0.3


def build_ass(words, out_ass: str, play_w: int = LAYOUT_W, play_h: int = LAYOUT_H,
              font: str = "Arial", fontsize: int = 50, max_words: int = 4,
              max_gap: float = 0.7, margin_v: int = 70, box: bool = False) -> str:
    """Group words into short phrases and write a karaoke ASS (active word = cyan)."""
    lines, cur = [], []
    for (st, en, w) in words:
        if cur and ((st - cur[-1][1]) > max_gap or len(cur) >= max_words):
            lines.append(cur)
            cur = []
        cur.append((st, en, w))
    if cur:
        lines.append(cur)

    # ASS colours are &HAABBGGRR. Primary (active word) = gold, Secondary (pending) = white.
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {play_w}\nPlayResY: {play_h}\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        + (boxed_style(font, fontsize, margin_v) if box else
           f"Style: Live,{font},{fontsize},&H0000D7FF,&H00FFFFFF,&H00101010,&H64000000,"
           f"-1,0,0,0,100,100,0,0,1,4,1,2,80,80,{margin_v},1\n\n") +
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, Effect, Text\n"
    )
    events = []
    for li, ln in enumerate(lines):
        start = ln[0][0]
        # Hold the finished phrase for 0.10s — but never past the next one's start.
        # Phrases flush on max_words far more often than on a real pause, so the
        # break usually lands mid-speech where word N+1 begins exactly when word N
        # ends: unclamped, 86.4% of consecutive events in the 24 archived
        # captions.ass files overlap, and libass STACKS overlapping events, putting
        # the outgoing and incoming phrase on screen together.
        end = ln[-1][1] + 0.10
        if li + 1 < len(lines):
            end = min(end, lines[li + 1][0][0])
        end = max(end, ln[-1][1])
        cursor = start
        text = ""
        for (st, en, w) in ln:
            gap = st - cursor
            if gap > 0.02:
                text += f"{{\\k{int(round(gap * 100))}}}"
            cw = _clean_word(w) or w
            text += f"{{\\k{max(1, int(round((en - st) * 100)))}}}{cw} "
            cursor = en
        events.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Live,,0,0,0,{text.strip()}")

    Path(out_ass).write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass


def _citation_filters(citations, ass_dir: Path) -> str:
    """drawtext chain for on-screen source chips: [(start, end, text), ...].
    Rendered top-right during fact delivery — credibility on screen, not just in
    the description. Uses the same cwd-relative fontfile trick as the Shorts."""
    if not citations:
        return ""
    font = fv.ASSETS / "fonts" / "short.ttf"
    if not font.exists():
        return ""
    try:
        # ffmpeg needs the font reachable from the ass cwd; copy it next to the .ass
        target = ass_dir / "cite.ttf"
        if not target.exists():
            import shutil as _sh
            _sh.copy(str(font), str(target))
    except Exception:
        return ""
    parts = []
    # drawtext is in VIDEO pixels, not PlayRes: the chip's 720p values scale with the
    # canvas or it shrinks to two thirds at 1080p (v3-G.4 decision 4). Only the
    # long-form passes citations, so the canvas is the frame being drawn on.
    k = fv.VIDEO_H / LAYOUT_H
    fs, bw, inset, top = round(26 * k), round(10 * k), round(28 * k), round(34 * k)
    for (st, en, text) in citations:
        t = (str(text).replace("\\", "").replace("'", "").replace('"', "")
                      .replace(":", "\\:").replace("%", "%%"))[:48]
        parts.append(
            f"drawtext=fontfile=cite.ttf:text='{t}':fontsize={fs}:fontcolor=white@0.85:"
            f"box=1:boxcolor=black@0.45:boxborderw={bw}:x=w-text_w-{inset}:y={top}:"
            f"enable='between(t,{st:.2f},{en:.2f})'")
    return "," + ",".join(parts)


# spec ai-pulse-quality-v3 X11: under quality_v3 the long-form's caption band (textcheck
# CAPTION_TOP, 820 of 1080) is a full-width plate: the frame behind it blurred, then black
# at BAND_ALPHA, so a caption never sits on readable page text (Director review 2026-12-05).
BAND_ALPHA = 0.85
BAND_BLUR = 10


def band_top_px(video_h: int) -> int:
    from factverse import textcheck
    return int(round(video_h * textcheck.CAPTION_TOP["long"] / 1080))


def band_filter(video_h: int) -> str:
    """The blurred, dimmed caption band as a -vf prefix (ends with ','). PURE."""
    top = band_top_px(video_h)
    return (f"split[cb0][cb1];[cb1]crop=iw:ih-{top}:0:{top},boxblur={BAND_BLUR}:1[cbb];"
            f"[cb0][cbb]overlay=0:{top},"
            f"drawbox=x=0:y={top}:w=iw:h=ih-{top}:color=black@{BAND_ALPHA}:t=fill,")


def burn_ass(video: str, ass: str, citations=None, band: bool = False) -> str:
    """Burn karaoke captions (plus optional on-screen source citations) into the
    video (cwd-relative to dodge Windows path bugs)."""
    out = str(video).replace(".mp4", "_cap.mp4")
    ap = Path(ass)
    ff = fv.FFMPEG or "ffmpeg"
    try:
        vf = ((band_filter(int(fv.VIDEO_H)) if band else "") + f"ass={ap.name}"
              + _citation_filters(citations, ap.parent))
        r = subprocess.run(
            [ff, "-y", "-i", str(video), "-vf", vf,
             "-c:v", "libx264", "-preset", "fast", "-crf", "21",
             "-c:a", "copy", "-movflags", "+faststart", out],
            cwd=str(ap.parent), capture_output=True, text=True, timeout=1800)
        if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 100000:
            os.replace(out, video)  # atomic: never leaves us with zero copies
            print("  ✅ Live captions burned!")
            return video
        try:
            (fv.LOGS / "caption_error.log").write_text((r.stderr or "")[-2000:], encoding="utf-8")
        except Exception:
            pass
    except Exception as e:
        print(f"   ⚠️ caption burn error: {e}")
    if os.path.exists(out):
        try:
            os.remove(out)
        except Exception:
            pass
    print("  ⚠️ Caption burn failed (see logs/caption_error.log) — video kept without captions")
    return video
