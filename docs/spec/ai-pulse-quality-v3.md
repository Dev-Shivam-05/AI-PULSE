# Spec — quality-v3: calmer cuts, large checked text, motion diagrams, knowledge, polished voice

Owner brief 2026-12-05 10:42 IST (through the Director, chat C5): setup and voice are good but can
be better. Wanted: more realistic, worthwhile, knowledge-based videos; transitions that feel
satisfying and calm; all text large, clean and readable; an architecture or flow shown with proper
motion (boxes appear, arrows draw, data dots travel, the active step highlighted) so a viewer with
the sound off still understands.

**One switch:** `quality_v3` in config.json (env `QUALITY_V3=1` overrides). It is **false** in
config.json on this branch and pinned off in `tests/conftest.py`. Every part fails soft: with the
switch on, a failure in any part leaves that part as it was before quality-v3.

The numbers in this table come from the brief (min sizes, 300-500 ms, -16 LUFS) or were measured on
this PC on 2026-12-05 (noted). Nothing else is new.

## Transitions (`scripts/factverse_engine.py`)

| # | Rule | Value |
|---|---|---|
| T1 | Scene-to-scene dissolve | eased cubic in-out crossfade, `SMOOTH_XFADE_S` 0.4 s (was linear 0.5 s), ffmpeg `xfade=transition=custom` with `EASE_EXPR` |
| T2 | Clip-to-clip inside a scene | the same eased 0.4 s crossfade (was a hard cut); the scene keeps its exact length (incoming clip head-padded, `xfade_graph`) |
| T3 | Hard cuts kept | boundary 0 (the sting is spliced there) and boundary n-2 (the L2 insight), as before |
| T4 | Direction / style | crossfades only: no wipes, no slides, so there is no direction to contradict |
| T5 | Ken Burns | page stills already get `camera.py`'s eased push-in 1.00 -> 1.10 (R1); diagrams carry their own motion |
| T6 | Music | the existing ducked bed (R7) unchanged |
| T7 | Fallback | any xfade failure -> the old join for that scene / for the whole video |

## Text (`factverse/textcheck.py`)

| # | Rule | Value |
|---|---|---|
| X1 | Minimum size, long-form 1920x1080 | body 44 px, titles 72 px |
| X2 | Minimum size, Shorts 1080x1920 | body 56 px, titles 72 px |
| X3 | Lines | at most 2 per text box |
| X4 | Safe area | long 96..1824 x 54..1026; Shorts 54..1026 x 96..1824 |
| X5 | Caption band | diagram boxes end above y 820 (long) / 1400 (Shorts) |
| X6 | Overlap | no box may overlap the title |
| X7 | Captions | every ASS line measured with the drawn font (Arial Bold) at the drawn size in VIDEO px (PlayRes scaled): >= X1/X2 and no wider than the safe area |
| X8 | What "fails" means | diagram: no diagram (the scene keeps its clips); captions in the daily run: rebuilt at 3 words per phrase, then `::warning::` (losing the day to one wide caption is worse); the sample renders: `TextCheckError` (strict) |
| X9 | Fitting | text shrinks in 2 px steps from its start size to the minimum until it fits in <= 2 lines; it never goes below the minimum |
| X10 | Lower third vs stat card | when scene 2 opens with a stat card, the lower third starts after the card's slot (scene share / clip count) + the usual 0.5 s, not 0.5 s into the scene: it covered the card's label in the first sample |
| X11 | Caption band (long-form) | the caption band (X5, y 820 to the bottom of 1080) is a full-width plate: the frame behind it blurred (boxblur 10) and covered with black at 0.85, so a caption never sits on readable page text (Director review 2026-12-05: captions over Wikipedia/arXiv text were hard to read) |
| X12 | Caption contrast | every caption colour (active and pending word) >= 4.5:1 (WCAG AA) against the band's WORST background (black 0.85 over pure white), and every caption line inside the band (top measured with the font's ascent + descent). Part of the caption text check (X8) |

## Diagrams (`factverse/flowanim.py`, `assets/explainer/flow.html`)

| # | Rule | Value |
|---|---|---|
| D1 | Source | the existing `explainer` field (in `_CARRY`), extended: `nodes` [{id, label, sub, cue, row?, col?}] in narration order + `edges` [[from, to]]; the MAIC.1 `steps` shape is drawn as a chain. Zero extra LLM calls |
| D2 | Shape | 3-8 boxes (Shorts 3-5, one column, top to bottom); label <= 4 words, sub <= 5 words, title <= 6 words; at most 4 columns at 1080p (5 columns put 44 px text out of its boxes — measured) |
| D3 | Layout | the writer's row/col grid, else a chain (one row up to 5, two rows above); arrows are straight in a row/column, else one rounded elbow |
| D4 | Timing | a box appears 0.25 s after its cue word, over 0.5 s (cubic out); its incoming arrows draw over 0.45 s (cubic in-out) from the cue; first box at 0.6 s; last 1.2 s = recap (every box lit, packets on every arrow) |
| D5 | Packets | 2 amber dots per live arrow, one trip 1.4 s (cubic in-out), fade in/out over 12 % of the trip; live arrows = into the active box |
| D6 | Focus | the active box: amber border + glow, scale 1.04; older boxes dim to 0.55 over 0.35 s |
| D7 | Sizes | long: title 84 -> 72, label 52 -> 44, sub 46 -> 44, kicker 44; Shorts: title 92 -> 72, label 68 -> 56, sub 58 -> 56, kicker 56 |
| D8 | Truth gate, scene choice, placement | unchanged from MAIC.1 (E3, E4, E6): numbers on the diagram must be spoken in its scene; scene length 6-60 s (was 45: a whole pipeline needs a long scene) |
| D9 | Capture | 30 fps (packets never stop), JPEG q93 stills, the MAIC.1 encode (bt470bg tags, crf 18) |

## Knowledge (`factverse/knowledge.py`)

| # | Rule | Value |
|---|---|---|
| K1 | Writer rules (added to the existing call) | every scene after the hook states >= 1 concrete number from the source in digits; every main point gets one specific example (named product, documented case, or a framed scenario, never an invented incident); one scene says why it matters; no filler (`knowledge.FILLER`) |
| K2 | `sources` | 1-4 {title, url}, model-written, in `_CARRY` |
| K3 | Trust | a source is listed only when its URL is https and appears verbatim in the material the writer was given (source_url, grounding, verified facts) |
| K4 | Description | `Sources:` block appended once (idempotent), after the hashtags |

## Voice (`factverse/voicepolish.py`, `scripts/voice_ab_v3.py`)

| # | Rule | Value |
|---|---|---|
| V1 | Chain | afftdn nr 12 / nf -50, high-pass 70 Hz, -2 dB at 250 Hz (Q 1), +1.5 dB at 2.5 kHz (Q 1.2), pink room tone 0.0008 low-passed 3 kHz. NO de-esser and NO compressor: see V5 |
| V2 | Loudness | measured pass (ebur128) then ONE linear gain to -16 LUFS + limiter 0.5 dB under -1.5 dBTP. Single-pass `loudnorm` was tried first: its dynamic mode lifted quiet passages 6 dB (measured) |
| V3 | Timing | untouched (no tempo, no trim): the polished file's length must match the raw one within 0.1 s, else the raw voice is kept |
| V4 | Provider | unchanged: Chatterbox where `chatterbox_python` is set, else edge Emma +10% (CI). The GPU (RTX 3070 Ti 8 GB) had 1.6 GB free on 2026-12-05 (6.5 GB held by the PIS Indic ASR server), so CI keeps Emma |
| V5 | Evidence for V1 | UTMOS-22 strong (predicted MOS, 1-5) on the same sentence, 2026-12-05, `output/quality_v3/voice_ab/`. Each step was removed in turn from the first chain; de-esser and compressor each lowered the score, so they were dropped |

| Chain | Chatterbox | Edge Emma +10% |
|---|---|---|
| raw (loudness only) | 4.281 | 4.448 |
| first chain (with de-esser + compressor) | 4.303 | 4.148 |
| without de-esser | 4.391 | 4.369 |
| without compressor | 4.382 | 4.291 |
| without denoise | 4.127 | 4.210 |
| gain only | 4.200 | 4.441 |
| **V1 (no de-esser, no compressor)** | **4.436** | **4.433** |

5-9 kHz energy against the full band: raw Chatterbox -16.5 dB, V1 -15.1 dB; raw Emma -19.1 dB,
V1 -18.1 dB (about 1 dB more "s", from the presence lift). A light de-esser (i 0.2) changed
neither number nor score. Gap floor: raw -120 dB (digital silence), V1 about -75 dB (room tone).
