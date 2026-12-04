# Spec — v3-MAIC.1: OpenMAIC-style explainers, brand pack v2, human voice

Owner order 2026-12-04 (through the Director): understand OpenMAIC, explain things inside AI Pulse
videos with OpenMAIC-style animation, add learning videos / little-known hacks, make the branding
feel premium, and replace the non-human voice with a Sitara-like human voice speaking a bit faster.
Research and the decided design: `docs/research/OPENMAIC-FOR-AI-PULSE.md`.

Kill switches (config.json, env override): `explainers`, `brand_pack`, `tts_provider`.
All three are ON / `edge` in config.json and OFF in `tests/conftest.py`.

## Explainer (`factverse/explainer.py`, `assets/explainer/explainer.html`)

| # | Rule | Value |
|---|---|---|
| E1 | Source of the board | One `explainer` field in the existing writer call (zero extra LLM calls); in `_CARRY` |
| E2 | Shape | `kind` flow \| steps; title <= 6 words; 3-5 steps (learning Short: up to 6, a beat every ~10 s — its first render held one board still for 19 s); label <= 4 words; detail <= 12 words; cue 1-3 words from the narration |
| E3 | Which scene | Most word overlap with the board, never scene 1, never the last scene; the writer's `scene_num` is a 0.5 tie-break only (rewrites renumber) |
| E4 | Truth gate (the only refusal; refuses the BOARD, never the video) | every digit-number on the board is spoken in that scene |
| E5 | Scene length | 6-45 s, else no board |
| E6 | Placement | REPLACES the scene's clips (never stacks), rendered to the scene's exact duration, after every inject_* and before recut; skipped for Pilot A arms |
| E7 | Timing | wipe 0.45 s, title at 0.15 s for 0.5 s, every step's outline (number, no text) fades to 0.35 over 0.3-0.6 s, step 1 ON at 0.6 s whatever its cue, later steps on their cue word else evenly spaced, >= 0.35 s apart, last step by `dur - 0.8 - 0.55` s, last 0.8 s every step lit (recap) |
| E8 | OpenMAIC primitives (same values) | reveal 0.5 s power2.out; connector draw 0.55 s; focus dims older steps to 0.5 over 0.3 s; laser: red dot flies 0.5 s, ring to 2.8x every 1.8 s |
| E9 | Layout | 1280x720 layout captured at DPR 1.5 (1920x1080); nothing below y 556 (captions); top-right corner left to the source chip. Vertical: 1080x1920, nothing below y 1400 |
| E10 | Text | measured fit (label 30->20 px, detail 21->14 px at 720; title 46->32 px); anything still unfit = no board |
| E11 | Capture | 30 fps while something moves, 6 fps when still; bt470bg tags; libx264 veryfast crf 18 |
| E12 | Fail soft | every error returns None and the scene keeps its clips |
| E13 | Title-safe top | kicker at >= 6.1% of the frame height (44 px of 720; vertical stays at 150 of 1920), title 30 px below it; nothing drawn above |

## Brand pack (`factverse/brandpack.py`, `assets/brand/`)

| # | Piece | Value |
|---|---|---|
| B1 | Colour system | `assets/brand/tokens.css`: branding.py's BG/CYAN/BLUE/VIOLET/WHITE/SUBT/RED + OpenMAIC's board #0B162B, node #244B79, mist #AFC3DD, amber #F5BB55, green #39D5A1. No other colours |
| B2 | Font | Inter variable (OFL 1.1, from OpenMAIC) for every HTML surface |
| B3 | Sting | 2.0 s: pulse line draws 0-0.7 s, wordmark rises 0.35-0.95 s, tagline 0.8-1.3 s, light sweep 1.0-1.6 s, dip in the last 0.25 s; the existing sting sound. Replaces the Pillow intro; falls back to it. Asset stamp gains `pack2b` |
| B4 | Lower third | 4.5 s, 0.5 s into scene 2, channel name + tagline, bottom-left at y 476-562 of 720 (above captions), in 0.6 s / out 0.5 s |
| B5 | Title card | the explainer's opening beat (kicker + title wipe) |
| B6 | Transitions | existing scene dissolves (`transitions`) + the brand wipe opening every board |
| B7 | End card | 1.6 s, learning Short only |
| B8 | Cohort / Pilot A | cohort D5 unchanged (no sting at 0:00 — the cohort path never adds bumpers); Pilot A arms get no lower third and no board |
| B9 | Caption backing | with the pack on, captions are drawn on a black box at alpha 0x50 (~69% opaque), padding 9 (ASS BorderStyle 3), so they stay readable over screen recordings |
| B10 | Vertical bumpers | `intro_v.mp4` / `outro_v.mp4` are the pack's sting (2.0 s) and outro (4.5 s) at 1080x1920; the Pillow versions are the fallback |
| B11 | Learning Short | first step on screen by 0.6 s (E7) — the hook visual is never later than 1.5 s |

## Voice (`factverse/ai_pipeline.synthesize_voice`, `scripts/voice_compare.py`)

Criteria written BEFORE picking (one passage, `output/voice_compare/report.json`):
1. **Naturalness** — pitch movement >= 4.0 semitones std (a flat read under ~3 st is what sounds robotic).
2. **Clarity at speed** — whisper word error rate <= 0.06, product names (ChatGPT, Gemini) heard right.
3. **A bit faster** — 3.3-3.8 words/s (today's Guy +5% = 3.07).

| Voice | Rate | words/s | WER | pitch st | silence | Verdict |
|---|---|---|---|---|---|---|
| en-US-GuyNeural (old edge default) | +5% | 3.07 | 0.034 | 3.66 | 0.36 | slow, flatter |
| en-IN-NeerjaExpressiveNeural (Sitara) | +10% | 2.79 | 0.119 | **4.56** | 0.37 | most expressive, but slowest and heard "Char G PD", "Jemini", "wake answer" |
| en-US-AvaMultilingualNeural | +10% | 3.40 | 0.051 | 3.00 | 0.28 | flat |
| en-US-AndrewMultilingualNeural | +10% | 3.40 | 0.068 | 3.74 | 0.29 | good second voice |
| **en-US-EmmaMultilingualNeural** | **+10%** | **3.64** | **0.034** | **4.51** | 0.25 | **passes all three — the default** |
| Kokoro af_heart (the old default) | 1.10 | 3.39 | 0.051 | 2.95 | 0.27 | flattest |

Decision: `tts_provider` = `edge`, `voice` = `en-US-EmmaMultilingualNeural`, `voice_rate` = `+10%`,
`edge_voice_b` = `en-US-AndrewMultilingualNeural` (the two-voice show; empty = one voice).
Free route kept: edge-tts needs no key; `tts_provider: kokoro` switches back in one word;
ElevenLabs stays behind its own flag. Pitch/WER are proxies — nobody listened on this PC; the
owner can override with one word after hearing `output/voice_compare/*.mp3`.

**Risk:** word budgets (Pilot A 150-210 s band, P.2) were tuned for Kokoro (~2.5 w/s per CLAUDE.md).
At 3.64 w/s the same script is shorter; re-tune from the first CI day.

## Learning Short (`scripts/make_maic_samples.py short`)
45-60 s, 1080x1920: the board (kicker "AI HACK"), the default voice, karaoke captions (66 px,
3 words, margin 380), brand end card 1.6 s. Answer-first: the hook sentence names the payoff.
A scheduled lane is v3-MAIC.2 (needs a slot decision).

## Realism (v3-MAIC.1b, owner 2026-12-04: "voice and video can be much more REALISTIC")

Switches: `realism` (grade, grain, ducked bed, whooshes) and `camera_moves` (stills) are ON in
config.json and OFF in `tests/conftest.py`. Every value below is a named constant in the file given.

| # | Rule | Value |
|---|---|---|
| R1 | Camera on page stills (`factverse/camera.py`) | every readable still gets an eased push-in 1.00 -> `PUSH_END` 1.10 toward its focus block; Pillow `resize(box=floats)` per frame (sub-pixel, no zoompan shimmer); 4 threads, 8 frames in flight |
| R2 | Focus block | first present of `pre`, `h2`, `h3`, `table`, `img`, `h1` in the viewport (largest of that tag), read by `FOCUS_JS` at screenshot time into `still_NNNN.json`; none = centre push |
| R3 | Cursor | arrow 54 px tall drawn in code (the page is drawn at 3x); glides from where it stopped on the previous still to the block's left edge (x + min(4 % of w, 24), y + min(75 % of h, 90)), starting 0.30 s in, over 0.90 s (cubic ease), then a cyan click ring for 0.35 s |
| R4 | Fallback | any camera failure -> the plain still-to-still video (D9 unchanged: no scroll, hard cuts between stills) |
| R5 | Grade (`camera.GRADE_VF`) | eq contrast 1.05 / saturation 1.08 / gamma 0.98, colorbalance shadows teal (rs -0.02, bs +0.03) highlights warm (rh +0.02, bh -0.02), vignette PI/7, temporal grain `noise=alls=3` — one look over stock, stills, cards and the board |
| R6 | Music bed (`factverse/sounddesign.py`, `scripts/make_bed.py`) | the channel's OWN synthesised loop `assets/music/bed/aipulse_pad_01.mp3` (84 BPM, Am7-Fmaj7-Cmaj7-G6 pad + plucked arpeggio + sub, -20.4 LUFS, 91 s, CC0) |
| R7 | Ducking | bed gain 0.25 before ducking (was a flat 0.07; 0.16 measured ~30 dB under the voice, too quiet for a phone), `sidechaincompress` keyed by the voice: threshold 0.03, ratio 6, attack 15 ms, release 380 ms; fade in 1.0 s / out 2.0 s; voice at unity (`normalize=0`) |
| R8 | Whooshes | 0.55 s filtered-noise sweep (400 Hz -> 4 kHz, panned L->R), loudest at 70 % of its length, peak 0.22; one per scene boundary except boundary 0 (the sting brings its own sound), none within 0.55 s of either end, at least 2.0 s apart. Learning Short: one per step reveal |
| R9 | Captions | karaoke (`\k`, active word gold), boxed when the pack is on (B9); with `realism` a pause of 0.3 s (`captions.PHRASE_GAP`, was 0.7) starts a new phrase, so phrases break at sentences and commas (measured: sentence ends 0.32-0.6 s, commas 0.28-0.44 s) |
| R10 | Local whisper | `captions._decode16k` hands whisper ffmpeg-decoded samples, so local runs get real word timings (the PyAV 19 `metadata_errors` fallback is gone); CI unchanged |

## Voice v2 (v3-MAIC.1b, `scripts/voice_compare_v2.py`, `factverse/tts_chatterbox.py`)

Criteria written BEFORE picking: (1) the owner hears today's voices as synthetic, and the measurable
sign of that is a flat read, so **pitch movement** decides among voices that (2) keep predicted MOS
(UTMOS22 strong) >= 4.2, (3) say ChatGPT / Gemini / API / Claude right (whisper-small WER <= 0.05),
(4) run "a bit faster" (3.6-4.0 words/s), (5) are licensed for commercial use. One passage, ~24 s.
Clips: `output/voice_compare_v2/top1_chatterbox.mp3`, `top2_edge_emma.mp3`, `top3_kokoro_af_heart.mp3`.

| Voice | Licence | UTMOS | WER | tech words | words/s | pitch st | pause share | CPU RTF |
|---|---|---|---|---|---|---|---|---|
| **Chatterbox original, exag 0.5 / cfg 0.5 (production worker)** | MIT | 4.25 | **0.011** | 4/4 | 3.89 | 5.01 | 0.22 | ~10 |
| Chatterbox original, same settings, raw take | MIT | 4.48 | 0.033* | 4/4* | 3.76 | **5.79** | 0.29 | 8.8 |
| Chatterbox original, exag 0.65 / cfg 0.35 | MIT | 4.25 | 0.022 | 4/4 | 3.79 | 5.16 | 0.28 | 7.2 |
| Chatterbox Turbo | MIT | 4.36 | 0.044 | 3/4 | 3.24 | 2.58 | 0.44 | 16.0 |
| edge Emma Multilingual +10% (MAIC.1 default) | free service | 4.45 | 0.022 | 4/4 | 3.72 | 4.50 | 0.28 | 0.3 |
| edge Ava Multilingual +10% | free service | 4.44 | 0.033 | 3/4 | 3.60 | 3.15 | 0.32 | 1.2 |
| edge Andrew Multilingual +10% | free service | 4.21 | 0.033 | 4/4 | 3.51 | 3.97 | 0.34 | 1.6 |
| Kokoro af_heart x1.12 | Apache-2.0 | **4.51** | 0.011 | 4/4 | 3.84 | 2.67 | 0.30 | 0.5 |
| Kokoro af_bella x1.12 | Apache-2.0 | 4.25 | 0.011 | 4/4 | 3.86 | 2.29 | 0.36 | 0.4 |
| Kokoro am_michael x1.12 | Apache-2.0 | 4.31 | 0.011 | 4/4 | 3.54 | 3.00 | 0.35 | 0.5 |
| Kokoro bf_emma x1.12 | Apache-2.0 | 4.32 | 0.011 | 4/4 | 4.12 | 1.92 | 0.28 | 0.4 |

\* whisper wrote the spoken "Claude too" as "Claude2"; the voice said it right.
Not tested: F5-TTS (pretrained weights CC-BY-NC, non-commercial), XTTS-v2 (CPML, non-commercial),
Orpheus 3B (Apache-2.0, but a 3B Llama + SNAC decoder is far slower than Chatterbox on this CPU and
needs a llama.cpp build; it cannot fit either budget below).

Pace on real narrations (production settings): learning Short 170 words in 45.7 s (3.72 w/s), news
sample 257 words in 78.3 s (3.28 w/s with 7 scene pauses). `config.MEASURED_WPS` uses the pooled
3.44 w/s (427 words / 124.1 s); compute was 7.1x (news) to 19.5x (Short, PC busy) real time.

Decision: `tts_provider` = `chatterbox`, `chatterbox_model` = `original`, exaggeration 0.5, cfg 0.5,
speed 1.0 (1.05 measured 4.12 w/s: too fast once silences are trimmed), sentence breath 0.22 s,
scene pause 0.45 s, each sentence generated alone with its own leading/trailing silence trimmed
(-42 dB, 40 ms kept), one loudnorm to -18 LUFS. Pick reason: the highest pitch movement of every
voice in every take (5.0-5.8 st vs Emma 4.5, Kokoro <= 3.0) at MOS 4.25-4.48 and near-zero WER;
Kokoro's top MOS comes with the flattest read, which is the quality the owner rejects.

How it runs: torch is NOT a pipeline dependency. The model runs in its own interpreter named by
`chatterbox_python` (empty in config.json; set per machine, e.g. env `CHATTERBOX_PYTHON`).
**On CPU it is ~9-10x slower than real time** (a 4-min narration = ~40 min on this laptop), so it
does NOT fit the CI publish job (4 vCPU, 90 min with the render). Where `chatterbox_python` is
unset or the worker fails, `synthesize_voice` falls through to edge Emma +10% (the fallback), and
`voice_word_factor` sizes the script for the voice that actually speaks. The GPU on this PC
(RTX 3070 Ti, 8 GB) had 2.2 GB free on 2026-12-04, held by the PIS project's Indic ASR server,
so nothing here was measured on GPU.
