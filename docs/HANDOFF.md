# HANDOFF — clone channels — Phase growth A3 (clone long explainers) — 2026-12-06

Previous handoff on this branch (growth A2): `git show fc6d376:docs/HANDOFF.md`.
Full report: `docs/director-report-A3.md`. Topic plan: `docs/strategy/CLONES-TOPIC-PLAN-A3.md`.

## Done
- 11 new long explainers (8-12 min, Kokoro GPU voice, captions, chapters, sources, AI disclosure)
  are uploaded PRIVATE with `publishAt` on Sun/Wed/Fri 6-13 Dec. All 11 were read back through the API at 03:02 IST.
  - Chronicle Lane (15:00Z): b1df8Y-PWo8, bSrdP90mT8U, ZEE_CaDWdLc, VO8M36594MA
  - Starward Explained (14:00Z): KOJcu3nFLnE, 3bmqfrEhDfg, BHpzvGAJnkM
  - World Mechanisms (16:00Z): 5Barqlu-o4w, DRDnhHX08-U, VQaV96IYzVc, OIP1TSkP8gQ
- 5 held originals with factual errors (Antikythera, Aqueducts, Venus, St Lawrence, Corinth) were
  replaced by corrected re-renders. Each original has a `kept_private` row in the clones release log.
- Every contact sheet was read. Loudness is -15.0 to -15.3 LUFS. ASR match is >= 0.95 (Pyramids 0.916).
- Each heavy job is gated on commit headroom: start only at >= 5 GB free and C: >= 3 GB, run at
  BelowNormal, kill below 3 GB. Work dir moved to `E:\a3work`.

## Files changed
- `growth/explainer_a3.py`: stages prepare, audio, images, render, mix, meta, thumb, qa, plus the headroom guard
- `growth/explainer_kokoro.py`: GPU Kokoro on lean ORT settings, guard per chapter and per sentence
- `growth/explainer_upload.py`: private + publishAt, read-back, release row, `--supersedes`
- `growth/explainers/*.json`: one evidence file per video (sources, image credits, QA)
- `tests/test_a3_explainer_guard.py`, `tests/test_a3_explainer_upload.py`: 10 tests, all pass
- `docs/director-report-A3.md`, `docs/strategy/CLONES-TOPIC-PLAN-A3.md`

## Decisions made
- Publish days are Sun/Wed/Fri, so they never collide with the auto runner's Mon/Tue/Thu/Sat slots.
- A held video is replaced by a corrected re-upload, never by editing the original, because a
  video's file cannot be swapped through the API.
- The Commons file title of every still is checked before render. Wrong-subject images (the Alaric II
  battle, a LEGO model) passed the visual check.

## Known broken / deliberately skipped
- No custom thumbnails: `thumbnails.set` returns 403 on all three channels until each is phone-verified.
  Each thumb is at `E:\a3work\<slug>\thumb.jpg`.
- Jupiter (Starward) not fixed. Aswan stays private. No Shorts made.
- ASR QA ran on CPU (the GPU was being shared with the live). The full test suite was not run while the live was on air.
- Intermediates in `E:\a3work` are not deleted (permission denied). About 5 MB is left in `C:\a3work\voices`.

## Next session starts here
- Phase growth A4: fix Jupiter, then render the next topic-plan rows with the same pipeline (start at the
  `docs/strategy/CLONES-TOPIC-PLAN-A3.md` row after the done ones).
- First command: `git -C E:/House/E/YOUTUBE/AI-PULSE-a3 push -u origin growth-a3-1206` (the owner runs it; the guard hook blocks Claude's push)
- Watch out for: before any Kokoro or ffmpeg job, check free commit; the live crashed at 00:00 IST on 12-06 (WinError 1455).
