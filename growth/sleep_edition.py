"""A2 / Chronicle Lane: a 60-90 minute "history for sleep" edition with an ORIGINAL script.

    py -3 growth/sleep_edition.py --clones E:/House/E/YOUTUBE/AI-PULSE-clones \
        --plan growth/sleep/silk_road.json --work C:/a2work/silk_road [--stage all]

Stages (each caches its artifact in --work, so a rerun resumes): ground, facts, script,
check, audio, images, render, meta, qa. Nothing is uploaded.

Why it is built this way (docs/strategy/MONETIZATION-1206.md, section 4):
- One chapter = one Wikipedia article. Facts are extracted with a verbatim quote that must
  string-match the article; the writer sees only those facts; a checker drops sentences the
  facts do not support, and code drops any number not in the facts. The release gate held
  5 Chronicle Lane videos for false claims, so accuracy is the binding constraint.
- THAT IS NOT ENOUGH ON ITS OWN (measured on the Silk Road pilot, 2026-12-05): after all of
  it an independent read still found 8 high errors per 9 chapters - facts moved to the wrong
  time or place, two facts merged into a false sequence, manuscripts called frescoes, an
  inverted outcome, and errors copied from the article itself. A quote proves the article
  says it, not that the script uses it correctly. A full read against the sources (and a
  second source) is mandatory before any upload; the pilot's record is AUDIT.md in --work.
- Never a stitch of existing explainers (reused-content policy): every chapter is written
  new for slow, calm listening (105-125 words a minute).
- Stills come only from Wikimedia Commons / the article itself with a free licence
  (`sources.commons_images`, `sources.article_images` of the clone codebase), credited in
  the description. The bed is generated brown noise (ffmpeg anoisesrc): no music rights.
- Text on frames is MEASURED with the font that draws it (PIL), never sized by length.
- Encoding: h264_nvenc on the GPU; ffmpeg runs at BelowNormal priority so the live stream's
  CPU encoder keeps priority.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

W, H, FPS = 1920, 1080, 30
VOICE = "en-GB-RyanNeural"          # Chronicle Lane's own channel voice (channels/cl-history.json)
VOICE_RATE = "-12%"
PARA_GAP_S = 1.1
CHAPTER_GAP_S = 3.0
STILL_S = 42.0                      # seconds a still stays on screen
WORDS_PER_CHAPTER = (750, 950)
FONT_TITLE = "C:/Windows/Fonts/georgia.ttf"
BED_LUFS_GAIN_DB = -34              # brown-noise bed level before the final loudnorm
NUM_RE = re.compile(r"\d[\d,\.]*")
BELOW_NORMAL = 0x00004000


# ------------------------------------------------------------------ helpers ---------------
def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def run(cmd: list, **kw) -> subprocess.CompletedProcess:
    flags = BELOW_NORMAL if os.name == "nt" else 0
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", creationflags=flags, **kw)


def ffprobe_dur(path: Path) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
             "default=nw=1:nk=1", str(path)])
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def load_json(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def setup_clones(clones: Path, channel: str) -> None:
    """Import the clone codebase as `factverse` for this channel (LLM route, Commons)."""
    os.environ.setdefault("FACTVERSE_HOME", str(clones))
    os.environ["FV_CHANNEL"] = channel
    # the channel's own keys, then the shared Ollama server its llm_fallback names
    # (the same two files scripts/clone_run.py reads)
    for env in (clones / "channels" / channel / ".env",
                Path.home() / ".claude-os" / "secrets" / "aaziko-ollama.env"):
        if not env.exists():
            continue
        for ln in env.read_text(encoding="utf-8-sig").splitlines():
            if "=" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))
    sys.path.insert(0, str(clones))


# ------------------------------------------------------------------ pure text rules -------
def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'])", text.strip())
    return [p.strip() for p in parts if p.strip()]


def numbers_supported(sentence: str, grounding: str) -> bool:
    """Every number written in the sentence must appear in the grounding text. PURE."""
    g = grounding.replace(",", "")
    for n in NUM_RE.findall(sentence):
        n = n.rstrip(".,").replace(",", "")
        if n and n not in g:
            return False
    return True


def screen_chapter(text: str, grounding: str, unsupported: list[str]) -> tuple[str, list[str]]:
    """Drop sentences the checker flagged or whose numbers the article lacks. Keeps the
    paragraph breaks. Returns (clean text, dropped sentences). PURE."""
    flagged = {re.sub(r"\W+", " ", u).strip().lower() for u in unsupported if u}
    keep_paras, dropped = [], []
    for para in [p for p in text.split("\n") if p.strip()]:
        kept = []
        for s in split_sentences(para):
            key = re.sub(r"\W+", " ", s).strip().lower()
            if key in flagged or not numbers_supported(s, grounding):
                dropped.append(s)
            else:
                kept.append(s)
        if kept:
            keep_paras.append(" ".join(kept))
    return "\n\n".join(keep_paras), dropped


def chapter_marks(durations: list[float], titles: list[str], intro: float = 0.0) -> str:
    """YouTube chapter lines (first at 0:00). PURE."""
    out, t = [], intro
    for i, (d, title) in enumerate(zip(durations, titles)):
        stamp = 0 if i == 0 else t
        h, rem = divmod(int(stamp), 3600)
        m, s = divmod(rem, 60)
        out.append((f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}") + f" {title}")
        t += d
    return "\n".join(out)


def fit_font(draw, text: str, font_path: str, max_w: int, start: int, minimum: int):
    """Largest font size whose rendered text fits max_w (measured, not counted)."""
    from PIL import ImageFont
    size = start
    while size >= minimum:
        f = ImageFont.truetype(font_path, size)
        if draw.textbbox((0, 0), text, font=f)[2] <= max_w:
            return f
        size -= 2
    return None


# ------------------------------------------------------------------ stages ----------------
def stage_ground(plan: dict, work: Path) -> None:
    from factverse import sources
    for i, ch in enumerate(plan["chapters"]):
        p = work / "ground" / f"{i:02d}.txt"
        if p.exists() and p.stat().st_size > 2000:
            continue
        raw = sources._get("https://en.wikipedia.org/w/api.php", {
            "action": "query", "format": "json", "prop": "extracts", "explaintext": 1,
            "redirects": 1, "titles": ch["wiki"]}, max_bytes=3_000_000)
        pages = (json.loads(raw).get("query") or {}).get("pages") or {} if raw else {}
        text = next((pg.get("extract") or "" for pg in pages.values()), "")
        text = re.split(r"\n== (?:See also|References|Notes|Further reading|External links|Sources|Bibliography) ==", text)[0]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text[: ch.get("max_chars", 14000)], encoding="utf-8")
        log(f"ground {i} {ch['wiki']}: {len(text)} chars")


FACTS_PROMPT = """From the SOURCE (Wikipedia article "{wiki}"), extract {n} short facts that a
calm, slow history narration about this focus could use: {focus}
Prefer concrete, visual, everyday facts (places, buildings, landscape, goods, crafts, how people
travelled, lived and worked) over rulers, battles and statistics. Skip modern politics and violence.
For EACH fact give a "quote": 8-40 words copied EXACTLY, character for character, from the SOURCE,
that states the fact. A fact without an exact quote will be thrown away.
Answer with JSON only: {{"facts": [{{"fact": "...", "quote": "..."}}]}}

SOURCE:
{ground}
"""

WRITE_PROMPT = """You are writing chapter {n} of {total} of a calm, slow "history for sleep"
documentary for the YouTube channel Chronicle Lane. Series: "{series}". Chapter title: "{title}".

Write {lo}-{hi} words of narration in British English for listeners drifting off to sleep. It must
feel like a slow walk, not a lecture:
- Present tense, gentle "we" ("We reach the edge of the desert...").
- One calm thread; long, smooth sentences; no exclamation marks; no questions to the listener.
- Short paragraphs (3-5 sentences), separated by one blank line.

HARD RULES:
- Every statement about history, places, people, goods, dates or numbers must come from the
  FACTS list below. Use as many of the facts as fit naturally.
- Between facts you may ONLY add journey framing that makes no factual claim ("we walk on",
  "the light softens", "we pause here a while"). Never invent specific goods, smells, buildings,
  materials, people, names or customs that are not in the FACTS.
- At most FOUR numbers or dates in the chapter, copied exactly from the FACTS.
- No "first/largest/oldest/only" unless a fact says it. No hooks, no "subscribe", no "in this video".
- {link}
Return ONLY the narration text.

FACTS:
{facts}
"""

CHECK_PROMPT = """You are a strict fact-checker. Below is a NARRATION and the only FACTS it may use.
List every sentence of the narration that states something about history, places, people, goods,
materials, customs, dates or numbers that the FACTS do not support. Do NOT list sentences that
only frame the journey or the mood and make no factual claim ("We walk on", "The light softens").
Copy each listed sentence EXACTLY. Answer with JSON only: {{"unsupported": ["...", "..."]}}

NARRATION:
{text}

FACTS:
{facts}
"""


def _norm(t: str) -> str:
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = t.replace("‑", "-").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", t).strip().lower()


def verified_facts(raw: list, ground: str) -> list[dict]:
    """Keep only facts whose quote appears verbatim (whitespace/quote-normalised) in the
    grounding article. The LLM cannot vouch for itself; a string match can. PURE."""
    g = _norm(ground)
    out = []
    for f in raw or []:
        if not isinstance(f, dict):
            continue
        q, fact = str(f.get("quote") or ""), str(f.get("fact") or "")
        if fact and len(q.split()) >= 6 and _norm(q).strip(" .") in g:
            out.append({"fact": fact.strip(), "quote": q.strip()})
    return out


def _llm_retry(fn, label: str, tries: int = 5):
    """Groq's free tier answers 429 per minute; wait it out instead of failing the run."""
    for k in range(tries):
        out = fn()
        if out:
            return out
        log(f"{label}: no answer (rate limit?), waiting 65 s ({k + 1}/{tries})")
        time.sleep(65)
    return None


def _facts_text(facts: list[dict]) -> str:
    return "\n".join(f"- {f['fact']}" for f in facts)


def stage_facts(plan: dict, work: Path) -> None:
    from factverse import llm
    for i, ch in enumerate(plan["chapters"]):
        p = work / "facts" / f"{i:02d}.json"
        if load_json(p):
            continue
        ground = (work / "ground" / f"{i:02d}.txt").read_text(encoding="utf-8")
        raw = _llm_retry(lambda: llm.generate_json(
            FACTS_PROMPT.format(wiki=ch["wiki"], n=30, focus=ch.get("focus", ch["title"]), ground=ground),
            temperature=0.1, max_tokens=4096), f"facts {i}")
        facts = verified_facts((raw or {}).get("facts") if isinstance(raw, dict) else [], ground)
        if len(facts) < 8:
            raise SystemExit(f"facts {i}: only {len(facts)} verified facts - chapter would be thin")
        save_json(p, facts)
        log(f"facts {i} '{ch['title']}': {len(facts)} verified of {len((raw or {}).get('facts') or [])}")


def stage_script(plan: dict, work: Path) -> None:
    from factverse import llm
    total = len(plan["chapters"])
    for i, ch in enumerate(plan["chapters"]):
        p = work / "script" / f"{i:02d}.raw.txt"
        if p.exists() and len(p.read_text(encoding="utf-8").split()) >= 400:
            continue
        facts = load_json(work / "facts" / f"{i:02d}.json")
        link = ("End with one quiet sentence that leads on to the next part of the journey: "
                f"{plan['chapters'][i + 1]['title']}." if i + 1 < total
                else "End softly, closing the whole journey, with no call to action.")
        prompt = WRITE_PROMPT.format(n=i + 1, total=total, series=plan["title"], title=ch["title"],
                                     lo=WORDS_PER_CHAPTER[0], hi=WORDS_PER_CHAPTER[1], link=link,
                                     facts=_facts_text(facts))
        text = _llm_retry(lambda: (lambda t: t if t and len(t.split()) >= 400 else None)(
            llm.generate(prompt, temperature=0.6, max_tokens=4096)), f"script {i}")
        if not text:
            raise SystemExit(f"script {i}: no LLM answer")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text.strip(), encoding="utf-8")
        log(f"script {i} '{ch['title']}': {len(text.split())} words")


def stage_check(plan: dict, work: Path) -> None:
    from factverse import llm
    report = []
    for i, ch in enumerate(plan["chapters"]):
        raw = (work / "script" / f"{i:02d}.raw.txt").read_text(encoding="utf-8")
        facts = load_json(work / "facts" / f"{i:02d}.json")
        ftxt = _facts_text(facts)
        fsrc = " ".join(f["quote"] + " " + f["fact"] for f in facts)
        cache = work / "script" / f"{i:02d}.check.json"
        v = load_json(cache)
        if v is None:
            v = _llm_retry(lambda: (lambda x: x if isinstance(x, dict) and isinstance(x.get("unsupported"), list) else None)(
                llm.generate_json(CHECK_PROMPT.format(text=raw, facts=ftxt), temperature=0.0, max_tokens=3000)),
                f"check {i}")
            if v is None:
                raise SystemExit(f"check {i}: no usable checker answer - not using unchecked text")
            save_json(cache, v)
        # numbers are checked against the verified facts (quotes included), not the whole article
        clean, dropped = screen_chapter(raw, fsrc, [str(u) for u in v["unsupported"] if u])
        (work / "script" / f"{i:02d}.txt").write_text(clean, encoding="utf-8")
        report.append({"chapter": i, "title": ch["title"], "facts": len(facts),
                       "words_raw": len(raw.split()), "words_clean": len(clean.split()),
                       "dropped": dropped})
        log(f"check {i}: dropped {len(dropped)}, {len(clean.split())} words kept")
    save_json(work / "check_report.json", report)


async def _tts(text: str, out: Path) -> None:
    import edge_tts
    await edge_tts.Communicate(text, VOICE, rate=VOICE_RATE).save(str(out))


def sub(plan: dict, work: Path, key: str) -> Path:
    """Working sub-folder for one stage. A plan can name its own (`dirs`), so a second edition
    (new voice, corrected script) renders beside the first instead of over it."""
    return work / (plan.get("dirs", {}).get(key) or key)


def kokoro_cmd(plan: dict, work: Path) -> list:
    """The GPU Kokoro run for every paragraph (growth/sleep_kokoro.py in its own venv). PURE."""
    k = plan["kokoro"]
    return [k["python"], str(Path(__file__).with_name("sleep_kokoro.py")),
            "--script-dir", str(sub(plan, work, "script")), "--out-dir", str(sub(plan, work, "audio")),
            "--models", k["models"], "--voice", k["voice"], "--speed", str(k["speed"]),
            "--gap", str(k.get("gap", 0.45))]


def stage_audio(plan: dict, work: Path) -> None:
    adir = sub(plan, work, "audio")
    adir.mkdir(parents=True, exist_ok=True)
    kokoro = plan.get("tts") == "kokoro"
    if kokoro:
        r = run(kokoro_cmd(plan, work))
        log(r.stdout[-600:])
        if r.returncode:
            raise SystemExit(f"kokoro: {r.stderr[-800:]}")
    gap_p = adir / "gap_para.wav"
    gap_c = adir / "gap_chap.wav"
    for g, d in ((gap_p, plan.get("para_gap_s", PARA_GAP_S)), (gap_c, CHAPTER_GAP_S)):
        if not g.exists():
            # soundfile writes Kokoro's WAVs as 16-bit PCM; concat -c copy needs the same here
            run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(d),
                 "-c:a", "pcm_s16le", str(g)])
    for i, _ in enumerate(plan["chapters"]):
        final = adir / f"ch{i:02d}.wav"
        if final.exists():
            continue
        paras = [p for p in (sub(plan, work, "script") / f"{i:02d}.txt").read_text(encoding="utf-8").split("\n\n") if p.strip()]
        parts = []
        for j, para in enumerate(paras):
            if kokoro:
                wav = adir / f"ch{i:02d}_{j:02d}.wav"
                if not wav.exists():
                    raise SystemExit(f"kokoro wrote no audio for chapter {i} paragraph {j}")
                parts += [wav, gap_p]
                continue
            mp3 = adir / f"ch{i:02d}_{j:02d}.mp3"
            if not mp3.exists() or mp3.stat().st_size < 1000:
                for attempt in range(4):
                    try:
                        asyncio.run(_tts(para, mp3))
                        break
                    except Exception as exc:  # noqa: BLE001 - network TTS, retry then stop
                        log(f"tts {i}/{j} failed ({exc}); retry")
                        time.sleep(5 * (attempt + 1))
                else:
                    raise SystemExit(f"tts {i}/{j}: gave up")
            wav = adir / f"ch{i:02d}_{j:02d}.wav"
            run(["ffmpeg", "-y", "-i", str(mp3), "-ar", "24000", "-ac", "1", str(wav)])
            parts += [wav, gap_p]
        parts[-1] = gap_c
        lst = adir / f"ch{i:02d}.txt"
        lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
        r = run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(final)])
        if r.returncode:
            raise SystemExit(f"audio concat {i}: {r.stderr[-400:]}")
        log(f"audio {i}: {ffprobe_dur(final) / 60:.1f} min")


def stage_images(plan: dict, work: Path) -> None:
    from factverse import sources
    idir = work / "images"
    idir.mkdir(parents=True, exist_ok=True)
    manifest = load_json(work / "images.json", {}) or {}
    seen = {c["url"] for lst in manifest.values() for c in lst}
    for i, ch in enumerate(plan["chapters"]):
        if len(manifest.get(str(i), [])) >= 4:
            continue
        need = max(4, math.ceil(ffprobe_dur(work / "audio" / f"ch{i:02d}.wav") / STILL_S))
        cands = []
        for q in ch.get("image_queries", []):
            cands += sources.commons_images(q, n=8, topic=ch.get("topic_words"))
        cands += sources.article_images(ch["wiki"].replace("_", " "))
        got = []
        for c in cands:
            if c["url"] in seen or len(got) >= need:
                continue
            dest = idir / (hashlib.sha1(c["url"].encode()).hexdigest()[:12] + ".jpg")
            # sources._get: streamed, wall clock + byte cap (a timeout is not a deadline)
            data = sources._get(c["url"], max_bytes=sources.IMAGE_MAX_BYTES)
            if not data or len(data) < 30_000:
                continue
            dest.write_bytes(data)
            seen.add(c["url"])
            got.append({**c, "file": dest.name})
        manifest[str(i)] = got
        save_json(work / "images.json", manifest)
        log(f"images {i}: {len(got)}/{need}")


def _title_card(text: str, sub: str, out: Path) -> None:
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W, H), (18, 13, 9))
    d = ImageDraw.Draw(img)
    f = fit_font(d, text, FONT_TITLE, int(W * 0.8), 96, 40)
    fs = fit_font(d, sub, FONT_TITLE, int(W * 0.7), 44, 24)
    if f is None or fs is None:
        raise SystemExit(f"title card does not fit: {text!r}")
    tw = d.textbbox((0, 0), text, font=f)
    sw = d.textbbox((0, 0), sub, font=fs)
    d.text(((W - tw[2]) / 2, H / 2 - tw[3] - 10), text, font=f, fill=(230, 214, 180))
    d.line([(W / 2 - 120, H / 2 + 18), (W / 2 + 120, H / 2 + 18)], fill=(212, 166, 82), width=3)
    d.text(((W - sw[2]) / 2, H / 2 + 42), sub, font=fs, fill=(176, 150, 110))
    img.save(out)


def still_cmd(src: Path, dur: float, out: Path, direction: int) -> list:
    """One still -> a slow pan clip, fade in/out to near-black. PURE (builds args)."""
    pan = ["(iw-ow)*t/{d}", "(iw-ow)*(1-t/{d})"][direction % 2].format(d=dur)
    vf = (f"scale={int(W * 1.12)}:{int(H * 1.12)}:force_original_aspect_ratio=increase,"
          f"crop={int(W * 1.12)}:{int(H * 1.12)},"
          f"crop={W}:{H}:x='{pan}':y='(ih-oh)/2',"
          f"eq=brightness=-0.05:saturation=0.85,"
          f"fade=t=in:st=0:d=2.5,fade=t=out:st={dur - 2.5:.2f}:d=2.5,format=yuv420p")
    return ["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.2f}", "-i", str(src),
            "-vf", vf, "-r", str(FPS), "-c:v", "h264_nvenc", "-cq", "24", "-b:v", "0",
            "-color_primaries", "bt470bg", "-color_trc", "bt470bg", "-colorspace", "bt470bg",
            "-an", str(out)]


def stage_render(plan: dict, work: Path) -> Path:
    vdir = sub(plan, work, "video")
    vdir.mkdir(parents=True, exist_ok=True)
    manifest = load_json(work / "images.json", {}) or {}
    chapter_files = []
    for i, ch in enumerate(plan["chapters"]):
        cv = vdir / f"ch{i:02d}.mp4"
        chapter_files.append(cv)
        if cv.exists() and cv.stat().st_size > 100_000:
            continue
        adur = ffprobe_dur(sub(plan, work, "audio") / f"ch{i:02d}.wav")
        imgs = manifest.get(str(i)) or []
        if not imgs:
            raise SystemExit(f"render {i}: no images")
        card = vdir / f"card{i:02d}.png"
        _title_card(ch["title"], f"{plan['title']} - part {i + 1} of {len(plan['chapters'])}", card)
        card_d = 6.0
        n = max(1, math.ceil((adur - card_d) / STILL_S))
        per = (adur - card_d) / n
        parts = [(card, card_d)] + [(work / "images" / imgs[k % len(imgs)]["file"], per) for k in range(n)]
        seg_files = []
        for k, (src, d) in enumerate(parts):
            seg = vdir / f"ch{i:02d}_{k:03d}.mp4"
            if not (seg.exists() and seg.stat().st_size > 10_000):
                r = run(still_cmd(src, d, seg, k))
                if r.returncode:
                    raise SystemExit(f"still {i}/{k}: {r.stderr[-500:]}")
            seg_files.append(seg)
        lst = vdir / f"ch{i:02d}.txt"
        lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in seg_files), encoding="utf-8")
        r = run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(cv)])
        if r.returncode:
            raise SystemExit(f"chapter concat {i}: {r.stderr[-400:]}")
        log(f"render {i}: {ffprobe_dur(cv) / 60:.1f} min video for {adur / 60:.1f} min audio")
    # one video track, one narration track, a generated brown-noise bed, loudness-normalised
    vlist = vdir / "all.txt"
    vlist.write_text("".join(f"file '{c.as_posix()}'\n" for c in chapter_files), encoding="utf-8")
    adir = sub(plan, work, "audio")
    alist = adir / "all.txt"
    alist.write_text("".join(f"file '{(adir / f'ch{i:02d}.wav').as_posix()}'\n"
                             for i in range(len(plan["chapters"]))), encoding="utf-8")
    narration = adir / "narration.wav"
    if not narration.exists():
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(alist), "-c", "copy", str(narration)])
    total = ffprobe_dur(narration)
    final = work / f"{plan['slug']}.mp4"
    graph = (f"anoisesrc=color=brown:amplitude=0.6:sample_rate=48000:duration={total:.2f},"
             f"lowpass=f=900,volume={BED_LUFS_GAIN_DB}dB[bed];"
             f"[1:a]aresample=48000,loudnorm=I=-19:TP=-2:LRA=7[v];"
             f"[v][bed]amix=inputs=2:normalize=0:duration=first[a]")
    r = run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(vlist), "-i", str(narration),
             "-filter_complex", graph, "-map", "0:v", "-map", "[a]", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(final)])
    if r.returncode:
        raise SystemExit(f"final mux: {r.stderr[-600:]}")
    log(f"final {final} {ffprobe_dur(final) / 60:.1f} min")
    return final


DESC_MAX_BYTES = 4900                # YouTube's limit is 5,000 bytes; keep a margin
COMMONS_API = "https://commons.wikimedia.org/w/api.php"


def used_images(plan: dict, work: Path) -> list[dict]:
    """The stills the render actually puts on screen (it cycles a chapter's list). Only those
    are credited, which keeps the description under YouTube's 5,000-byte cap."""
    manifest = load_json(work / "images.json", {}) or {}
    out = []
    for i, _ in enumerate(plan["chapters"]):
        imgs = manifest.get(str(i)) or []
        adur = ffprobe_dur(sub(plan, work, "audio") / f"ch{i:02d}.wav")
        n = max(1, math.ceil((adur - 6.0) / STILL_S))
        out += imgs[:min(n, len(imgs))]
    return out


def commons_ids(pages: list[str], work: Path) -> dict:
    """File page URL -> Commons page id (cached). commons.wikimedia.org/?curid=<id> opens the
    file page, so one short id stands in for a 150-character file URL."""
    import urllib.parse
    import requests
    cache_p = work / "curids.json"
    cache = load_json(cache_p, {}) or {}
    todo = [u for u in pages if u not in cache]
    for k in range(0, len(todo), 40):
        batch = todo[k:k + 40]
        titles = {urllib.parse.unquote(u.split("/wiki/", 1)[1]).replace("_", " "): u for u in batch}
        r = requests.get(COMMONS_API, params={"action": "query", "format": "json", "formatversion": 2,
                                              "titles": "|".join(titles)},
                         headers={"User-Agent": "history-sleep-edition/1.0 (credits)"}, timeout=30)
        data = r.json()["query"]
        norm = {n["from"]: n["to"] for n in data.get("normalized", [])}
        back = {norm.get(t, t): u for t, u in titles.items()}
        for pg in data.get("pages", []):
            if pg.get("pageid") and pg["title"] in back:
                cache[back[pg["title"]]] = pg["pageid"]
    save_json(cache_p, cache)
    return cache


FREE_OF_ATTRIBUTION = ("Public domain", "CC0")


def credit_name(raw: str) -> str:
    """Author as Commons' metadata gives it, minus the scraping noise seen on the Silk Road set
    ("(talk · contribs)", "This photo was made by X If you use...", "<file>.jpg: NASA..."). PURE."""
    a = re.sub(r"\s*/\s*Wikimedia Commons\s*$", "", raw).strip()
    a = re.sub(r"\s*\(talk[^)]*\)", "", a)
    m = re.match(r"This photo was made by (\S+)", a)
    if m:
        a = m.group(1)
    if re.search(r"\.(jpe?g|png|tif)\s*:", a, re.I):
        a = re.split(r"\.(?:jpe?g|png|tif)\s*:", a, flags=re.I)[-1].strip()
    a = re.sub(r"(Unknown author)+", "Unknown author", a)
    return a[:60].strip() or "Unknown author"


def credit_lines(images: list[dict], ids: dict) -> list[str]:
    """`Author (licence): id, id` for every licence that requires attribution, grouped by author
    and licence; public-domain and CC0 files (no attribution required) share one id line, which
    keeps the description under YouTube's 5,000-byte cap. PURE."""
    groups: dict = {}
    free: list = []
    for c in images:
        pid = ids.get(c["page"])
        if not pid:
            continue
        if c["licence"] in FREE_OF_ATTRIBUTION:
            if pid not in free:
                free.append(pid)
            continue
        key = (credit_name(c["credit"]), c["licence"])
        if pid not in groups.setdefault(key, []):
            groups[key].append(pid)
    out = [f"{a} ({lic}): {', '.join(str(x) for x in sorted(v))}" for (a, lic), v in sorted(groups.items())]
    if free:
        out.append("Public domain or CC0: " + ", ".join(str(x) for x in sorted(free)))
    return out


def short_url(u: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", u).rstrip("/")


def build_description(plan: dict, durs: list[float], sources: list[dict], credits: list[str]) -> str:
    """The upload description. PURE. `sources` = [{"wiki": ..., "second": [{"name","url"}]}]."""
    titles = [c["title"] for c in plan["chapters"]]
    src_lines = []
    for k, (t, s) in enumerate(zip(titles, sources), 1):
        extra = "; ".join(f"{x['name']} {short_url(x['url'])}" for x in s.get("second", [])[:2])
        src_lines.append(f"{k}. {t}: en.wikipedia.org/wiki/{s['wiki']}" + (f"; {extra}" if extra else ""))
    return "\n".join([
        plan["description_intro"], "",
        "Chapters", chapter_marks(durs, titles), "",
        plan["disclosure"], "",
        "Sources (each chapter: one Wikipedia article plus at least one independent source;",
        "claims we could not find in both were cut):", *src_lines, "",
        "Images: Wikimedia Commons, used under their free licences. Each number below is a",
        "Commons file page: open commons.wikimedia.org/?curid=NUMBER.", *credits, "",
        plan.get("hashtags", "#History #HistoryForSleep #Documentary"),
    ])


def stage_meta(plan: dict, work: Path) -> None:
    adir = sub(plan, work, "audio")
    durs = [ffprobe_dur(adir / f"ch{i:02d}.wav") for i in range(len(plan["chapters"]))]
    imgs = used_images(plan, work)
    ids = commons_ids(sorted({c["page"] for c in imgs}), work)
    missing = [c["page"] for c in imgs if c["page"] not in ids]
    if missing:
        raise SystemExit(f"meta: no Commons id for {missing[:3]}")
    sources = []
    for i, ch in enumerate(plan["chapters"]):
        ev = load_json(work / "evidence" / f"{i:02d}.json", {}) or {}
        # the plan's short labels for the evidence file's sources (the files carry full citations)
        second = ch.get("sources") or ev.get("second_sources", [])
        second = [x for x in second if x.get("url") and "wikipedia.org" not in x["url"]]
        if not second:
            raise SystemExit(f"meta: chapter {i} has no second source in evidence/{i:02d}.json")
        sources.append({"wiki": ch["wiki"], "second": second})
    desc = build_description(plan, durs, sources, credit_lines(imgs, ids))
    size = len(desc.encode("utf-8"))
    if size > DESC_MAX_BYTES:
        raise SystemExit(f"meta: description is {size} bytes (cap {DESC_MAX_BYTES})")
    if re.search(r"[<>]", desc):
        raise SystemExit("meta: YouTube refuses < and > in a description")
    save_json(work / "meta.json", {"title": plan["youtube_title"], "description": desc,
                                   "tags": plan.get("tags", []), "chapters_s": durs,
                                   "privacy": "private", "category": "27",
                                   "synthetic": True})
    (work / "description.txt").write_text(desc, encoding="utf-8")
    log(f"meta: {size} bytes, {len(imgs)} stills credited")


def stage_thumb(plan: dict, work: Path) -> None:
    """1280x720 thumbnail: one still, darkened on the left, 2-3 short lines MEASURED to fit."""
    from PIL import Image, ImageDraw, ImageEnhance
    t = plan["thumb"]
    img = Image.open(work / "images" / t["image"]).convert("RGB")
    tw, th = 1280, 720
    scale = max(tw / img.width, th / img.height)
    img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1))
    left = int((img.width - tw) * t.get("x", 0.5))
    img = img.crop((left, (img.height - th) // 2, left + tw, (img.height - th) // 2 + th))
    img = ImageEnhance.Brightness(img).enhance(t.get("brightness", 0.75))
    shade = Image.new("L", (tw, th))
    sd = ImageDraw.Draw(shade)
    for x in range(tw):                 # left-to-right dark gradient behind the text
        sd.line([(x, 0), (x, th)], fill=int(200 * max(0.0, 1 - x / (tw * 0.75))))
    img = Image.composite(Image.new("RGB", (tw, th), (10, 7, 4)), img, shade)
    d = ImageDraw.Draw(img)
    y = t.get("top", 150)
    for line in t["lines"]:
        f = fit_font(d, line["text"], line.get("font", "C:/Windows/Fonts/georgiab.ttf"),
                     int(tw * line.get("max_w", 0.55)), line["size"], 40)
        if f is None:
            raise SystemExit(f"thumb: {line['text']!r} does not fit")
        box = d.textbbox((0, 0), line["text"], font=f)
        d.text((70, y), line["text"], font=f, fill=tuple(line.get("fill", (240, 222, 186))),
               stroke_width=line.get("stroke", 3), stroke_fill=(0, 0, 0))
        y += box[3] + line.get("gap", 24)
    out = work / "thumb.jpg"
    img.save(out, quality=90)
    qdir = sub(plan, work, "qa")
    qdir.mkdir(parents=True, exist_ok=True)
    img.resize((160, 90)).save(qdir / "thumb_160.png")
    log(f"thumb: {out}")


def stage_qa(plan: dict, work: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont
    final = work / f"{plan['slug']}.mp4"
    dur = ffprobe_dur(final)
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(final), "-filter_complex",
             "ebur128=peak=true", "-f", "null", "-"])
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    r2 = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(final), "-af",
              "silencedetect=noise=-45dB:d=6", "-f", "null", "-"])
    silences = len(re.findall(r"silence_end", r2.stderr))
    r3 = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(final), "-vf",
              "blackdetect=d=2:pic_th=0.98", "-an", "-f", "null", "-"])
    blacks = re.findall(r"black_start:(\S+) black_end:(\S+)", r3.stderr)
    qdir = sub(plan, work, "qa")
    qdir.mkdir(parents=True, exist_ok=True)
    # contact sheet: the title card, then one frame per chapter (a still, 40 s into the chapter)
    adir = sub(plan, work, "audio")
    starts, t = [], 0.0
    for i in range(len(plan["chapters"])):
        starts.append(t)
        t += ffprobe_dur(adir / f"ch{i:02d}.wav")
    shots = [("title card", 3.0)] + [(f"{i + 1}. {c['title']}", starts[i] + 40.0)
                                     for i, c in enumerate(plan["chapters"])]
    tiles = []
    for k, (label, ts) in enumerate(shots):
        f = qdir / f"c{k:02d}.jpg"
        run(["ffmpeg", "-y", "-ss", f"{ts:.1f}", "-i", str(final), "-frames:v", "1",
             "-vf", "scale=640:-2", str(f)])
        tiles.append((label, f))
    cols, tw, th, lab = 3, 640, 360, 34
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + lab)), (0, 0, 0))
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 22)
    dd = ImageDraw.Draw(sheet)
    for k, (label, f) in enumerate(tiles):
        x, y = (k % cols) * tw, (k // cols) * (th + lab)
        if f.exists():
            sheet.paste(Image.open(f).resize((tw, th)), (x, y + lab))
        dd.text((x + 8, y + 5), label[:52], font=font, fill=(255, 255, 255))
    sheet_p = qdir / "contact_sheet.jpg"
    sheet.save(sheet_p, quality=88)
    qa = {"duration_min": round(dur / 60, 2), "integrated_lufs": lufs[-1] if lufs else None,
          "silences_over_6s": silences, "black_segments_over_2s": len(blacks),
          "contact_sheet": str(sheet_p)}
    save_json(work / "qa.json", qa)
    log(f"qa: {qa}")


STAGES = ("ground", "facts", "script", "check", "audio", "images", "render", "meta", "thumb", "qa")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clones", required=True, type=Path)
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--stage", default="all", choices=("all",) + STAGES)
    a = ap.parse_args(argv)
    plan = json.loads(a.plan.read_text(encoding="utf-8"))
    setup_clones(a.clones, plan.get("channel", "cl-history"))
    a.work.mkdir(parents=True, exist_ok=True)
    todo = STAGES if a.stage == "all" else (a.stage,)
    fns = {"ground": stage_ground, "facts": stage_facts, "script": stage_script, "check": stage_check,
           "audio": stage_audio, "images": stage_images, "render": stage_render,
           "meta": stage_meta, "thumb": stage_thumb, "qa": stage_qa}
    for s in todo:
        log(f"== {s}")
        fns[s](plan, a.work)
    return 0


if __name__ == "__main__":
    sys.exit(main())
