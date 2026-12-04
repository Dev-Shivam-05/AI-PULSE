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
