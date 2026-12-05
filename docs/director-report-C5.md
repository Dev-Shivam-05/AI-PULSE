# Director report — C5 — video quality v3 (AI Pulse + OpenMAIC explainers) — 2026-12-05

Branch `feat/maic-explainers` (worktree `E:/House/E/YOUTUBE/AI-PULSE-maic`). All commits are "quality: ...".
Contract: `docs/spec/ai-pulse-quality-v3.md`. Board row: `docs/PHASES.md` v3-MAIC.1c.
C6's metadata/upload/scheduler scripts were not touched.

## How to turn it on (C6 / daily pipeline)
- **One switch: `quality_v3`.** Set `"quality_v3": true` in `config.json`, or env `QUALITY_V3=1` in the
  publish workflow. Off by default, and pinned off for the test suite in `tests/conftest.py`.
- Motion diagrams also need `explainers` on (they replace the MAIC.1 board when both are on).
  The voice polish, eased transitions, text checks and knowledge rules only need `quality_v3`.
- Everything fails soft. A failed diagram keeps the scene's clips. A failed crossfade falls back to
  the old join. Captions that fail the text check are rebuilt at 3 words per phrase; if they still
  fail, the run prints `::warning::` and publishes anyway. A failed polish keeps the raw voice.

## What changed
| # | Task | What exists now |
|---|---|---|
| 1 | Voice | `factverse/voicepolish.py`: light denoise, 70 Hz high-pass, −2 dB at 250 Hz, +1.5 dB at 2.5 kHz, a pink room-tone floor (gaps were −120 dB digital silence, now about −75 dB), a measured linear gain to −16 LUFS and a limiter. Timing is untouched (length checked to within 0.1 s). |
| 2 | Transitions | Eased cubic in-out crossfades of 0.4 s between scenes AND between clips inside a scene (these were hard cuts). Crossfades only, so no direction can clash and there are no wipes. Hard cuts are kept at the sting and the L2 insight. The existing Ken Burns push-in on stills and the ducked bed are unchanged. |
| 3 | Text | `factverse/textcheck.py`. Minimum sizes: long-form body 44 px and titles 72 px; Shorts body 56 px and titles 72 px. At most 2 lines, no overflow, inside the safe area, no overlap with the title, and clear of the caption band. Captions are MEASURED with the drawn font at video px. Strict mode (samples) fails the render. |
| 4 | Motion diagrams | `factverse/flowanim.py` + `assets/explainer/flow.html`. Input is nodes + edges JSON, laid out on the writer's row/col grid or as a chain. Each box pops in on its spoken cue, its arrow draws, 2 amber packets travel every live arrow, the active box is amber with a glow while older boxes dim, and the last 1.2 s is a recap. Deterministic frames at 30 fps. |
| 5 | Knowledge | `factverse/knowledge.py`. Writer rules: a number in digits per scene, one real example per point, a "why it matters" line, and banned filler. A `sources` field (in `_CARRY`) becomes a `Sources:` block in the description, but ONLY for https URLs that appear verbatim in what the writer was given. |
| 6 | Samples | RAG explainer, below. |

Also fixed:
- The stat-card fallback label was cut mid-word ("Wikipedi"); it now cuts on a word boundary.
- Under `quality_v3`, the lower third now waits for a stat card that opens scene 2 (it covered the card's label).

## Samples (not committed; in the worktree)
- **Long:** `output/quality_v3/sample_long.mp4`, 130.3 s, 1920x1080, 30 fps.
  - Audio is −16.2 LUFS with a peak of −3.8 dBFS. There are 0 decode errors.
  - The diagram replaces scene 3 (37 s, 7 boxes).
  - 4 eased transitions; 3 sources in the description.
  - Voice: edge Emma + polish, which is what CI will speak.
- **Short:** `output/quality_v3/sample_short.mp4`, 36.7 s, 1080x1920.
  - Audio is −16.8 LUFS with a peak of −4.2 dBFS. There are 0 decode errors.
  - 4-step vertical diagram; reveals at 0.6, 10.1, 14.9 and 18.1 s, then the recap and the end card.
  - Voice: Chatterbox + polish.
- **Contact sheets (1 frame per 10 s; the Short every 5 s):** `output/quality_v3/contact_long.png`, `output/quality_v3/contact_short.png`.
  - Every frame was read.
  - Extra frames were read for the stat card (17–23 s) and the Short's end (33.5–36.5 s).
- Text reports: `output/quality_v3/long_diagram_text.json` and `short_diagram_text.json`. Every text is at or above its minimum, ≤ 2 lines, and has no overflow.

## Voice choice and why
- **Daily CI: edge Emma +10% + polish.**
  - The GPU (RTX 3070 Ti, 8 GB) had 6.5 GB held by the PIS Indic ASR server, so it was not used.
  - On CPU, Chatterbox took 29 min for 34.6 s of speech, so CI cannot speak it.
- **Local renders: Chatterbox original + polish**, wherever `chatterbox_python` is set. It is the most expressive voice (pitch movement 5.0–5.8 semitones vs Emma 4.5).
- **The chain was picked by a blind A/B scored with UTMOS-22** (predicted MOS, 1–5):
  - The takes are A–D, shuffled with seed 20261205; the key is in `output/quality_v3/voice_ab/key.json`.
  - Then came an ablation (`scripts/voice_ablation_v3.py`) that removes one step at a time.
  - Result: the de-esser and the compressor each LOWERED the score for both voices, so both were dropped.

| Chain | Chatterbox | Edge Emma |
|---|---|---|
| raw, loudness only | 4.281 | 4.448 |
| first chain (with de-esser + compressor) | 4.303 | 4.148 |
| without de-esser | 4.391 | 4.369 |
| without compressor | 4.382 | 4.291 |
| without denoise | 4.127 | 4.210 |
| **final chain** | **4.436** | **4.433** |

For Chatterbox the final chain is the best result measured (+0.16 over raw). For Emma it is level with raw
(−0.015) and adds the room-tone floor and the exact −16 LUFS. The trade-off is about 1 dB more 5–9 kHz
"s" energy, from the presence lift. A light de-esser did not change that number or the score.
**Not tested:** Piper. Kokoro had already scored lower in the MAIC.1b shoot-out.

## Checks that pass
- `test_quality_v3` (21 tests) + `test_maic_explainers` + `test_pipeline_logic` + `test_r2_cohort`:
  **377 passed, 0 failed** (2 min 13 s). These are the files that cover the changed engine and pipeline
  code. The tests run no ffmpeg, LLM or network.
- **The full suite was NOT run:** Radar Live (`run_long.py`) was streaming on this PC, and the project
  rule forbids the full suite while live (commit memory).
- Strict text check on both samples: diagram texts and captions pass.
- Loudness: −16.2 / −16.8 LUFS (target −16, within 1 LU); 0 decode errors on both.
- Transitions: 4 eased crossfades in the long sample; a mid-crossfade frame was seen at 1:45 and it is clean.

## Known issues (not fixed)
1. **Wikipedia stills.**
   - The floating table-of-contents button overlaps the top-left of the text.
   - The "Source: arxiv.org" chip shows on Wikipedia pages and overlaps arXiv's "Donate / Log in".
   - Both are pre-existing behaviour of the citation chips.
2. **The stat-card source chip is about 40 px**, below the 44 px rule. It is drawn by Pillow and the text check does not cover it.
   The stat card also appears before the narration speaks its number. Both are pre-existing.
3. **The Short is 36.7 s**, while the MAIC spec gives 45–60 s for learning Shorts. After the last reveal at 18 s,
   only the packets move until the recap.
4. **Whisper spelling in captions:** "Open AI's" and "Chat bots".
5. **Ken Burns covers page stills only.** Diagrams carry their own motion.
6. **The Chatterbox long narration was not produced** (CPU too slow); the long sample speaks Emma.
7. **The knowledge rules are covered by tests only.** There is no Gemini key here, so the sample script is a hand-written
   fixture under those rules (`scripts/quality_v3_fixture.py`).

## Owner / Director next
- Watch the two samples. Then one word: turn `quality_v3` on for the daily run (C6 sets the flag or env).
- For Chatterbox in daily uploads, a GPU is needed: this PC's GPU while the ASR server is off, or a paid runner.

## Readability fix after the Director review (13:45 IST)
**The review:** the captions sat directly on Wikipedia/arXiv screenshots and overlapped page text,
and the line at 1:15, "about refunds", read as off-topic.

**What changed** (commit `83933da`; all of it under `quality_v3`):
1. **Caption band (spec X11).**
   - The bottom of the frame, y 820 to 1080, is now one full-width plate (the existing caption band, X5).
   - The frame behind it is blurred (boxblur 10) and covered with black at 0.85.
   - So a caption never sits on readable page text.
2. **Contrast check (spec X12).**
   - Every caption colour must reach at least 4.5:1 against the band's worst possible background
     (black 0.85 over pure white).
   - Every caption line must sit inside the band; its top is measured with the font's ascent + descent.
   - Both are part of the caption text check. Strict mode, used for the samples, fails the render.
   - A 0.30 band fails the check (yellow 1.5:1), and so does a band starting at y 1000; tests pin both.
3. **Script line.**
   - Scene 4 is a deliberate worked example (knowledge rule K1: one real example per point).
   - It now says "Picture a shop's support bot built on RAG, asked about refunds".

**Result:**
- `output/quality_v3/sample_long.mp4`: 132.1 s, −16.2 LUFS, peak −3.8 dBFS, 0 decode errors.
- Strict text check passed: "long captions (size, band, contrast) passes".
- New contact sheet `output/quality_v3/contact_long.png` (1 frame per 10 s). I read all 13 frames, and every
  caption is on the dark band, including the 8 web-page frames the review named (0:05 … 2:05).
- Contrast MEASURED on the rendered frames: the band background is at most 31/255 (95th percentile at the band's
  edges, all 13 frames). That gives active-word yellow 11.8:1 and white 16.5:1.
- On the diagram (0:45–1:05) the band blends into the dark board.

**Still open:**
- The lower third ("ToolDojo", about 4.5 s, once) sits just above the band on its own dark plate. The page
  behind it is not blurred.
- The arXiv/Wikipedia stills are not zoomed to the paragraph being discussed (option 2b in the review).
- The Short was not re-rendered (the review asked for the long sample only). Its captions sit on the dark board.
- Not pushed, as instructed.
- Tests after this fix: quality_v3 (24) + maic_explainers + pipeline_logic + r2_cohort + g3_packaging +
  s1_native = **472 passed, 0 failed**. The full suite is still not run (Radar Live is on this PC).
