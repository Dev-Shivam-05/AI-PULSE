# Pull request: more and better tool topics (F1-F4 of KESTREL-MERGE-1223)

Title: `topics: wider tool supply, opening repair, doubtful-repo screen; demand ranking built but off`

Base `main`, branch `feat/topic-supply-1223`. **Merge this one first**, then `feat/channel-memory-1223`.
Contracts: `docs/spec/KESTREL-MERGE-1223.md` and order 1223-YTGATE.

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

| Opening repair | `opening_repair` | on | the 4 scripts stopped since 1 Dec replayed: 4 of 4 pass the unchanged check |
| Doubtful-repo screen | `repo_screen` | on | 21 real repos sorted, 8 refused; 2 of the pool's candidates refused |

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
| Fri 25 Dec | evergreen, no usable tool | tool: opensetlabs/openset-llm |
| Sat 26 Dec | evergreen (its fixed day) | evergreen (its fixed day) |
| Sun 27 Dec | roundup (its fixed day) | roundup (its fixed day) |
| Mon 28 Dec | evergreen, no usable tool | tool: future-agi/omega |

## The opening repair

The check (`opening.lint`) is unchanged. Why the 4 scripts could not be repaired before:

| Stopped | Script | Code | Cause |
|---|---|---|---|
| 2 Dec | fast-anything | `limitation_missing` | the repair prompt showed no source and said "never add a claim" |
| 3 Dec | fast-anything | `scene_count` | the repair prompt had no instruction for this code; it said "tighten scenes 1-3" |
| 14 Dec | Game-Anything | `limitation_missing` | as 2 Dec |
| 21 Dec | freefall | `limitation_missing` | as 2 Dec, with two passes |

Each README of that day stated a requirement (Rust; Node 20.10 and Python 3.10; macOS 14 on Apple silicon). The
repair now hands the writer up to 6 such lines and refuses an answer that names a platform, number, hardware or
account its source line does not have. No such line in the source = the script stays stopped.
The script texts were never stored, so the replays use reconstructed scripts and saved writer answers.
From now on a stop records scene 1, the scene count and the source lines in `state/runs.jsonl`.

A README link that is no valid URL no longer ends the evidence probe. A README that cannot be read counts as not
checked and is tried only after every checked candidate.

## Risks

1. The repair was tested with saved answers only; its first real run is in CI. A README without a stated requirement
   (18 of 38 read on 21 Dec, `V3sr/chonk.cpp` among them) cannot be repaired, and a stopped tool video still becomes an evergreen.
2. The screen reads words, so a doubtful repo that describes itself in new words passes it. `yetone/magpie` (pools
   the plans one person pays for) passes; its use may still break a provider's terms.
3. The public YouTube feed was read from the PC only. If GitHub's runners are refused, the scout stops at once and
   the day continues without it.

## Off switch

Set the feature's switch to `false`. With all of them off the topic list is identical to before
(`test_every_new_flag_off_gives_todays_topics`), and with `opening_repair` off the repair prompt and the ledger row are too.
The probe fix has no switch.
