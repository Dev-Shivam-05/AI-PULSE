# Clones: a demand check, a memory per channel and one switch (order 1223-YTCLONES)

Branch `feat/clones-supply-1223`, from `feat/shorts-pace-098-clones` (`c1f5884`). Not merged, not applied.

## What changes for a channel with the switch on

1. The model proposes 10 topics instead of 5. It is told about the videos made outside this pipeline.
2. Today's screens run first (title used before, failed twice, recent subject); each refusal is logged.
3. The article of the first proposal left is fetched. That is today's choice, kept ready.
4. The proposals are scored: `log10(1 + median readers a day of the English Wikipedia article, last 30
   counted days)`. The highest one whose article the channel has not covered is chosen.
5. Wikimedia down, refusing or slower than 5 s in all: today's choice, and one log line.
6. After each run `state/<id>/memory.jsonl` is rewritten from the channel's own records. A damaged line in it
   counts as absent.
7. A topic also counts as covered when its article holds the full name of a covered one ("Panama Canal expansion
   project" after "Panama Canal"). One-word names ("Nebula") only match themselves. The address of the article that
   was really fetched is compared as well, so another spelling ("Aqueducts of Ancient Rome") does not bring a filmed
   topic back when Wikimedia refuses the reader check.
8. After 6 articles that cannot be read, or 3 minutes, no further article is asked for.

With the switch off the prompts and the choice are the same as before, and no request is sent.

| Channel | `topic_supply` in `channels/<id>.json` |
|---|---|
| cl-history | `true` |
| cl-space | `false` |
| cl-world | `false` |

`made_topics` in the same files lists 6 long videos per channel with their Wikipedia articles. The
pipeline's own lists did not know most of them, so it could have made them a second time.

## Files

- `factverse/clone_topics.py` - the check. `factverse/clone_memory.py` - the memory.
- `factverse/ai_pipeline.py` - `pick_evergreen_topic` and one line in `script_evergreen`.
- `scripts/clone_run.py` - `remember()` after a run.
- `scripts/clone_topics_check.py` - shows the choice of a channel; makes and uploads nothing.
- `channels/cl-*.json` - the switch and `made_topics`. Edited by hand: `scripts/make_clone_channels.py`
  was behind these files before this change and would drop newer keys, so do not re-run it.
- `tests/test_clones_supply_1223.py`

## What differs from the order

- **New modules instead of copies.** `demand.py` and `channel_memory.py` of the ToolDojo branches are not
  on this branch. Taking them with `git checkout <branch> -- <file>` was refused by the PC's guard. The two
  modules here are written for the clones and hold only what these channels use.
- **Review 1223-RVYT.** S2, S8 and the repeat check are here in the form these channels need (points 6-8). S4 (whole
  words) is the same change as on the topic branch; these channels do not use that ranking today. S1 has nothing to fix
  here, because the opening repair is not on this branch.
- **No opening repair.** The check it repairs (`pilot_a`) is off for all three channels, so it never runs.
  What stops their videos is the fact check.
- **No lessons in the memory yet.** `state/cl-*/` holds no view numbers. The memory is a list of videos,
  and "views not measured" is written where a number would stand.

## Open: the live scores

On 21 December Wikimedia answered HTTP 429 (too many requests) in the first run, and was not asked again
that night. The check was then changed to ask for all counts in one request and to fill gaps one article
at a time. That new request has only been tested against a stand-in, not against Wikimedia. If it is
refused too, the channel makes today's choice. To see the scored lists (about 10 requests a channel; stop
if a line says HTTP 403 or 429), run this after applying, in PowerShell:

```powershell
Set-Location E:\House\E\YOUTUBE\AI-PULSE-clones
py -3 -X utf8 scripts/clone_topics_check.py cl-history
py -3 -X utf8 scripts/clone_topics_check.py cl-space
py -3 -X utf8 scripts/clone_topics_check.py cl-world
```

## Apply (not run)

In PowerShell, while no clone render is running. The clones folder stays on its branch; the change is a
fast-forward. If the last command refuses, nothing has changed: stop there.

```powershell
Set-Location E:\House\E\YOUTUBE\AI-PULSE-clones
git status --short --untracked-files=no
git rev-parse --short HEAD
git fetch origin feat/clones-supply-1223
git merge --ff-only origin/feat/clones-supply-1223
```

The second command must print nothing, the third `c1f5884`. Then write the first memory (optional: the next
run does it too):

```powershell
$env:FV_CHANNEL = "cl-history"
py -3 -X utf8 -m factverse.clone_memory
Remove-Item Env:FV_CHANNEL
```

No Windows task has to change.

## Back

Fastest, without git: set `"topic_supply": false` in `channels/cl-history.json`. The next run chooses as
before.

To take the code out again, keeping the history (first undo an edit made as above, or git refuses):

```powershell
Set-Location E:\House\E\YOUTUBE\AI-PULSE-clones
git revert --no-edit c1f5884..origin/feat/clones-supply-1223
```

This holds as long as nothing was committed on top. `state/<id>/memory.jsonl` may stay; the old code never
reads it.
