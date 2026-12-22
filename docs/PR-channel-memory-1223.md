# Pull request: a memory per channel that topic choice and scripts read

Title: `channel memory: what worked, what failed, and a verdict on the newest videos`

Branch `feat/channel-memory-1223`, built on `feat/topic-supply-1223`. **Merge `feat/topic-supply-1223` first**, then this
one into `main`. Contract: orders 1223-YTGATE and
1223-YTFIX (S8 and S9 of review 1223-RVYT; the topic branch with its fixes is merged in). Switch: `channel_memory` (on; off = nothing read, nothing written).

## What it does

- `factverse/channel_memory.py` rebuilds two files after each analytics snapshot, by code only:
  `state/memory_tooldojo.jsonl` (lessons, and a verdict on each of the newest finished videos) and `state/memory_shared.jsonl` (the fixed
  rules, and any lesson two channels both hold).
- Every line has its number, video count, date and a video id. 40 lines at most; weak and old lines go first, rules never.
  So not every video has a verdict: the committed file holds 34 of 132 published videos, back to 31 Oct 2026.
- A line that is not UTF-8, not JSON, or has a wrong type counts as absent, and the next nightly run writes the file clean.
- A lesson needs a median at least 2x (or at most half) of comparable videos and must win (or lose) 65% of single
  comparisons. Under 5 videos, or under 100 views on the better side, it is marked weak and never used.
- At most 8 strong lines go into the evergreen topic prompt and into the news, evergreen, roundup and tool script prompts.
  An evergreen proposal on a subject that failed here is tried last, never dropped.
- Both files are in `publish.yml`'s stash list and in `state_merge.FILES`; the side measured later wins, so a lesson the data
  no longer supports does not come back. No script field is added, so `_CARRY` does not change.

## The files today (21 Dec 2026, from `state/runs.jsonl` and `state/analytics.jsonl`)

```
RULE: Say one requirement or limit from the tool's own README in the opening (scene 1 or 2). (3 of 5 scripts stopped for it, last 2026-12-21, passed by qWtdahDU7GA)
RULE: State only numbers and claims that stand in the source; leave the rest out. (47 of 179 scripts stopped for it, last 2026-12-18, passed by b2dVWMRZvd0)
RULE: Report, never advise, on money, health, law or politics. (9 of 141 scripts stopped for it, last 2026-12-16, passed by b2dVWMRZvd0)
WORKED: tool videos - median 102.5 views against 6 (12 videos, to 2026-11-30, e.g. 4MTEDi4MdnQ)
FAILED: roundup videos - median 4 views against 10 (7 videos, to 2026-12-13, e.g. n-fW0Gby0OI)
FAILED: evergreen videos - median 5.5 views against 17 (26 videos, to 2026-12-11, e.g. X7fSr1ABVhQ)
FAILED (weak, not used): the subject 'cost' - median 1 views against 6 (4 videos, to 2026-12-10, e.g. vXbqKBqwyUQ)
WORKED (weak, not used): the subject 'llm' - median 13.5 views against 4.5 (6 videos, to 2026-10-31, e.g. C681M4_HyfM)
FAILED (weak, not used): the subject 'new' - median 1 views against 6 (3 videos, to 2026-11-09, e.g. n-fW0Gby0OI)
VERDICT new: freefall Demo Explained: Requirements and Limits (2525 views, 1 video, 2026-12-15, qWtdahDU7GA) - opening passed on try 2; low marks: facts 0.40
```

The other 34 lines are verdicts; one is shown.

## Next 7 days: what the memory changes

The topics are those of the table in `docs/PR-topic-supply-1223.md` (22 Dec chonk.cpp, 23 Dec grad, 24 Dec omega,
25 Dec sleepytoken, 28 Dec blender-anything).

| Day | Topic | Script prompt |
|---|---|---|
| Tue 22, Wed 23, Thu 24, Fri 25, Mon 28 Dec (tool) | unchanged: no lesson about tool subjects is strong yet | 3 rules |
| Sat 26 Dec (evergreen) | the topic prompt gets 5 lines; no subject is strong enough to be moved back | 2 rules |
| Sun 27 Dec (roundup) | unchanged | 2 rules |

## Risks

1. Little data: 60 long videos are old enough to count, most with under 20 views. Only the three format lessons are strong.
2. The format lessons cannot change the weekly schedule; that stays the owner's decision.
3. The prompts were tested with saved answers only; the effect on real scripts shows in the first online runs.
