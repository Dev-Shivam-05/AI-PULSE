# Pull request: more and better tool topics (F1-F4 of KESTREL-MERGE-1223)

Title: `topics: wider tool supply, opening repair, project screens and a repeat check; demand ranking built but off`

Base `main`, branch `feat/topic-supply-1223`. **Merge this one first**, then `feat/channel-memory-1223`.
Contracts: `docs/spec/KESTREL-MERGE-1223.md`, orders 1223-YTGATE and 1223-YTFIX (the fixes of review 1223-RVYT).

## Why

Tool videos have a median of 115 views against 4 to 10 for the other formats, but only 2 of the 21 videos
published 21 Nov - 21 Dec were tool videos. On 21 Dec the old list held 0 usable new tool candidates.

## What changes

| Feature | Switch in `config.json` | State | Live result |
|---|---|---|---|
| F1 wider supply | `tool_supply_wide` | on | 22 Dec, fixed code: usable tool candidates 0 -> 25 (the old list held 2 Product Hunt pages the lane refuses) |
| F3 outlier scout | `outlier_scout` | on | 22 Dec: 13 channels read, 4 outliers, 5 tool candidates |
| Opening repair | `opening_repair` | on | the 4 scripts stopped since 1 Dec, rebuilt and replayed with saved answers: 4 of 4 pass the unchanged check |
| Repo screen | `repo_screen` | on | 22 Dec: 8 of 35 tool items refused |
| F4 winner neighbours | `winner_followups` | **off** | the real search of 21 Dec returned the winner's own project again |
| F3 search by API | `outlier_api_search` | off | not run: YouTube API policy |
| F2 demand ranking | `demand_rank` | off | not run: YouTube API policy, and no token on the PC |
| F2 autocomplete | `demand_autocomplete` | off | unofficial endpoint |

Order in the tool lane: owner queue, follow-ups, today's ranked list, outliers, wider pool.
Every existing gate still applies. No state file is added.

## What the review changed

- **The same project never comes back under another name.** The repository name counts, in lower case and without
  owner, separators and endings such as `-windows`, `-fork` or `-GGUF`, on GitHub and Hugging Face alike. A description that
  says "based on" or "port of" a made project is refused, and forks are left out of every GitHub source. Always on.
- **Gambling, adult, malware and account-abuse projects are refused** by name and description, as whole words, in every
  tool source, the Sunday top-up included. "18+" counts as an age mark except after a runtime ("Node 18+") or before a
  counted thing ("18+ languages"). A tool that only defends ("phishing detection") passes. Penetration-testing tools
  are refused as well. The repo page's own description is read too, because a Show HN post carries none.
- **One video per project in 14 days.** The parent video starts the pause, whatever words people search for. A question a
  follow-up has answered is not asked again. Always on.
- **Time limits.** Checking candidates stops after 6 unreadable READMEs or 3 minutes. The scout's 90 seconds now
  cover the feeds and the repository lookups together, with at most 15 links per video.
- **The wider supply is matched by whole words**, so "pain" no longer counts as "ai".
- **A repair may not say the opposite of its source line**, and may not drop "hosted", "mode" or the like from it.
- **README text goes to the writer as quoted data.** Lines that give orders are dropped. An install command that pipes a
  download into a shell is taken out, and a script that says one is rejected. A project whose README shows no other
  command gets no video. Always on.

## Next 7 publishing days, from the code

`build_script` was run on the supply and evidence probes read on 22 Dec and on the real ledger. No model was called. Assumed:
the writer succeeds, no later gate stops the video, no 10/10 news story, no debate, and no new repo appears.

| Day | `main` today | With this branch |
|---|---|---|
| Tue 22 Dec | tool: walidboulanouar/freefall (follow-up) | tool: V3sr/chonk.cpp |
| Wed 23 Dec | tool: freefall again | tool: gradiated/grad |
| Thu 24 Dec | tool: freefall again | tool: future-agi/omega |
| Fri 25 Dec | tool: freefall again | tool: erkamyaman/sleepytoken |
| Sat 26 Dec | evergreen (its fixed day) | evergreen (its fixed day) |
| Sun 27 Dec | roundup (its fixed day) | roundup (its fixed day) |
| Mon 28 Dec | evergreen, no usable tool | tool: TiElixir/blender-anything |

The `main` column for 22-25 Dec is the review's simulation (`p_follow_main.py`); 28 Dec follows from its 0 usable candidates.

30 days (22 Dec - 20 Jan) on the same supply: 8 tool videos. No project appears twice within 14 days; freefall returns as a
follow-up on 29 Dec and 12 Jan, 14 days after its last video each time. The same run is a test, with the review's five
disguises of every published project added (`tests/test_review_fixes_1223.py`).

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
account its source line does not have, or that says yes where the line says no. No such line in the source = the script stays stopped.
The script texts were never stored, so the replays use reconstructed scripts and saved writer answers.
From now on a stop records scene 1, the scene count and the source lines in `state/runs.jsonl`.

A README link that is no valid URL no longer ends the evidence probe. A README that cannot be read counts as not
checked and is tried only after every checked candidate; after 6 of them the checking stops.

## Risks

1. The repair was tested with saved answers only; its first real run is in CI. A README without a stated requirement
   (12 of 24 read on 22 Dec, `erkamyaman/sleepytoken` among them) cannot be repaired, and a stopped tool video still becomes an evergreen.
2. The screen reads words, so an unsafe or doubtful repo that describes itself in new words passes it. A project that
   was renamed when it was copied is caught only if its description names the original. `yetone/magpie` (pools
   the plans one person pays for) passes; its use may still break a provider's terms.
3. A different project that happens to share a made project's name is refused as well.
4. The public YouTube feed was read from the PC only. If GitHub's runners are refused, the scout stops at once and
   the day continues without it.

## Off switch

Set the feature's switch to `false`. With all of them off, the tool lane is screened by the title alone, as before
(`test_with_the_screen_off_only_the_title_counts`, `test_every_new_flag_off_gives_todays_topics`), and with `opening_repair` off
the repair prompt and the ledger row are as before. These have no switch: the repeat check, the 14-day pause per project, the
limits on checking READMEs, the piped-install rule, the note that README text is data, the title screen on the Sunday
top-up, and the evidence probe's handling of bad links.
