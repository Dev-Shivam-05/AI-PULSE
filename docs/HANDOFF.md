# HANDOFF — ToolDojo + clone channels — Phase growth C8 (Shorts from longs + live narration) — 2026-12-05

Previous handoff on this branch (Radar Live 12 h days, 2026-11-26): `git show 623f5ca:docs/HANDOFF.md`.
Full report: `docs/director-report-C8.md`.

## Done
- **3 clone Shorts cut from long videos are scheduled** (private + publishAt, en hi ur id vi ru,
  read back from the API): Starward `ldmdPi4CgZE` (5 Dec 23:45 IST), `W0YME-QbzeY` (6 Dec 09:30),
  Chronicle Lane `kIVeQGXKGw0` (6 Dec 00:45). Each description links the parent long.
- **7 ToolDojo Shorts are rendered, checked on contact sheets and committed** on branch
  `growth-c8-shorts` (commit `288c320`) with `promo/c8/plan.json`. Pushing that branch runs
  `.github/workflows/c8_shorts_upload.yml`, which uploads them private + publishAt (16:00 / 19:00
  IST, 5-8 Dec) and commits `promo/c8/result.json`. NOT uploaded yet: needs the owner's push.
- **Radar Live narration asks the Groq key pool first, Gemini second** (commit `6ec7f76`): same
  prompt, same 70-200-word gate, same 1,400-char cap. 64 tests pass. Not active on this PC: no
  Groq key exists here, so the runner was not restarted.
- Calendar rows for all of the above: `docs/growth/CALENDAR.md` (commit `623f5ca`).

## Files changed
- `factverse/llm.py` — `groq_generate` / `groq_json` over the `GROQ_API_KEYS` pool, fail-soft, key in header.
- `factverse/radar.py` — `llm_spotlight` tries Groq then Gemini; `llm_available()`.
- `scripts/radar_live.py` — one line: `have_llm = rd.llm_available()` (rest of the file's diff is another session's, unstaged).
- `tests/test_radar_groq.py` — 5 tests for the provider order, fallback, 429 bench, no key in URL.
- `scripts/c8_shorts_upload.py`, `.github/workflows/c8_shorts_upload.yml`, `tests/test_c8_shorts_upload.py` — CI uploader for ToolDojo Shorts (whole-plan day shift on a late push).
- `promo/c8/*` (branch `growth-c8-shorts` only) — 7 MP4s + plan.json.
- `docs/growth/CALENDAR.md`, `docs/director-report-C8.md` — schedule and report.
- Gitignored: `temp/c8_shorts/` (renderer `make_short.py`, transcripts, word files, sheets, logs, unuploaded MP4s); `AI-PULSE-clones/temp/c8_upload_short.py` (clone uploader).

## Decisions made
- ToolDojo Shorts go through a push-triggered Actions workflow — the token lives only in Actions secrets and Studio is not logged in on this PC.
- A late push shifts the WHOLE ToolDojo plan by whole days, never single slots, so two Shorts never share a time.
- history2 held (stills do not match the narration); space1 re-cut to avoid the long's own contradictory numbers.
- Live runner not restarted: without a Groq key a restart changes nothing and costs air time.

## Known broken / deliberately skipped
- World Mechanisms world1/world2 and Chronicle history3 — YouTube answered `uploadLimitExceeded` (channels unverified). Files kept in `temp/c8_shorts/`; not retried.
- `@tooldojo/live` is not public — no broadcast bound; owner runs `live_broadcast.yml`.
- Groq "after" narration sample — not produced, no key on this PC.
- Full test suite not run (memory shared with the live runner); targeted suites 64 + 3 passed.
- td_zcode1 picture is a mostly Chinese README — honest but weak; last slot, drop from plan.json if unwanted.

## Next session starts here
- Phase growth C9: after the owner's push, read `promo/c8/result.json` on `growth-c8-shorts`, then upload world1/world2/history3 once the clone channels are verified.
- First command: `git -C E:/House/E/YOUTUBE/AI-PULSE fetch origin growth-c8-shorts && git -C E:/House/E/YOUTUBE/AI-PULSE show origin/growth-c8-shorts:promo/c8/result.json`
- Watch out for: `c8_upload_short.py` is idempotent only through `temp/c8_shorts/plan.results.json` — never run two uploads at once (they race on that file), and check the channel before any retry so nothing uploads twice.
