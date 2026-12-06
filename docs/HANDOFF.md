# HANDOFF — ToolDojo + clone channels — Phase growth A2 (monetization strategy) — 2026-12-05

Previous handoff on this branch (growth C8): `git show e13c04c:docs/HANDOFF.md`.
Full report: `docs/director-report-A2.md`. Plan: `docs/strategy/MONETIZATION-1206.md`.

## Done
- `py -3 scripts/ypp_gap.py --git origin/main` prints how far ToolDojo is from each YPP tier and the
  date it would reach each one: 61.8 qualified h in 28 days, 25 subs, 114 h over 365 days. At that
  rate no tier is reached within 5 years. Fan funding needs ~247 h per 30 days.
- The plan is written: fan funding first (because ads need 8,000 h from 1 Feb 2027), ToolDojo
  "Practical AI tools, guides and benchmarks", Chronicle Lane as the only clone with a weekly sleep
  edition, live stays at >= 12 h a day in two sessions, and December 2027 as a stretch target
  (reassess on 2 Jan 2027). It went through 3 ChatGPT review rounds (19 points, see `RESULT.md`).
- `tool_first` (config on): after the merge, every CI day that has a tool candidate runs the tool
  lane, and the old mix runs only on days without one. Daily cadence is kept.
- `growth/sleep_edition.py` built a local 59.4-min "Silk Road for Sleep"
  (`C:\a2work\silk_road\silk_road_sleep_v1.mp4`): NVENC, −19 LUFS, 0 silences over 6 s, frames
  inspected. Not uploaded.
- `scripts/benchmark_8gb.py` refuses to run on a crowded GPU and writes an evidence manifest. No
  benchmark has run yet.

## Files changed
- `scripts/ypp_gap.py`, `tests/test_a2_ypp_gap.py` — distance and date to each tier (6 tests)
- `factverse/ai_pipeline.py`, `config.json`, `tests/conftest.py`, `tests/test_a2_tool_first.py` — `tool_first` switch (4 tests; conftest pins it off)
- `growth/sleep_edition.py`, `growth/sleep/silk_road.json`, `tests/test_a2_sleep_edition.py` — sleep-edition builder (7 tests)
- `scripts/benchmark_8gb.py`, `tests/test_a2_benchmark.py` — Track 2 evidence harness (5 tests)
- `docs/strategy/MONETIZATION-1206.md` — the plan, decision sheet, built/blocked table
- `docs/debate/2026-12-05-monetization-a2/` — 3 rounds + `RESULT.md`
- `docs/director-report-A2.md` — the report for the Director

## Decisions made
- I built `tool_first` instead of suspending lanes, because the owner ordered daily posting on 30 Nov (df7f591).
- No new blocking gate. A demand screen will RANK candidates, never block a day (D8).
- Pausing Space/World and moving Chronicle to 1 explainer + 1 sleep a week are left as owner decisions (the owner set all three channels public on 5 Dec).
- The sleep pilot stays local until the TTS licence is settled, a second source is added per chapter, and a human has listened.

## Known broken / deliberately skipped
- No GPU benchmark — only ~2 of 8 GB VRAM is free (the owner's PIS ASR server, apps and the live); the owner must pick a test hour.
- Full test suite not run — the live was on air (commit limit). The touched modules (566 tests) and all 22 A2 tests pass.
- Sleep pilot chapter 7 is titled "Silk, Paper ..." but never mentions paper — rename before any upload.
- Not started: Track 2 renderer, pinned llama.cpp, live content ledger, S12/S13, Monday report.

## Next session starts here
- Phase growth A3: after the owner merges `growth-c6-1205` then `growth-a2-1206`, read the first week of `tool_first` days and build the S12 search-demand ranking.
- First command: `git -C E:/House/E/YOUTUBE/AI-PULSE-a2 push -u origin growth-a2-1206` (the owner runs it; the guard hook blocks Claude's push)
- Watch out for: a verbatim-quote match is NOT a fact check — the sleep pilot still had 8 high errors after it; read every script against its sources before any upload.
