# Pull request: more and better tool topics (F1-F4 of KESTREL-MERGE-1223)

Title: `topics: wider tool supply, outlier scout, winner neighbours; demand ranking built but off`

Base `main`, branch `feat/topic-supply-1223`. Contract: `docs/spec/KESTREL-MERGE-1223.md`.

## Why

Tool videos have a median of 115 views against 4 to 9 for the other formats, but only 2 of the 21 videos
published 21 Nov - 21 Dec were tool videos. On 21 Dec the old list held 0 usable new tool candidates.

## What changes

| Feature | Switch in `config.json` | State | Live result, 21 Dec 2026 |
|---|---|---|---|
| F1 wider supply | `tool_supply_wide` | on | usable tool candidates 0 -> 27 (`scripts/research_supply.py`) |
| F4 winner neighbours | `winner_followups` | on | winner `qWtdahDU7GA`, 2,525 views; 3 repos, 2 of them relevant |
| F3 outlier scout | `outlier_scout` | on | 13 channels read, 4 outliers, 5 tool candidates (`scripts/outlier_scan.py`) |
| F3 search by API | `outlier_api_search` | off | not run: YouTube API policy |
| F2 demand ranking | `demand_rank` | off | not run: YouTube API policy, and no token on the PC |
| F2 autocomplete | `demand_autocomplete` | off | unofficial endpoint |

Order in the tool lane: owner queue, follow-ups, winner neighbours, today's ranked list, outliers, wider pool.
Every existing gate still applies. Nothing can block a video and no state file is added.

## Next 7 publishing days, simulated on 21 Dec data

No model was called. Assumed: no 10/10 news story, and no debate (none was ever published). "Tool" means a candidate
passes every check before the writer; the video can still fail a later gate.

| Day | Old | New |
|---|---|---|
| Tue 22 Dec | tool: walidboulanouar/freefall (follow-up) | tool: walidboulanouar/freefall (follow-up) |
| Wed 23 Dec | evergreen, no usable tool | tool: V3sr/chonk.cpp |
| Thu 24 Dec | evergreen, no usable tool | tool: gradiated/grad |
| Fri 25 Dec | evergreen, no usable tool | tool: modelflare-ai/AnyModelBot |
| Sat 26 Dec | evergreen (its fixed day) | evergreen (its fixed day) |
| Sun 27 Dec | roundup (its fixed day) | roundup (its fixed day) |
| Mon 28 Dec | evergreen, no usable tool | tool: opensetlabs/openset-llm |

## Risks

1. Supply was one bottleneck; the opening check is the next. Of the 5 tool scripts since 1 Dec that reached a gate,
   4 were stopped there (3 for a missing limitation, 1 for the scene count). A stopped tool video still becomes an evergreen.
2. A star count does not prove quality. The pool's top item on 21 Dec was a free-model relay without a standard
   licence (`Ebony-Vinyl/dsh-our-free-model`). The evidence check dropped it, but no gate looks for that kind of repo.
3. The public YouTube feed was read from the PC only. If GitHub's runners are refused, the scout stops at once and
   the day continues without it.

## Off switch

Set the feature's switch to `false`. With all of them off the topic list is identical to before
(`test_every_new_flag_off_gives_todays_topics`).
