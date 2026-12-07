"""
==========================================================
  FACTVERSE ULTIMATE ENGINE v6.0 — SPEED OPTIMIZED
  Optimized for: 12GB RAM, No GPU, Windows 11
  
  ✅ 720p processing (YouTube re-encodes, looks same)
  ✅ 2 clips per scene (variety without slowness)
  ✅ Ultrafast encoding (15-20 min per video)
  ✅ Crash-proof (handles all timeouts gracefully)
  ✅ 3 Smart Shorts per video (best moments)
  ✅ Long video uploads FIRST → URL in Shorts
  ✅ Professional thumbnails (Pillow)
  ✅ YouTube + Instagram auto-upload
  ✅ Research-based optimal posting schedule
  ✅ 20+ SEO tags per video
  
  COST: ₹0 FOREVER
==========================================================
"""

import os, sys, json, time, random, subprocess, requests, re
import pickle, textwrap, math, shutil
from datetime import datetime
from pathlib import Path

# ============================================================
# CONFIG
# ============================================================
# Portable bootstrap — resolves project base, secrets (.env), ffmpeg + dirs.
# See factverse/config.py. No more hard-coded C:/FactVerse.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from factverse import config as fv
from factverse import clone_ops

CONFIG     = fv.CONFIG
GEMINI_KEY = fv.GEMINI_KEY
PEXELS_KEY = fv.PEXELS_KEY

BASE   = fv.BASE
VIDEOS = fv.VIDEOS
SHORTS = fv.SHORTS
THUMBS = fv.THUMBS
TEMP   = fv.TEMP
MUSIC  = fv.MUSIC
FONTS  = fv.FONTS

VOICE  = fv.VOICE
RATE   = fv.RATE

_missing = fv.validate()
if _missing:
    print("⚠️  Missing prerequisites:", ", ".join(_missing))

# Brand (config-driven — rebrand in one place via config.json)
BRAND  = fv.CHANNEL_NAME
HANDLE = fv.CHANNEL_HANDLE

# v3-G.4: 1080p delivery. The screen recorder and Pexels stock are already 1080p;
# a 720p canvas threw that away and put the upload on YouTube's 720p bitrate ladder.
WIDTH = fv.VIDEO_W
HEIGHT = fv.VIDEO_H
FPS = 30
PRESET = "ultrafast"  # 10x faster than "fast" on CPU

# ============================================================
# SAFE SUBPROCESS — Never crashes on timeout
# ============================================================
def safe_run(cmd, timeout=600, label=""):
    """Run subprocess safely — returns True/False, never crashes"""
    try:
        cmd = fv.gpu_args(cmd)          # v3-CL.2: FV_ENCODER=nvenc on a local GPU render
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            # keep the last failure's stderr so unattended failures are diagnosable
            try:
                (fv.LOGS / "ffmpeg_error.log").write_text(
                    f"cmd: {' '.join(str(c) for c in cmd)[:500]}\n\n{(r.stderr or '')[-3000:]}",
                    encoding="utf-8")
            except Exception:
                pass
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        # subprocess.run already killed the child on timeout
        print(f" ⏰timeout" if not label else f" ⏰{label} timeout")
        return False
    except Exception as e:
        print(f" ❌{e}" if not label else f" ❌{label}: {e}")
        return False


# ============================================================
# GEMINI AI
# ============================================================
def gemini(prompt, model="gemini-2.5-flash-lite", retries=3):
    # Delegate to the resilient, provider-agnostic facade (retry + model fallback).
    from factverse import llm
    return llm.generate(prompt, model=model, retries=retries)

def parse_json(text):
    if not text: return None
    text = text.strip()
    text = re.sub(r'^```(?:json)?\s*','',text)
    text = re.sub(r'\s*```$','',text)
    m = re.search(r'\{[\s\S]*\}', text)
    if m:
        try: return json.loads(m.group(0))
        except: return None
    return None

def dur(f):
    try:
        r = subprocess.run(["ffprobe","-v","quiet","-print_format","json","-show_format",str(f)],
                          capture_output=True, text=True, timeout=30)
        return float(json.loads(r.stdout)["format"]["duration"])
    except: return 0


# ============================================================
# TOPIC TRACKER
# ============================================================
USED_FILE = fv.DATA / "used_topics.json"   # v3-CL: per channel

def get_used():
    if USED_FILE.exists():
        try:
            with open(USED_FILE, encoding="utf-8") as f: return json.load(f)
        except Exception: return []
    return []

def save_used(t):
    u = get_used(); u.append(t); u = u[-300:]
    with open(USED_FILE,"w",encoding="utf-8") as f: json.dump(u,f,ensure_ascii=False)


# ============================================================
# STEP 3: DOWNLOAD STOCK VIDEOS (2 clips per scene — optimized)
# ============================================================
def _slug_score(v, qwords):
    """Relevance of a Pexels result: its page URL slug describes the clip's content."""
    slug = (v.get("url") or "").lower()
    return sum(1 for w in qwords if w in slug)


# Stock no-reuse ledger: repeated identical visuals across videos are an explicitly
# named repetition signal in the inauthentic-content policy. 30-day window, hard gate.
_STOCK_LEDGER = fv.STATE / "stock_ledger.json"

def _stock_ledger():
    try:
        return json.loads(_STOCK_LEDGER.read_text(encoding="utf-8")) if _STOCK_LEDGER.exists() else {}
    except Exception:
        return {}

def _stock_recent_ids(days=30):
    cutoff = (datetime.now().timestamp()) - days * 86400
    out = set()
    for k, v in _stock_ledger().items():
        try:
            if datetime.fromisoformat(v).timestamp() >= cutoff:
                out.add(str(k))
        except Exception:
            continue
    return out

def _stock_record(ids):
    led = _stock_ledger()
    now = datetime.now().isoformat(timespec="seconds")
    for i in ids:
        led[str(i)] = now
    # keep the ledger bounded to ~1 year of entries
    if len(led) > 5000:
        led = dict(sorted(led.items(), key=lambda kv: kv[1])[-4000:])
    _STOCK_LEDGER.write_text(json.dumps(led, ensure_ascii=False), encoding="utf-8")


def dl_clips(query, out_dir, count=2):
    downloaded = []
    try:
        r = requests.get(
            f"https://api.pexels.com/videos/search?query={query}&per_page=15&size=medium&orientation=landscape",
            headers={"Authorization":PEXELS_KEY}, timeout=30)
        r.raise_for_status()
        vids = r.json().get("videos",[])
        # hard gate: never reuse a stock asset within 30 days
        blocked = _stock_recent_ids()
        vids = [v for v in vids if str(v.get("id")) not in blocked]
        # relevance first (slug ↔ query overlap), variety within the top matches
        qwords = [w for w in query.lower().split() if len(w) > 2]
        vids.sort(key=lambda v: _slug_score(v, qwords), reverse=True)
        top = vids[:max(count * 3, 6)]
        random.shuffle(top)
        vids = top + vids[len(top):]
        
        idx = 0
        used_ids = []
        for v in vids:
            if idx >= count: break
            # smallest rendition that still covers 720p — not the UHD original
            files = sorted(v.get("video_files",[]), key=lambda x:x.get("width",0))
            for f in files:
                if f.get("width",0) >= 960:
                    try:
                        dr = requests.get(f["link"], timeout=60)
                        if dr.status_code == 200 and len(dr.content) > 50000:
                            p = out_dir / f"clip_{idx}.mp4"
                            with open(p,"wb") as o: o.write(dr.content)
                            downloaded.append(str(p)); used_ids.append(v.get("id")); idx += 1; break
                    except: continue
        if used_ids:
            try: _stock_record(used_ids)
            except Exception: pass
    except: pass
    return downloaded

IMAGE_CREDITS: list = []   # v3-CL: author/licence lines for the stills used this run


def _channel_clips(q, sd, anchor="", entities=None, narration=""):
    """v3-CL: a clone's own visual source. Returns None when the channel uses Pexels
    (ToolDojo, unchanged), else a list of Ken Burns clips made from licence-clean
    stills: NASA first for `nasa`, Wikimedia Commons for both. Without a Pexels key a
    `pexels` clone falls back to Commons instead of rendering black scenes.
    v3-CL.2: `anchor` is the video's subject; every search carries it and every still
    must name it (the old 'last two words' retry is what put lumber in a Roman video)."""
    prov = str(fv.STOCK_PROVIDER or "pexels").lower()
    if prov == "pexels" and (PEXELS_KEY or not fv.CHANNEL_ID):
        return None
    from factverse import sources
    clips = []
    want = 3                       # v3-CL.6: one spare, the still check drops wrong pictures
    if prov == "nasa":
        clips = sources.image_clips(q, sd, want, provider="nasa", credits=IMAGE_CREDITS,
                                    anchor=anchor, entities=entities, narration=narration)
    if len(clips) < want:
        # NASA and Commons both number their files from 0: a second folder keeps them apart
        extra = sd / "commons" if clips else sd
        extra.mkdir(parents=True, exist_ok=True)
        clips += sources.image_clips(q, extra, want - len(clips), provider="commons",
                                     credits=IMAGE_CREDITS, anchor=anchor,
                                     entities=entities, narration=narration)
    return clips


def step3_download(script):
    # 3 clips/scene ≈ a visual cut every 5-7s — modern retention pacing
    print("\n[3/10] 📥 Downloading stock videos (3 clips per scene)...")
    scene_clips = []
    anchor, entities = "", []
    if fv.CHANNEL_ID:                # v3-CL.2: the clone video's subject (ToolDojo: none)
        from factverse import sources
        anchor = sources.topic_anchor(script)
        entities = sources.script_entities([sc.get("narration", "") for sc in script["scenes"]],
                                           anchor)
        print(f"  🎯 image subject: {anchor!r} | entities: {entities}")

    for i, sc in enumerate(script["scenes"]):
        q = sc.get("visual_query","nature")
        sd = TEMP / f"sc_{i:03d}"
        sd.mkdir(exist_ok=True)
        print(f"  📥 {i+1}/{len(script['scenes'])}: '{q}'", end=" ")

        clips = _channel_clips(q, sd, anchor, entities, sc.get("narration", ""))
        if clips is None:            # the channel uses Pexels (ToolDojo)
            clips = dl_clips(q, sd, count=3)
        if not clips and PEXELS_KEY:
            for w in q.split():
                if len(w) > 3:
                    clips = dl_clips(w, sd, count=2)
                    if clips: break
        if not clips and PEXELS_KEY:
            for t in script.get("tags",["nature"])[:3]:
                clips = dl_clips(t, sd, count=1)
                if clips: break
        
        if clips: scene_clips.append(clips); print(f"✅ ({len(clips)})")
        else: scene_clips.append([]); print("⚠️")
        time.sleep(0.3)

    if fv.CHANNEL_ID:                # v3-CL.6: look at the stills before they are used
        from factverse import sources
        scene_clips = sources.screen_clips(
            scene_clips, [sc.get("narration", "") for sc in script["scenes"]],
            f"{script.get('title', '')} ({anchor})")

    all_c = [c for cl in scene_clips for c in cl]
    for i in range(len(scene_clips)):
        if not scene_clips[i] and all_c:
            scene_clips[i] = [random.choice(all_c)]
    
    total = sum(len(c) for c in scene_clips)
    print(f"  ✅ {total} clips for {len(script['scenes'])} scenes")
    return scene_clips


# ============================================================
# STEP 4: VOICEOVER
# ============================================================
def step4_voice(script):
    print("\n[4/10] 🎙️ Generating voiceover + subtitles...")
    narration = " . . . ".join(sc.get("narration","") for sc in script["scenes"])
    
    nf = TEMP / "narration.txt"
    with open(nf,"w",encoding="utf-8") as f: f.write(narration)
    
    audio = TEMP / "voice.mp3"
    srt = TEMP / "voice.srt"
    
    ok = safe_run(["edge-tts","--voice",VOICE,"--rate",RATE,
                   "--file",str(nf),"--write-media",str(audio),
                   "--write-subtitles",str(srt)], timeout=300)
    
    if ok and audio.exists():
        mb = audio.stat().st_size/(1024*1024)
        d = dur(str(audio))
        print(f"  ✅ Voice: {mb:.1f}MB | {d:.0f}s | Subtitles: ✅")
        return str(audio), str(srt)
    print("  ❌ Voice failed"); return None, None


# ============================================================
# STEP 5: BUILD VIDEO (SPEED OPTIMIZED)
# ============================================================
def sub_durations(scene_dur, planned, survived):
    """Per-clip durations for a scene, re-timed to the clips that actually encoded.

    The scene's total must be preserved no matter how many clips landed: the
    audio is the master track and every later scene simply follows, so a scene
    that comes out short slides the WHOLE REST of the video earlier against the
    narration. `planned` is kept in the signature so the caller reads as intent.
    """
    if survived <= 0:
        return []
    return [scene_dur / survived] * survived


# ------------------------------------------------------------------
# v3-G.4b production basics (docs/spec/ai-pulse-v3g4b.md). Every ffmpeg
# arg list below is built by a pure function so tests can assert on it.
# ------------------------------------------------------------------
XFADE_S = 0.5            # dissolve length: 15 frames at FPS 30
MUSIC_VOLUME = 0.07      # bed gain under the voice (unchanged since v6)
BED_FADE_IN_S = 1.0
BED_FADE_OUT_S = 2.0


def bed_tracks():
    """Candidate beds: assets/music/bed/*.mp3, non-recursive.

    The old pick globbed assets/music/*.mp3, which is also where branding._audio
    looks for intro.mp3 / outro.mp3 — a dropped sting could become a 5-minute bed.
    """
    try:
        return sorted((MUSIC / "bed").glob("*.mp3"))
    except Exception:
        return []


def pick_bed(tracks, day_of_year: int):
    """One bed per video, by day of the year from the sorted list (radar_live.pick_track)."""
    tracks = sorted(str(t) for t in tracks)
    return tracks[day_of_year % len(tracks)] if tracks else None


def mux_args(joined, audio_path, adur, final, bgm=None):
    """Final mux: video trimmed to the narration, voice, and the optional bed.

    amix's default normalize=1 divides every input by the input count, so the
    VOICE was mixed at half gain whenever a bed existed (measured -19.8 -> -25.7
    LUFS). normalize=0 keeps the voice at unity and the bed at MUSIC_VOLUME.
    """
    tail = ["-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest",
            str(final)]
    if bgm:
        fade_out_at = max(0.0, float(adur) - BED_FADE_OUT_S)
        return ["ffmpeg", "-y", "-i", str(joined), "-i", str(audio_path), "-i", str(bgm),
                "-filter_complex",
                f"[0:v]trim=0:{adur},setpts=PTS-STARTPTS[v];"
                f"[1:a]aformat=fltp:44100:stereo,volume=1.0[voice];"
                f"[2:a]aloop=loop=-1:size=2e+09,atrim=0:{adur},aformat=fltp:44100:stereo,"
                f"volume={MUSIC_VOLUME},afade=t=in:st=0:d={BED_FADE_IN_S},"
                f"afade=t=out:st={fade_out_at:.3f}:d={BED_FADE_OUT_S}[music];"
                f"[voice][music]amix=inputs=2:duration=first:normalize=0[a]",
                *tail]
    return ["ffmpeg", "-y", "-i", str(joined), "-i", str(audio_path),
            "-filter_complex",
            f"[0:v]trim=0:{adur},setpts=PTS-STARTPTS[v];"
            f"[1:a]aformat=fltp:44100:stereo[a]",
            *tail]


def dissolve_plan(seg_scenes, n_scenes):
    """One bool per join between consecutive segments: True = dissolve, False = hard cut.

    `seg_scenes[j]` is the scene index segment j came from (a scene with no clips
    makes no segment). Hard cuts are kept where something downstream cuts the
    video on that boundary: boundary 0 (the cold-open intro sting is spliced at
    durs[0]) and boundary n-2 (the L2 insight is spliced at starts[-1]), plus any
    join that skips an empty scene, because there the narration boundary and the
    picture boundary are no longer the same instant.
    """
    plan = []
    for a, b in zip(seg_scenes, seg_scenes[1:]):
        plan.append(b == a + 1 and a != 0 and a != n_scenes - 2)
    return plan


def xfade_graph(seg_durs, plan, fps=FPS, xd=XFADE_S):
    """Filtergraph joining the segments, dissolving where `plan` says so.

    The dissolve ENDS on the narration boundary: offset = boundary - xd, and the
    incoming segment is head-padded with xd of its own first frame (tpad clone),
    so the total length is unchanged and each scene's real first frame lands on
    its boundary — a leading stat card keeps its full animated share. Offsets come
    from the PROBED segment durations, which is what the concat join lays end to
    end. Every input is re-timed to 0 and to one timebase first: the TS segments
    start at pts 1.4 s, and xfade refuses inputs whose timebases differ.
    Returns (graph, output_label), or None when the durations cannot carry it.
    """
    n = len(seg_durs)
    if n < 2 or len(plan) != n - 1:
        return None
    if any((not isinstance(d, (int, float))) or d <= xd for d in seg_durs):
        return None
    fc = []
    for i in range(n):
        pad = i > 0 and plan[i - 1]
        fc.append(f"[{i}:v]setpts=PTS-STARTPTS,fps={fps},format=yuv420p,settb=AVTB"
                  + (f",tpad=start_mode=clone:start_duration={xd}" if pad else "")
                  + f"[s{i}]")
    # Measured 2026-10-10 (ffmpeg 8.1.2): xfade emits ONE frame more than
    # offset + incoming length — the incoming's first real frame is shown twice.
    # A later xfade cuts at its own offset, so the extra frame never reaches the
    # next dissolve; but a concat after a dissolve would carry it and land that
    # hard cut (the L2 boundary) one frame late. Trim to the probed length first.
    def _trimmed(label, k, at):
        fc.append(f"{label}trim=end_frame={round(at * fps)}[t{k}]")
        return f"[t{k}]"

    cur, acc, faded = "[s0]", float(seg_durs[0]), False
    for k in range(n - 1):
        out = f"[x{k}]"
        if plan[k]:
            fc.append(f"{cur}[s{k + 1}]xfade=transition=fade:duration={xd}:"
                      f"offset={acc - xd:.3f}{out}")
        else:
            if faded:
                cur = _trimmed(cur, k, acc)
            fc.append(f"{cur}[s{k + 1}]concat=n=2:v=1:a=0{out}")
        cur, acc, faded = out, acc + float(seg_durs[k + 1]), plan[k]
    if faded:
        cur = _trimmed(cur, n - 1, acc)
    return ";".join(fc), cur


def xfade_join_args(segments, seg_durs, plan, out, xd=XFADE_S):
    """The transitions join. None when xfade_graph refuses the durations."""
    g = xfade_graph(seg_durs, plan, xd=xd)
    if not g:
        return None
    graph, label = g
    inputs = []
    for s in segments:
        inputs += ["-i", str(s)]
    return ["ffmpeg", "-y", *inputs, "-filter_complex", graph, "-map", label,
            "-c:v", "libx264", "-preset", PRESET, "-crf", "23", "-an", str(out)]


def concat_join_args(concat_file, out):
    """Today's join: concat demuxer, re-encoded (see the NOTE in step5_build)."""
    return ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c:v", "libx264", "-preset", PRESET, "-crf", "23", "-an", str(out)]


def join_scenes(segments, seg_scenes, n_scenes, joined, concat_file, ok, transitions=True,
                xfade_s=None):
    """Join the scene segments. Returns (joined_ok, status) where status is what
    follows "transitions: " in the log: "N applied", "fallback (hard cuts)" or "off".

    Fail soft: any failure of the dissolve join (graph refused, ffmpeg error,
    wrong duration) falls back to the concat join the video has always used.
    """
    plan = dissolve_plan(seg_scenes, n_scenes) if transitions else []
    if transitions and any(plan):
        try:
            args = xfade_join_args(segments, [dur(s) for s in segments], plan, joined,
                                   **({"xd": float(xfade_s)} if xfade_s else {}))
            if args and safe_run(args, timeout=900, label="xfade") and ok():
                return True, f"{sum(plan)} applied"
        except Exception as e:
            print(f"  ⚠️ transitions: {e}")
        try:
            Path(joined).unlink()
        except OSError:
            pass
        status = "fallback (hard cuts)"
    else:
        status = "0 applied" if transitions else "off"
    safe_run(concat_join_args(concat_file, joined), timeout=900)
    return ok(), status


def step5_build(script, scene_clips, audio_path, srt_path, scene_durs=None, xfade_s=None):
    print(f"\n[5/10] 🎬 Building video ({HEIGHT}p, ultrafast)...")

    adur = dur(audio_path)
    if adur <= 0: print("  ❌ Can't read audio"); return None
    print(f"  ⏱️ Audio: {adur:.0f}s ({adur/60:.1f} min)")

    num = len(scene_clips)
    # Per-scene durations from real narration timing (visuals track the story);
    # uniform split remains the fallback.
    if scene_durs and len(scene_durs) == num:
        print(f"  📐 {num} scenes, narration-synced durations")
    else:
        scene_durs = [adur / num] * num
        print(f"  📐 {num} scenes × {adur/num:.1f}s each (uniform)")

    # Clear stale segments from any earlier run sharing this temp dir
    for stale in list(TEMP.glob("seg_*.ts")) + list(TEMP.glob("sub_*.ts")):
        try: stale.unlink()
        except OSError: pass

    # Build scene segments
    segments = []
    seg_scenes = []   # scene index of each segment (an empty scene makes none)
    for i, clips in enumerate(scene_clips):
        seg = TEMP / f"seg_{i:03d}.ts"
        sdur = scene_durs[i]

        if not clips:
            continue

        if len(clips) == 1:
            cd = dur(clips[0])
            if cd <= 0: cd = 5
            loops = max(0, int(math.ceil(sdur/cd)) - 1)
            
            ok = safe_run([
                "ffmpeg","-y","-stream_loop",str(loops),
                "-i",clips[0],"-t",str(sdur),
                "-vf",f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps={FPS}",
                "-c:v","libx264","-preset",PRESET,"-crf","23",
                "-an","-f","mpegts",str(seg)
            ], timeout=600, label=f"seg{i}")
            
        else:
            # Multiple clips — join for variety
            def _encode_subs(sources, each_dur):
                out = []
                for j, clip in enumerate(sources):
                    sub = TEMP / f"sub_{i:03d}_{j}.ts"
                    cd = dur(clip)
                    if cd <= 0: cd = 5
                    loops = max(0, int(math.ceil(each_dur/cd)) - 1)

                    safe_run([
                        "ffmpeg","-y","-stream_loop",str(loops),
                        "-i",clip,"-t",str(each_dur),
                        "-vf",f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps={FPS}",
                        "-c:v","libx264","-preset",PRESET,"-crf","23",
                        "-an","-f","mpegts",str(sub)
                    ], timeout=600, label=f"sub{i}_{j}")

                    if sub.exists() and sub.stat().st_size > 1000:
                        out.append((clip, str(sub)))
                return out

            planned = len(clips)
            made = _encode_subs(clips, sdur / planned)
            # A clip that failed to encode used to just vanish, leaving the scene
            # short by its whole share — and since the audio is the master track,
            # every later scene slid earlier against the narration. Re-time the
            # survivors so the scene still fills its slot.
            if made and len(made) < planned:
                print(f"  ↻ Scene {i+1}: {planned - len(made)} clip(s) failed — "
                      f"re-timing {len(made)} to keep the scene's {sdur:.1f}s")
                durs_ = sub_durations(sdur, planned, len(made))
                made = _encode_subs([c for (c, _s) in made], durs_[0])
            subs = [s for (_c, s) in made]

            if subs:
                ci = "concat:" + "|".join(subs)
                safe_run(["ffmpeg","-y","-i",ci,"-c","copy","-f","mpegts",str(seg)],
                        timeout=300)
        
        if seg.exists() and seg.stat().st_size > 1000:
            segments.append(str(seg))
            seg_scenes.append(i)
            print(f"  ✅ Scene {i+1}/{num}", end="\r")
    
    print(f"  ✅ {len(segments)}/{num} segments ready        ")
    
    if not segments:
        print("  ❌ No segments!"); return None
    
    # Join scenes — stream-copy first (zero quality loss, near-instant);
    # re-encode only if the copy concat fails.
    print("  🔗 Joining scenes...")
    joined = TEMP / "joined.mp4"
    cf = TEMP / "concat.txt"
    with open(cf,"w") as f:
        for s in segments: f.write(f"file '{s}'\n")

    # NOTE: do NOT be tempted by `-c copy` here. Copy-concat of these TS segments
    # produces a file that REPORTS the right duration but has non-monotonic PTS,
    # so the final mux silently drops most frames (verified: 536s -> 130s).
    # Decoding + re-encoding normalizes timestamps and is the only reliable join.
    expected = sum(dur(s) for s in segments) or adur
    def _join_ok():
        return (joined.exists() and joined.stat().st_size > 100000
                and abs(dur(str(joined)) - expected) <= max(8, expected * 0.05))

    # v3-G.4b: dissolves between scenes where nothing downstream cuts the video;
    # join_scenes falls back to the concat join above on any failure.
    ok_join, how = join_scenes(segments, seg_scenes, num, joined, cf, _join_ok,
                               transitions=fv.flag("transitions", True),
                               **({"xfade_s": xfade_s} if xfade_s else {}))
    print(f"  transitions: {how}")
    if not ok_join:
        print("  ❌ Join produced wrong duration!"); return None
    
    if not joined.exists():
        ci = "concat:" + "|".join(segments)
        safe_run(["ffmpeg","-y","-i",ci,"-c:v","libx264","-preset",PRESET,
                  "-crf","25","-r",str(FPS),"-an",str(joined)], timeout=600)
    
    if not joined.exists():
        print("  ❌ Join failed!"); return None
    
    # Final: video + audio + music
    print("  🎵 Adding voiceover + music...")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    st = re.sub(r'[^\w\s-]','',script.get('title','video'))[:50].strip().replace(' ','_')
    final = VIDEOS / f"{st}_{ts}.mp4"
    
    # v3-G.4b: the bed comes from assets/music/bed/ only (CC0 tracks, see
    # SOURCES.txt there), one per video by day of the year.
    bgm = None
    if fv.flag("music_bed", True):
        bgm = pick_bed(bed_tracks(), datetime.now().timetuple().tm_yday)
        print(f"  music: bed {Path(bgm).name}" if bgm
              else "  music: no bed (assets/music/bed has no .mp3)")
    else:
        print("  music: bed off (music_bed=false)")

    ok = safe_run(mux_args(joined, audio_path, adur, final, bgm), timeout=1200)
    
    if ok and final.exists() and final.stat().st_size > 100000:
        mb = final.stat().st_size/(1024*1024)
        d = dur(str(final))
        if abs(d - adur) > max(10, adur * 0.10):
            print(f"  ❌ Mux truncated the video ({d:.0f}s vs narration {adur:.0f}s)!")
            return None
        print(f"  ✅ Video: {final}")
        print(f"  ✅ {mb:.1f}MB | {d:.0f}s ({d/60:.1f} min)")
        return str(final)
    
    # Fallback
    safe_run(["ffmpeg","-y","-i",str(joined),"-i",str(audio_path),
              "-c:v","libx264","-preset",PRESET,"-crf","23",
              "-c:a","aac","-b:a","128k","-shortest","-t",str(adur),
              str(final)], timeout=1200)
    
    if final.exists():
        print(f"  ✅ Video (simple): {final}"); return str(final)
    print("  ❌ Failed"); return None


# ============================================================
# STEP 5B: SUBTITLES
# ============================================================
def step5b_subs(video, srt):
    print("  📝 Burning subtitles...")
    out = str(video).replace(".mp4","_sub.mp4")
    # Run ffmpeg FROM the .srt's folder and reference it by bare filename. This
    # avoids the Windows drive-colon escaping that breaks the subtitles filter.
    srt_path = Path(srt)
    work = str(srt_path.parent)
    rel = srt_path.name

    style = "FontName=Arial,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BackColour=&H96000000,BorderStyle=4,Outline=1,Shadow=0,MarginV=40,Alignment=2,Bold=1"

    ok = False
    try:
        r = subprocess.run(fv.gpu_args(
            ["ffmpeg","-y","-i",str(video),
             "-vf",f"subtitles={rel}:force_style='{style}'",
             "-c:v","libx264","-preset","fast","-crf","22",
             "-c:a","copy","-movflags","+faststart", out]),
            cwd=work, capture_output=True, text=True, timeout=1200)
        ok = r.returncode == 0
        if not ok:
            try: (fv.LOGS / "subs_error.log").write_text((r.stderr or "")[-2000:], encoding="utf-8")
            except Exception: pass
    except Exception as e:
        print(f"   ⚠️ subs exception: {e}")

    if ok and os.path.exists(out) and os.path.getsize(out)>100000:
        os.replace(out, video)  # atomic: never leaves us with zero copies
        print("  ✅ Subtitles burned!")
        return video

    if os.path.exists(out):
        try: os.remove(out)
        except: pass

    srt_copy = str(video).replace(".mp4",".srt")
    try: shutil.copy2(srt, srt_copy)
    except: pass
    print("  ⚠️ Burn failed — SRT saved (see logs/subs_error.log)")
    return video


# ============================================================
# STEP 6: SMART SHORTS (Best moments + CTA)
# ============================================================
def find_best_moments(script):
    print("  🧠 AI finding best moments for Shorts...")
    all_n = "\n".join(f"[Scene {i+1}]: {sc.get('narration','')}" for i,sc in enumerate(script["scenes"]))
    
    prompt = f"""Shorts funnel designer. Every Short exists to route viewers to the full video —
pick moments and write hooks with an explicit conversion mechanism.

{all_n}

Pick 3 moments using these formats (in this order):
1. THE CLIFFHANGER — a moment that poses a question the clip will NOT fully answer;
   the full video does. Cut at maximum curiosity.
2. THE SINGLE FACT — one surprising, verifiable, sourced fact that stands alone;
   credibility is the conversion mechanism.
3. THE CLIFFHANGER (different part of the video).

Rules:
- DO NOT pick Scene 1
- Pick from different parts: early (3-5), middle (7-10), near end (12-15)
- HOOK TEXT: 4-7 words, specific and concrete (a builder audience discounts hype
  words like "insane"/"game-changing" instantly). Never overclaim.

Return ONLY JSON:
{{"moments":[
  {{"scene_num":4,"format":"cliffhanger","hook_text":"The benchmark hides one number"}},
  {{"scene_num":8,"format":"single_fact","hook_text":"54% already had an incident"}},
  {{"scene_num":13,"format":"cliffhanger","hook_text":"Why the price drop backfires"}}
]}}"""
    
    resp = gemini(prompt, model="gemini-2.5-flash-lite")
    if resp:
        try:
            d = parse_json(resp)
            if d and "moments" in d:
                print(f"  ✅ {len(d['moments'])} exciting moments found")
                return d["moments"]
        except: pass
    
    total = len(script["scenes"])
    return [
        {"scene_num":max(3,total//4),"hook_text":"You won't believe this"},
        {"scene_num":max(5,total//2),"hook_text":"This changes everything"},
        {"scene_num":max(7,total-3),"hook_text":"The shocking truth"}
    ]


def step6_shorts(video_path, script):
    print("\n[6/10] 📱 Creating 3 SMART Shorts (best moments + CTA)...")
    
    vdur = dur(video_path)
    if vdur <= 0: return []
    
    num_sc = len(script.get("scenes",[]))
    if num_sc <= 0: return []
    
    scene_dur = vdur / num_sc
    moments = find_best_moments(script)
    shorts = []
    
    for idx, m in enumerate(moments[:3]):
        sn = max(1, min(m.get("scene_num",3), num_sc))
        hook = m.get("hook_text","Watch this!")
        
        start = max(0, (sn-1) * scene_dur)
        length = min(55, vdur - start)
        if length < 15:
            start = max(0, start - 30)
            length = min(55, vdur - start)
        if length < 15: continue
        
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        sp = SHORTS / f"short_{idx+1}_{ts}.mp4"
        
        print(f"  📱 Short {idx+1}/3: Scene {sn} — '{hook}'")
        
        # Escape for FFmpeg
        he = hook.replace("'","").replace('"','').replace(":","\\:").replace("%","%%")
        
        # Video filter with hook text + channel name + CTA
        vf = (
            f"crop=ih*9/16:ih:(iw-ih*9/16)/2:0,"
            f"scale=1080:1920,setsar=1,"
            f"drawtext=text='{he}':"
            f"fontsize=48:fontcolor=white:borderw=3:bordercolor=black:"
            f"x=(w-text_w)/2:y=h/6:enable='between(t,0,3.5)',"
            f"drawtext=text='{BRAND}':"
            f"fontsize=26:fontcolor=white:borderw=2:bordercolor=black:x=20:y=30,"
            f"drawtext=text='Full Video - Link in Description!':"
            f"fontsize=32:fontcolor=yellow:borderw=2:bordercolor=black:"
            f"x=(w-text_w)/2:y=h*5/6:enable='gt(t,{length-6})',"
            f"drawtext=text='Subscribe for More!':"
            f"fontsize=28:fontcolor=red:borderw=2:bordercolor=white:"
            f"x=(w-text_w)/2:y=h*5/6+40:enable='gt(t,{length-5})'"
        )
        
        # -ss BEFORE -i (input seeking): timestamps reset to 0 so the drawtext
        # enable= windows actually match the cut, and seeking is fast.
        ok = safe_run([
            "ffmpeg","-y",
            "-ss",str(start),"-i",str(video_path),"-t",str(length),
            "-vf",vf,
            "-c:v","libx264","-preset","fast","-crf","22",
            "-c:a","aac","-b:a","128k","-movflags","+faststart",
            str(sp)
        ], timeout=600)

        if not ok or not sp.exists():
            # Fallback without text
            safe_run([
                "ffmpeg","-y",
                "-ss",str(start),"-i",str(video_path),"-t",str(length),
                "-vf","crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920",
                "-c:v","libx264","-preset","fast","-crf","22",
                "-c:a","aac","-b:a","128k",str(sp)
            ], timeout=600)
        
        if sp.exists() and sp.stat().st_size > 10000:
            mb = sp.stat().st_size/(1024*1024)
            print(f"    ✅ {sp.name} ({mb:.1f}MB)")
            shorts.append(str(sp))
        else:
            print(f"    ❌ Failed")
    
    print(f"  ✅ {len(shorts)} Smart Shorts created")
    return shorts


# ============================================================
# STEP 7: PROFESSIONAL THUMBNAIL
# ============================================================
def step7_thumb(video_path, title, thumb_text=None):
    """Thumbnail. `thumb_text` (2-4 punchy words) beats a full wrapped title for CTR;
    the title is only the fallback when no thumb_text was generated."""
    print("\n[7/10] 🖼️ Creating professional thumbnail...")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    thumb = THUMBS / f"thumb_{ts}.jpg"
    frame = TEMP / "frame.jpg"
    
    d = dur(video_path)
    seek = max(3, d*0.2)
    
    safe_run(["ffmpeg","-y","-i",str(video_path),"-ss",str(seek),
              "-vframes","1","-vf","scale=1280:720","-q:v","2",str(frame)], timeout=60)
    
    if not frame.exists():
        safe_run(["ffmpeg","-y","-i",str(video_path),"-ss","10",
                  "-vframes","1","-vf","scale=1280:720","-q:v","2",str(frame)], timeout=60)
    
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageEnhance
        
        img = Image.open(str(frame)).convert("RGB") if frame.exists() else Image.new("RGB",(1280,720),(15,15,40))
        img = img.resize((1280,720), Image.LANCZOS)
        
        img = ImageEnhance.Contrast(img).enhance(1.35)
        img = ImageEnhance.Color(img).enhance(1.5)
        img = ImageEnhance.Brightness(img).enhance(1.05)
        img = ImageEnhance.Sharpness(img).enhance(1.2)
        
        draw = ImageDraw.Draw(img, "RGBA")
        
        # Gradient overlay bottom 60%
        for y in range(280,720):
            a = int(220*((y-280)/(720-280)))
            draw.rectangle([(0,y),(1280,y+1)], fill=(0,0,0,a))
        
        # Top dark strip
        draw.rectangle([(0,0),(1280,85)], fill=(0,0,0,180))
        # Bottom red bar
        draw.rectangle([(0,712),(1280,720)], fill=(220,20,20,255))
        # Left red accent
        draw.rectangle([(0,85),(6,710)], fill=(220,20,20,255))
        
        # Font
        fl = fs = fb = None
        for fp in [str(FONTS/"Montserrat-Bold.ttf"),"C:/Windows/Fonts/arialbd.ttf",
                    "C:/Windows/Fonts/impact.ttf","C:/Windows/Fonts/arial.ttf",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]:
            try:
                fl = ImageFont.truetype(fp,64)
                fs = ImageFont.truetype(fp,34)
                fb = ImageFont.truetype(fp,30)
                break
            except: continue
        if not fl: fl=fs=fb=ImageFont.load_default()
        
        # Headline text: short punchy thumb_text (huge) beats the full title (small)
        if thumb_text:
            big = None
            for fp in [str(FONTS/"Montserrat-Bold.ttf"),"C:/Windows/Fonts/arialbd.ttf",
                        "C:/Windows/Fonts/impact.ttf",
                        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]:
                try: big = ImageFont.truetype(fp, 108); break
                except: continue
            big = big or fl
            lines = textwrap.wrap(thumb_text.upper(), width=13)[:2]
            fl_use, line_h, y = big, 122, (430 if len(lines) == 1 else 350)
        else:
            lines = textwrap.wrap(title, width=20)[:3]
            fl_use, line_h, y = fl, 76, 380
        for line in lines:
            bb = draw.textbbox((0,0),line,font=fl_use)
            tw = bb[2]-bb[0]
            x = (1280-tw)//2
            # Shadow
            draw.text((x+4,y+4),line,font=fl_use,fill=(0,0,0,255))
            # Outline
            for ox in range(-3,4):
                for oy in range(-3,4):
                    if abs(ox)+abs(oy)>0:
                        draw.text((x+ox,y+oy),line,font=fl_use,fill=(0,0,0,220))
            # High-visibility yellow-on-dark (highest thumbnail contrast combo)
            draw.text((x,y),line,font=fl_use,fill=(255,214,10,255) if thumb_text else (255,255,255,255))
            y += line_h
        
        # Branding: red circle + play button + name
        draw.ellipse([(15,25),(45,55)], fill=(220,20,20,255))
        draw.polygon([(25,30),(25,50),(40,40)], fill=(255,255,255,255))
        draw.text((55,27),BRAND.upper(),font=fb,fill=(255,255,255,240))
        
        # MUST WATCH badge
        badge = "MUST WATCH"
        bb = draw.textbbox((0,0),badge,font=fs)
        bw = bb[2]-bb[0]
        draw.rectangle([(1280-bw-50,15),(1280-15,65)], fill=(220,20,20,240))
        draw.text((1280-bw-35,18),badge,font=fs,fill=(255,255,255,255))
        
        
        img.save(str(thumb),"JPEG",quality=95)
        print(f"  ✅ Thumbnail: {thumb}")
        if frame.exists(): frame.unlink()
        return str(thumb)
    
    except Exception as e:
        print(f"  ⚠️ Pillow: {e}")
    
    # FFmpeg fallback
    safe_run(["ffmpeg","-y","-i",str(video_path),"-ss",str(seek),"-vframes","1",
              "-vf","scale=1280:720,eq=contrast=1.3:saturation=1.4","-q:v","2",
              str(thumb)], timeout=60)
    
    if thumb.exists(): print(f"  ✅ Thumbnail: {thumb}"); return str(thumb)
    return None


# ============================================================
# STEP 8: METADATA FOR SHORTS
# ============================================================
def step8_meta(script, n=3):
    print("\n[8/10] 📝 Generating metadata...")
    prompt = f"""Video: "{script['title']}"
Create metadata for {n} YouTube Shorts. Each DIFFERENT title at most 70 chars INCLUDING " #Shorts":
name the concrete thing the clip shows (the model, tool, company or number). No hype words
(no "mind-blowing", "exposed", "meltdown", "unlock", "secrets", "shocking", "insane"), no
all-caps words, never a claim the clip does not make.
Each Instagram caption: hook emoji + 2 sentences + "Follow @{HANDLE}!" + 20 hashtags.
Return ONLY JSON:
{{"shorts_meta":[{{"title":"...#Shorts","description":"...","instagram_caption":"..."}}]}}"""
    
    resp = gemini(prompt, model="gemini-2.5-flash-lite")
    if resp:
        try:
            d = parse_json(resp)
            if d and "shorts_meta" in d:
                print(f"  ✅ {len(d['shorts_meta'])} metadata sets")
                return d["shorts_meta"]
        except: pass
    
    return [{"title":f"{script['title'][:70]} Part {i+1} #Shorts",
             "description":f"🤖 {script['title']} — full breakdown on {BRAND}. #Shorts #AI #ArtificialIntelligence #TechNews",
             "instagram_caption":f"🤖 {script['title']}\nFollow @{HANDLE}!\n#ai #artificialintelligence #technews #machinelearning #tech"} for i in range(n)]


# ============================================================
# YOUTUBE UPLOAD (With retry)
# ============================================================
def yt_auth():
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    # analytics scope: nightly performance collector; force-ssl: posting the
    # shorts->full-video comment. One consent covers everything.
    SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
              "https://www.googleapis.com/auth/youtube",
              "https://www.googleapis.com/auth/youtube.force-ssl",
              "https://www.googleapis.com/auth/yt-analytics.readonly"]
    creds = None
    tok = fv.DATA/"youtube_token.pickle"   # v3-CL: each channel has its own token
    # v3-CL: a clone may bring its own OAuth client (its own Cloud project = its own
    # 10,000-unit Data API quota); otherwise the shared one at BASE is used
    secret = fv.DATA/"client_secret.json"
    if not secret.exists():
        secret = BASE/"client_secret.json"
    
    if tok.exists():
        with open(tok,"rb") as f: creds = pickle.load(f)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try: creds.refresh(Request())
            except: creds = None
        if not creds:
            if os.environ.get("GITHUB_ACTIONS") or os.environ.get("CI"):
                # Headless runner: an interactive OAuth flow would hang until the job
                # timeout. Fail fast and loudly so the alert fires instead.
                print("  ❌ YouTube token invalid/expired and cannot re-auth headlessly.")
                print("     Fix: run `python scripts/factverse_engine.py auth` locally,")
                print("     then update the YT_TOKEN_B64 GitHub secret.")
                return None
            if not secret.exists():
                print("  ❌ client_secret.json missing!"); return None
            flow = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES)
            creds = flow.run_local_server(port=8090, prompt="consent")
        with open(tok,"wb") as f: pickle.dump(creds,f)
    return creds

def yt_upload(path, title, desc, tags, thumb=None, is_short=False, retries=3, publish_at=None):
    """Upload a video. With publish_at (RFC3339 UTC), uploads PRIVATE and lets
    YouTube auto-publish at that time — the platform holds the release queue."""
    label = "Short" if is_short else "Video"
    when = f" (scheduled {publish_at})" if publish_at else ""
    print(f"\n  📤 {label} → YouTube{when}...", end=" ")
    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        
        creds = yt_auth()
        if not creds: print("❌ Auth failed"); return None
        
        yt = build("youtube","v3",credentials=creds)
        title = re.sub(r'[<>]', '', str(title))
        if is_short and "#Shorts" not in title: title = title[:90]+" #Shorts"

        # Fix tags: remove special chars, limit total to 500 chars (YouTube limit)
        clean_tags = []
        total_chars = 0
        for t in tags:
            t = str(t).strip()
            t = re.sub(r'[^a-zA-Z0-9 ]', '', t).strip()
            if len(t) < 2: continue
            if len(t) > 50: t = t[:50]
            if total_chars + len(t) > 400: break
            clean_tags.append(t)
            total_chars += len(t)

        # YouTube's description limit is 5000 BYTES — truncate on bytes, keep valid UTF-8
        desc_b = re.sub(r'[<>]', '', str(desc)).encode("utf-8")[:4900]
        desc = desc_b.decode("utf-8", errors="ignore")

        body = {"snippet":{"title":title[:100],"description":desc,
                           "tags":clean_tags,"categoryId":clone_ops.category_id(),
                           "defaultLanguage":"en","defaultAudioLanguage":"en"},
                "status":{"privacyStatus":"public","selfDeclaredMadeForKids":False}}
        # HARD RULE: containsSyntheticMedia stays OFF. YouTube requires that
        # disclosure only for realistic altered content (fabricated people or
        # events); narrated explainers over licensed stock footage do not meet
        # that bar, and the "AI" badge suppresses click-through. If the channel
        # ever ships realistic synthetic VISUALS, revisit this line.
        if clone_ops.private_only():
            # v3-CL.5: the one choke point. Private means private, whatever slot was passed.
            body["status"]["privacyStatus"] = "private"
        elif publish_at:
            body["status"]["privacyStatus"] = "private"
            body["status"]["publishAt"] = str(publish_at)

        # growth C6 2026-12-05: translated title + first paragraph for the markets that search
        # this niche (factverse/localize.py, config upload_languages). Fail soft: None = as before.
        parts = "snippet,status"
        try:
            from factverse import localize
            locs = localize.localizations(body["snippet"]["title"], body["snippet"]["description"])
        except Exception:
            locs = None
        if locs:
            body["localizations"] = locs
            parts = "snippet,status,localizations"
            print(f"(+{len(locs) - 1} languages)", end=" ")

        for attempt in range(retries):
            try:
                media = MediaFileUpload(path,mimetype="video/mp4",resumable=True,chunksize=5*1024*1024)
                req = yt.videos().insert(part=parts,body=body,media_body=media)
                resp = None
                last = 0
                conn_retries = 0
                while resp is None:
                    try:
                        st, resp = req.next_chunk()
                        if st:
                            p = int(st.progress()*100)
                            if p >= last+10: print(f"{p}%",end=" "); last=p
                    except Exception as ce:
                        if ("10054" in str(ce) or "Connection" in str(ce)) and conn_retries < 12:
                            conn_retries += 1
                            print("↻",end=" "); time.sleep(5); continue
                        else: raise
                
                vid = resp["id"]
                url = f"https://youtube.com/watch?v={vid}"
                print(f"✅ {url}")
                
                if thumb and not is_short and os.path.exists(thumb):
                    try:
                        yt.thumbnails().set(videoId=vid,
                            media_body=MediaFileUpload(thumb,mimetype="image/jpeg")).execute()
                        print(f"  🖼️ Thumbnail uploaded ✅")
                    except: print(f"  🖼️ Verify channel: youtube.com/verify")
                return url
            except Exception as e:
                if attempt < retries-1:
                    w = (attempt+1)*20
                    print(f"\n  ⚠️ Retry {attempt+1} in {w}s...")
                    time.sleep(w)
                else: print(f"\n  ❌ {e}"); break
        return None
    except Exception as e:
        print(f"❌ {e}"); return None


def yt_playlist_add(video_url, playlist_title):
    """Binge architecture: put the video into its topic playlist (created on
    first use). Playlists feed 'watch next' and lift session duration.
    Best-effort — never fails the pipeline."""
    try:
        vid = video_url.split("v=")[-1].split("&")[0]
        from googleapiclient.discovery import build
        creds = yt_auth()
        if not creds: return None
        yt = build("youtube","v3",credentials=creds)
        pid = None
        resp = yt.playlists().list(part="snippet", mine=True, maxResults=50).execute()
        for p in resp.get("items", []):
            if p["snippet"]["title"].strip().lower() == playlist_title.strip().lower():
                pid = p["id"]; break
        if not pid:
            created = yt.playlists().insert(part="snippet,status", body={
                "snippet": {"title": playlist_title,
                            "description": f"{playlist_title} — {BRAND}"},
                "status": {"privacyStatus": "public"}}).execute()
            pid = created["id"]
            print(f"  📚 Created playlist: {playlist_title}")
        yt.playlistItems().insert(part="snippet", body={
            "snippet": {"playlistId": pid,
                        "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
        print(f"  📚 Added to playlist: {playlist_title}")
        return True
    except Exception as e:
        print(f"  📚 Playlist skipped ({str(e)[:120]})")
        return None


def yt_comment(video_url, text):
    """Post a channel comment on a video (e.g. the full-video link on a Short).
    Best-effort: needs the youtube.force-ssl scope — if the current token predates
    that scope, this logs and moves on. Never fails the pipeline."""
    try:
        vid = video_url.split("v=")[-1].split("&")[0]
        from googleapiclient.discovery import build
        creds = yt_auth()
        if not creds: return None
        yt = build("youtube","v3",credentials=creds)
        yt.commentThreads().insert(part="snippet", body={
            "snippet": {"videoId": vid,
                        "topLevelComment": {"snippet": {"textOriginal": text[:9000]}}}
        }).execute()
        print(f"  💬 Comment posted on {vid}")
        return True
    except Exception as e:
        print(f"  💬 Comment skipped ({str(e)[:120]})")
        return None


# ============================================================
# INSTAGRAM UPLOAD
# ============================================================
def ig_upload(path, caption):
    # Credentials come from .env / environment ONLY — never from committed config.json
    user = fv.IG_USER
    pw = fv.IG_PASS
    if not user or not pw or "PASTE" in user: return None
    print(f"  📤 Reel → Instagram...",end=" ")
    try:
        from instagrapi import Client
        cl = Client()
        sess = BASE/"ig_session.json"
        if sess.exists(): cl.load_settings(str(sess)); cl.login(user,pw)
        else: cl.login(user,pw); cl.dump_settings(str(sess))
        cl.clip_upload(path, caption[:2200])
        print("✅"); return True
    except Exception as e: print(f"❌ {e}"); return None


# ============================================================
# REPORT
# ============================================================
def _rel(p):
    """Store paths relative to the project base — portable and machine-agnostic."""
    if not p: return p
    try: return Path(p).resolve().relative_to(BASE.resolve()).as_posix()
    except Exception: return str(p)

def save_report(script,video,shorts,thumb,meta,yt_url=None,yt_shorts=None,status=None):
    print("\n[9/10] 📊 Saving report...")
    if status is None:
        # honest default: publishing succeeded only if a URL came back
        status = "PUBLISHED" if yt_url else "RENDER_ONLY"
    report = {"timestamp":datetime.now().isoformat(),"title":script.get("title",""),
              "description":script.get("description",""),
              "tags":script.get("tags",[]),"video":_rel(video),
              "shorts":[_rel(s) for s in (shorts or [])],
              "thumbnail":_rel(thumb),"youtube_url":yt_url,"youtube_shorts":yt_shorts or [],
              "shorts_meta":meta,"format":script.get("format",""),"status":status}
    log = fv.OUTPUT/"production_log.json"
    logs = []
    if log.exists():
        try:
            with open(log,encoding="utf-8") as f: logs = json.load(f)
        except: logs = []
    logs.append(report)
    logs = logs[-400:]  # bounded: this file is committed by CI every day
    with open(log,"w",encoding="utf-8") as f: json.dump(logs,f,indent=2,ensure_ascii=False)
    print(f"  ✅ Saved [{status}] ({len(logs)} total)")
    return report


# ============================================================
# CLEANUP
# ============================================================
def cleanup():
    print("  🧹 Cleaning...",end=" ")
    c = 0
    for i in TEMP.rglob("*"):
        if i.is_file():
            try: i.unlink(); c+=1
            except: pass
    for i in sorted(TEMP.rglob("*"),reverse=True):
        if i.is_dir():
            try: i.rmdir()
            except: pass
    print(f"{c} files ✅")


# ============================================================
# ENTRY
# ============================================================
if __name__ == "__main__":
    m = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    if m == "auth":
        print("YouTube Auth...")
        c = yt_auth()
        if c: print("Success!")
    else:
        print("This module is a render/upload library. Entry point:")
        print("    python -m factverse.ai_pipeline [publish]")
        sys.exit(2)
