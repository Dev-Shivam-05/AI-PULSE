# Review - monetization strategy (A2) - 2026-12-05 - 3 rounds - prompt: ai-pulse-tooldojo-growth-live

ChatGPT's final verdict (round 3): "APPROVED WITH CORRECTIONS ... No further strategic debate is
necessary before producing the first validated results." Its text is advice. Each point below was
checked against the repo and the data in `data.md`.

| # | Point | Proposed by | Evidence | Claude's verdict | Status |
|---|---|---|---|---|---|
| 1 | Fan funding (500 + 3,000 h) first, ads (1,000 + 8,000 h) second | Claude r1 | YouTube answer/13429240, blog 10 Aug 2026 | agreed | in plan s0/s1 |
| 2 | ToolDojo primary = search-led tool tutorials; GPU tests only through trusted runtimes, pinned hashes, no credentials | Claude r1, ChatGPT r1-r2 | tool lane median 88 vs 4-8 views (data.md) | agreed | plan s4A; `scripts/benchmark_8gb.py` (clean env, scratch dir, `-I`) |
| 3 | Suspend weak lanes for 8 weeks | ChatGPT r2 | owner's 30 Nov "back to daily posting" (df7f591) | rejected as written: it contradicts the owner's order. Built `tool_first` instead (tool lane every day it has a candidate) | built, a9417d3 |
| 4 | Consolidate clones; one history channel with weekly 60-90 min sleep editions (original, never stitched) | Claude r1, ChatGPT r2 (60-90 instead of 1.5-3 h) | 13 clone videos held by the release gate | agreed; pausing space/world is the owner's decision | owner task 3 |
| 5 | Live: replace the 12 h rule | ChatGPT r1 | owner standing rule (>= 12 h a day) | rejected (owner rule); accepted ChatGPT's content ratios 24/18/12/6 min an hour, the repetition ledger, two sessions | plan s4C |
| 6 | Weekly numbers + kill rules (week 2/4/8) | ChatGPT r2 | - | agreed | plan s5-s6 |
| 7 | GPU split per week | ChatGPT r2, corrected r3 (7 h tests, not 10) | 7 one-hour windows | agreed | plan s7 |
| 8 | "No channel can be monetized before Feb 2027" -> "highly unlikely at measured rates" | ChatGPT r3 | an organic breakout is possible | agreed | fixed |
| 9 | 66 h -> 61.8 qualified h in 28 days | ChatGPT r3 | long 2,195 + live 1,511 min = 61.8 h (data.md line 39) | agreed: 66.2 is the 30-day rate of `ypp_gap.py` | fixed |
| 10 | 247/658 -> 250/667 h a month | ChatGPT r3 | 3,000 x 30 / 365 = 247 | rejected: both right, ours is per 30 days; plan now shows both | labelled |
| 11 | `tool_first` needs a demand/originality screen | ChatGPT r3 | lane already passes GitHub/HF-only (B.4), `tool_unsuitable`, fact check | rejected as a NEW BLOCKING gate (D8: only truth/rights/render may block); demand screen S12 will RANK candidates | plan s4A |
| 12 | Drop the "7 videos, 0 blocked days" KPI; no filler | ChatGPT r3 | the 11-04 review lesson | agreed | plan s4A, s6 |
| 13 | Say "tested" only after real manifests | ChatGPT r3 | no benchmark ran yet | agreed | plan s0, s4A |
| 14 | Chronicle task 07:30 collides with the 06:00-12:15 live session | ChatGPT r3 | clone task times | agreed; move to 13:00 when the two-session live starts | plan s7 |
| 15 | Keep current live title until recorded tests exist | ChatGPT r3 | - | agreed | plan s4C |
| 16 | Disable/audit auto comment replies | ChatGPT r3 | `factverse/replies.py` grounds each reply in the video's source, max 10 a run, strips links and bait; `state/replied.json` on main: 3 comments, 2 answered, both read and correct | audited, kept on | closed |
| 17 | Chronicle 4 weekly renders -> 1 explainer + 1 sleep | ChatGPT r3 | clone tasks Mon/Tue/Thu/Sat | agreed, owner decision | owner sheet |
| 18 | Sleep accuracy: quote-match proves the article says it, not that it is true; add 2nd source, evidence record, continuity re-read, image period/licence, TTS rights, full audio QA before first upload | ChatGPT r3 | - | agreed; pilot stays local | plan s4B |
| 19 | "Stretch target December 2027" wording, reassess 2 Jan 2027 | Claude r3, ChatGPT r3 | 3.9x hours, 5.7x subs | agreed, ChatGPT's wording used | plan s0 |

## Recommended next steps (not started - waiting for the owner)
- Merge `growth-a2-1206` (tool_first goes live from main).
- Owner decisions: pause space/world; Chronicle 1+1 a week; a daily 1-hour GPU window.
- Then build: Track 2 renderer, S12 search-demand ranking, live content ledger, Monday report.

## Points still open
- O2 Edge-TTS commercial-use terms (Kokoro Apache-2.0 is the fallback).
- O10 live music licence manifest.
- O12 real watch-hour expiry cohorts in `ypp_gap.py`.
- O13 whether a fan-funding member keeps the old 4,000-h ads rule (only YouTube can answer).
