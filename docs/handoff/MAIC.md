# HANDOFF — ToolDojo — v3-MAIC.1 explainers, brand pack v2, human voice (branch `feat/maic-explainers`) — 2026-12-04

Linked from one line in `docs/HANDOFF.md`, so this branch and `v3-clones` merge without a conflict.

## Done
- **OpenMAIC analysed** -> `docs/research/OPENMAIC-FOR-AI-PULSE.md` (pipeline, timings, visual language,
  what is reused and what is not, decided design). Contract: `docs/spec/ai-pulse-maic.md`.
- **Explainer board** (`factverse/explainer.py`, `assets/explainer/explainer.html`): the writer returns one
  `explainer` field (in `_CARRY`); `explainer.place` picks the scene by word overlap (never the hook or
  the close), refuses the BOARD if a number on it is not spoken, renders it to the scene's exact length
  and REPLACES that scene's clips. Called in `_render_longform` after every inject_* and before recut;
  skipped for Pilot A arms. Same page renders 1080x1920 for the learning Short.
- **Brand pack v2** (`factverse/brandpack.py`, `assets/brand/`): tokens.css colour system (branding.py +
  OpenMAIC lesson colours only), HTML sting 2.0 s and outro 4.5 s replacing the Pillow bumpers (Pillow
  is the fallback), lower third once 0.5 s into scene 2, end card. `assets/intro.mp4` / `outro.mp4`
  and the vertical `intro_v.mp4` / `outro_v.mp4` re-rendered and committed; stamp `.brand` = `pack2b`.
- **Voice**: measured shoot-out (`scripts/voice_compare.py`, table in the spec). Default is now edge
  `en-US-EmmaMultilingualNeural` at +10% (3.64 words/s, WER 0.034, 4.51 st pitch movement); Sitara's
  Neerja Expressive was the most expressive but slowest and misheard "ChatGPT/Gemini". `edge_voice_b` =
  Andrew Multilingual for two-voice scripts (new `_edge_multi`). `tts_provider: kokoro` switches back.
- **Review of MAIC.1 closed (2026-12-04):**
  1. Board title-safe top: kicker at 6.1% of the height (44 px of 720), title 30 px below (spec E13).
     The sheet's red timestamp used to sit ON the tile's top-left; it is now a strip under each tile.
  2. No empty board: wipe 0.45 s, every step's outline + number fades in 0.3-0.6 s, step 1 is ON at
     0.6 s whatever its cue (spec E7).
  3. Captions sit on a black box (alpha 0x50, ASS BorderStyle 3) whenever the brand pack is on (B9).
  4. Word budgets follow the active voice: `config.MEASURED_WPS` / `word_budget()` scale MIN/MAX words,
     the per-scene range, Pilot A's 400-500 and the native Short's 65 by 3.64/3.21 = 1.134 for
     Emma +10% (620 -> 703 words). An unmeasured voice gets 1.0. Tests pin the factor to 1.0 suite-wide.
  5. Learning Short: first step on screen at 0.6 s; vertical bumpers in the pack style (B10) via
     `shorts._pack_bumper`. Note: nothing calls `shorts.ensure_vertical_bumpers` today (Shorts have no
     bumpers by spec), so this refreshes the committed files only; that function is left untouched
     because `v3-clones` rewrites its first line.
- **Proof**: `output/maic/sample_news_explainer.mp4` (1920x1080, real `_render_longform` path, RemoveMacAI
  README footage + a fixture script) and `output/maic/sample_learning_short.mp4` (1080x1920). Sheets
  `output/maic/qa_news_sheet.png`, `qa_short_sheet.png` (in the `AI-PULSE-maic` worktree).

## Known broken / deliberately skipped
- **Whisper is broken on THIS PC** (PyAV 19 vs faster-whisper 1.2.1: `metadata_errors`), so local samples
  time captions from edge's own word boundaries. CI installs fresh and is unaffected. Not fixed: it would
  change the shared system Python.
- Word budgets are scaled from ONE measured passage; check the first CI run's encoded duration.
- The sample's footage is a screen recording, not stock (no Pexels key locally); its script is a fixture,
  not a Gemini answer (no key) — the writer rule itself is only covered by tests.
- Lane scheduling for the learning Short = v3-MAIC.2.
- Sample MP4s are NOT committed (16 MB); they live in the worktree's `output/maic/`.

## Next session starts here
- Owner: listen to `output/voice_compare/*.mp3` and the two samples; one word to change the voice.
- Push `feat/maic-explainers`, open a PR; the first CI run shows `🧑‍🏫 Explainer ...` and `✨ Lower third`.
- Then v3-MAIC.2 (learning lane) needs a slot decision.
