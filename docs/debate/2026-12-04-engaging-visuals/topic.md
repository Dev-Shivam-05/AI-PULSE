# Topic: make the 3 clone channels genuinely watchable, at ~0 cost

Owner's words (Hinglish, translated): "The viewer must like it and understand it. Not 'pick up
stock footage and put voice with captions on it' - it must make the viewer take an interest.
Costs must not go up. At night, if the PC is on, a browser window should open (like our ChatGPT
review rounds) and produce everything that is needed." He will log one Gmail per channel into its
own Chrome profile; his ChatGPT subscription is the free image/text desk.

## The three channels (already built, not yet public)
| id | niche | name | voice | palette (bg / accent / accent2 / accent3, RGB) |
|---|---|---|---|---|
| cl-space | space & astronomy explainers (+ a live data board) | Starward Explained | en-US-AndrewNeural | 6,10,28 / 255,196,77 / 94,140,255 / 170,120,255 |
| cl-history | history documentaries | Chronicle Lane | en-GB-RyanNeural | 24,18,12 / 212,166,82 / 176,74,46 / 230,214,180 |
| cl-world | "how the world works": geography, trade, infrastructure | World Mechanisms | en-US-AvaNeural | 8,20,26 / 45,212,191 / 56,189,248 / 250,204,21 |

Scripts: 1,250-1,800 words, 20-24 scenes of 60-80 words (8-12 min at ~150 wpm), grounded in one
Wikipedia article (fact-check + 8 % verbatim-overlap gates). 2 Shorts per long-form (crops today).
4 long-forms per channel per week at start.

## What the video looks like TODAY (the problem)
- Each scene = Wikimedia Commons / NASA photos, each shown 14 s with a slow Ken Burns zoom,
  1920x1080, plus burned-in word captions, a citation chip, and occasional generated "stat cards".
- Measured on 2026-12-04 QA sheets (12 frames each): only 5/12 (history), 6/12 (world), 6/12
  (space) frames were even on-topic before a relevance fix. Even when on-topic it is exactly the
  "stock + voice + captions" slideshow the owner rejects.
- Tools we have: ffmpeg 8.1 (xfade, zoompan, overlay, drawtext, ASS captions via libass,
  ebur128), Pillow, headless Chromium/Playwright (we already render HTML "stat cards" and
  "storyboard" pages to frames), an RTX GPU for h264_nvenc, Kokoro + edge-tts, faster-whisper word
  timings. Generated cards are 1280x720 layouts scaled to 1080p.

## Budget facts
- Images: ChatGPT web, one image per request, ~1-2 min each; our own rule is strictly sequential
  (one at a time, save the file, delete the chat). Realistically 20-40 images per night across
  all channels. 3 channels x 4 videos/week = 12 videos/week, ~1.7 videos per night.
- So roughly 12-20 generated illustrations per 10-minute video, unless images are re-used
  (a per-channel library of recurring backgrounds, characters, maps, props).
- Everything else must be code-drawn or public-domain.

## Agenda
1. Per niche (space / history / world): what is the single most engaging FACELESS visual format
   we can automate at ~0 cost? Name the recipe: illustration style (one consistent style per
   channel - which?), ratio of generated illustration vs code-drawn animation vs archival PD
   images, shots per minute, and what NOT to do.
2. 2.5D parallax from a single still (foreground/midground/background split): is it worth it when
   automated (ChatGPT can be asked for separate layers on flat colour/transparent backgrounds, or
   we depth-split with a local model)? Exact camera-move recipe (speed, duration, easing) that reads
   as "documentary" and not as cheap.
3. Code-drawn signature animations: animated map with moving arrows / territory fills (history,
   world), timeline scrubber, scale comparisons and orbit diagrams (space), flow diagrams (world).
   Which 3-4 templates per niche give most of the value, and what data do they need from the script?
4. Kinetic typography and captions: full word captions vs only key lines vs none; how big, where,
   how often. Does dropping full captions hurt retention for this audience?
5. Story structure that holds retention over 8-12 min without a face: cold-open hook (first 30 s),
   open loops, chapter beats, mid-video re-hooks, payoff. Give a beat sheet with seconds, and the
   exact instructions the script LLM must follow (fields it must emit per scene: e.g. visual type,
   map data, on-screen key line).
6. Sound design at ~0 cost: generated ambience/drones, whooshes on transitions, map-movement
   sounds, music-free or code-generated beds; loudness targets (voice vs bed in LUFS).
7. A retention rubric we can score automatically or by reading a 12-frame QA sheet before
   publishing: list 8-10 checkable criteria with pass thresholds (e.g. "no shot held > N s",
   "a visual change every N s", ">= N% of frames on-topic", "one signature animation per chapter").
