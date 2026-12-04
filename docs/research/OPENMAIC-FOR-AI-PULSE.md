# OpenMAIC for AI Pulse (ToolDojo) — research and decided design

Date: 2026-12-04. Branch `feat/maic-explainers`. Contract: `docs/spec/ai-pulse-maic.md`.

## 1. What OpenMAIC is and does

OpenMAIC (`E:\House\D\Temp\Open-Maic\OpenMAIC`, MIT) is a Next.js/TypeScript "AI classroom".
Upstream it turns a topic or document into an interactive course (slides, quizzes, whiteboard,
two AI teachers). The owner's fork adds a **Lesson Studio** that exports a lesson as an MP4.
The lesson the owner liked is `E:\House\D\Temp\Open-Maic\showcase\lesson.mp4` (5:57, 1280x720,
"AI agents explained"); the newest code lives in the sibling worktree `OpenMAIC-p4`.

### Pipeline (Lesson Studio, `demo/studio/server.mjs`, `demo/pipeline.demo.ts`)

| Stage | What happens | Output | Time on the liked run |
|---|---|---|---|
| Author | ChatGPT driven through the owner's logged-in web page (no API, no per-call cost); code checks every answer and sends repair prompts (`demo/studio/author.ts`, `number-gate.ts`) | `plan.json`, `lesson.json`, `lesson.animated.json`, `review.json` | 1,948 s |
| Voice | Kokoro-82M (`kokoro-onnx`) on CPU, voice `af_heart`, speed 0.87, one sentence per call, 0.25 s gaps; clips outside 120-160 wpm are re-voiced | MP3 per clip | 664 s |
| Frames | Playwright PNGs, only for scenes that cannot animate | PNG | 118 s |
| Project | One HTML page with ONE paused GSAP timeline, fonts, audio, subtitles | `index.html` (384 KB) | 73 s |
| Render | HyperFrames 0.7.60: headless Chrome seeks the timeline frame by frame, ffmpeg encodes (NVENC when present), 2 capture workers locally | MP4 | 983 s |

Total ~63 min of compute, 86 min wall clock on an RTX 3070 Ti / 32 GB PC. Cost: zero API
spend (ChatGPT subscription only). Upstream OpenMAIC instead makes ~42 paid LLM calls per course.

### Visual language (from `lib/video-export/animated/schema.ts`, `emit-hyperframes/effects.ts`)
- Dark boards (`#0b162b`, text `#f4f7ff`) or white boards; rounded node cards (`#244b79` fill,
  `#afc3dd` muted text), amber highlight `#f5bb55`, green "correct" `#39d5a1`.
- Six animation primitives: reveal 500 ms `power2.out`; draw (stroke-dashoffset) 1200 ms;
  transform 800 ms; value tween 1500 ms; **focus** (others dimmed to 0.5 over 300 ms);
  camera 1000 ms. Every event is cued to a narration word (`{cue, offsetMs}`).
- **Laser pointer**: a red dot with glow flying in over 0.5 s, a ring pulsing to 2.8x every
  1.8 s. **Spotlight**: everything else dimmed to 0.5.
- Captions burned at the bottom; content never enters the caption band.

### What carries over, and what does not
| Reusable | How AI Pulse uses it |
|---|---|
| The idea that a board is a **pure function of time** (seek t, screenshot, encode) | AI Pulse already renders the storyboard Short this way; the explainer page follows the same contract (`__ready / __load / __seek`) |
| Focus/dim 0.5, laser dot + 2.8x ring every 1.8 s, reveal 0.5 s, cue-timed events | Re-implemented in plain JS in `assets/explainer/explainer.html` with the same values |
| The lesson palette | Merged with the channel's own colours in `assets/brand/tokens.css` |
| Inter variable font (OFL 1.1, Latin subset) | Extracted to `assets/explainer/inter-var.woff2` with its licence |
| Kokoro voice settings | Measured in the voice shoot-out; not the pick (see the spec) |

| Not reused | Why |
|---|---|
| GSAP | "GreenSock Standard License", not open source — the board animates with 20 lines of easing math instead |
| HyperFrames CLI / Node render service | A Node toolchain and 4-8 GB render service on a PC with ~9 GB free; Python Playwright already does the same seek-and-capture |
| ChatGPT-in-a-browser authoring | The daily run is unattended in CI. The board is one extra field in the existing Gemini script call instead (zero extra calls) |
| 6-minute lessons | AI Pulse long-forms are 2-4 min; the explainer is a 6-45 s segment inside them |

Speed on this laptop: a 20 s board is ~300-450 screenshots (full rate only while something
moves, 6 fps while still) and renders in about a minute; a 2 s sting in ~20 s.

## 2. Decided design

| Surface | Explainer use | Status |
|---|---|---|
| **Long-form, every lane** (news, evergreen, roundup, tool, debate) | ONE "how it works" board REPLACES the clips of the scene that explains the mechanism (6-45 s), steps appear on the words that speak them | Built, switch `explainers` |
| **Learning Short** (45-60 s, vertical) | A whole Short that teaches one little-known hack: the board in 1080x1920, voice, karaoke captions, brand end card | Built as a renderer (`scripts/make_maic_samples.py short`); a scheduled lane is a later phase (below) |
| **Weekly "AI hack" long-form** | 3-4 min, 3 hacks, one board each, written by the same writer call | Designed only — needs a publish slot decision; see `docs/PHASES.md` row v3-MAIC.2 |
| Recovery cohort tool videos | The board is generated graphics, not stock, so it is allowed under D9; never scene 1 (the opening/evidence) and never the last scene | Same seam, no special case |
| Pilot A opening-contract videos | No board and no lower third — the contract owns the first scenes and is measured on the encoded file | Skipped by `arm` |

Why "replace one scene" and not "insert a segment": a scene's time is split equally between its
clips (CLAUDE.md), and the narration is one continuous audio track. Inserting extra seconds would
need extra narration and would shift every caption and chapter; replacing the visuals of the scene
that already explains the mechanism costs nothing in timing and keeps captions exact.

## 3. Brand pack (premium feel)
One colour system for every generated surface (tokens.css), and three deterministic pieces:
- **Sting** (2.0 s): the channel's pulse line draws, the two-tone wordmark rises, tagline, light
  sweep. Replaces the Pillow bumper when `brand_pack` is on (fallback: the old bumper).
- **Lower third** (4.5 s): name + tagline, bottom-left above the caption band, 0.5 s into scene 2.
- **Title card**: the explainer's own opening beat (kicker "HOW IT WORKS" + title wipe).
- **Transitions**: the existing scene dissolves plus the brand wipe that opens every board.
- **End card**: closes the learning Short.
The recovery cohort's D5 (no sting at 0:00) still holds: the cohort path never calls the sting.

## 4. Voice
The owner hears today's voices as not human. Measured shoot-out in the spec ("Voice"); the pick is
the config default with the free route kept: `tts_provider` = `edge` (switch back with `kokoro`).
