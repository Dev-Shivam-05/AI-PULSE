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

## v3-MAIC.1b realism (2026-12-05) — owner: "voice and video can be much more REALISTIC"
- **Voice v2** (`scripts/voice_compare_v2.py`, table in spec "Voice v2"): Chatterbox original (MIT),
  Chatterbox Turbo, Kokoro v1 x4, edge x3 scored by UTMOS22, whisper-small WER, tech words, pitch,
  energy, pauses, CPU RTF. **Pick: Chatterbox original** (exag 0.5 / cfg 0.5, speed 1.0, 0.22 s
  breaths, 0.45 s scene pauses): highest pitch movement in every take (5.0-5.8 st vs Emma 4.5,
  Kokoro <= 3.0), MOS 4.25-4.48, WER 0.011. Top-3 clips: `output/voice_compare_v2/top1_chatterbox.mp3`,
  `top2_edge_emma.mp3`, `top3_kokoro_af_heart.mp3`.
- **How it runs:** `factverse/tts_chatterbox.py` calls `scripts/tts_chatterbox_worker.py` in the
  interpreter named by `chatterbox_python` (config "" = off). On THIS PC that is the venv
  `E:\House\E\YOUTUBEoice-labenv` (torch 2.6 CPU, chatterbox-tts 0.1.7, setuptools<81 for
  perth's pkg_resources) with `HF_HOME=E:\House\E\YOUTUBEoice-lab\hf`. CPU is 7-20x slower
  than real time, so **CI keeps speaking edge Emma +10%** (fallback) and the word budget follows
  whichever voice actually speaks.
- **Video:** camera moves on readable stills (push-in to the code block/heading + gliding cursor +
  click ring, `factverse/camera.py`, ~49 fps render); one grade + vignette + light grain on the
  final mux; own synthesised bed (`assets/music/bed/aipulse_pad_01.mp3`, CC0) ducked under the voice
  (measured ~27 dB under speech, ~20 dB in pauses); whoosh per scene boundary / step reveal; captions
  break phrases at 0.3 s pauses. Local whisper fixed (`captions._decode16k`).
- **Proof:** `output/maic/sample_news_explainer.mp4` (84.8 s, real README capture with camera moves),
  `output/maic/sample_learning_short.mp4` (47.8 s); sheets `output/maic/qa_news_sheet_v2.png`,
  `qa_short_sheet_v2.png` (worktree `AI-PULSE-maic`, not committed). Both mixes -18.2 LUFS.
- **Known / skipped:** no 2.5D parallax and no board push-in (the board renders sparse idle frames,
  a continuous move would stutter); F5-TTS / XTTS skipped (non-commercial weights), Orpheus skipped
  (3B, cannot fit either budget); the GPU (2.2 GB free, held by the PIS Indic ASR server) was not used;
  the source chip still overlaps GitHub's top-right icons on screen footage (pre-existing); one Short
  caption still runs across a sentence ("first For example") where the pause was short.
- **Owner next:** listen to the three top clips and the two samples; one word to keep Chatterbox
  or switch (`tts_provider: edge` / `kokoro`). For Chatterbox in daily uploads a GPU path is needed
  (this PC's GPU when the ASR server is off, or a paid GPU runner) — a v3-MAIC.3 decision.

## v3-MAIC.1c quality v3 (2026-12-05) — Director C5
- **Full report: [`docs/director-report-C5.md`](../director-report-C5.md).** Spec `docs/spec/ai-pulse-quality-v3.md`.
- **One switch `quality_v3`** (env `QUALITY_V3=1`), off in config and conftest. It enables:
  - eased 0.4 s crossfades (scenes + clips);
  - the motion diagram (`flowanim`, needs `explainers`);
  - caption + diagram text checks;
  - the voice polish;
  - the knowledge writer rules + the trusted `Sources:` block;
  - the lower third waiting for a leading stat card.
- **Voice polish chain chosen by a UTMOS ablation:** no de-esser and no compressor. Final: Chatterbox 4.436, Emma 4.433.
- **Proof** (worktree, not committed):
  - `output/quality_v3/sample_long.mp4` (130.3 s) and `sample_short.mp4` (36.7 s).
  - Sheets: `contact_long.png`, `contact_short.png`.
- **Tests:** quality_v3 + maic_explainers + pipeline_logic + r2_cohort = 377 passed.
  **The full suite was NOT run** because Radar Live was streaming on this PC. Run `py -3 -m pytest tests/ -q` before merging.
- **Dev only:** `output/quality_v3/dev/` (scratch scripts, ablation variants).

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
- Quality v3: run the full suite when nothing is live, then the owner decides whether `quality_v3` goes on
  for the daily run.
- Open quality items are listed in `docs/director-report-C5.md` under "Known issues":
  - the Short is 36.7 s against the 45–60 s spec;
  - the stat-card chip is about 40 px;
  - citation chips sit on Wikipedia pages.
- Owner: listen to `output/voice_compare/*.mp3` and the two samples; one word to change the voice.
- Push `feat/maic-explainers`, open a PR; the first CI run shows `🧑‍🏫 Explainer ...` and `✨ Lower third`.
- Then v3-MAIC.2 (learning lane) needs a slot decision.
