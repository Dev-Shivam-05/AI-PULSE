# Director report - chat C6 (YouTube growth, 4 channels) - 2026-12-05 11:55 IST

## KPI
- Command (from `E:/House/E/YOUTUBE/AI-PULSE`): `python scripts/kpi_views.py`
- Result 10:47 and again 11:51 IST: `tooldojo=26390 space=0 history=0 world=0 TOTAL_VIEWS 26390`
- **Baseline: 26,390** total public views. The clones are 0 because none has a public video yet;
  the first goes public at 19:30 IST today. Details: `docs/growth/KPI.md`.

## Diagnosis summary (`docs/growth/DIAGNOSIS-2026-12-05.md`)
- **Top countries (ToolDojo):** US 3,587 · Indonesia 534 · India 285 · Russia 179 · Philippines 81
  (Studio, 15 Oct-11 Nov). The niche's search demand comes mostly from **India (25-29%), Pakistan
  (14-23%) and the US (10-16%)**, with Vietnam showing up for history.
- **Traffic sources:** Shorts feed 5,233 · search 3,457 · suggested 132 · external 36.
- **Last 28 d:** 8,344 views and +8 subs. Long-form 75% of views, Shorts 24%, **live 1.4% (118
  views)**. Views are falling (5,108, then 3,236 per two-week half), and one video carries 33% of
  the channel.
- **Not refreshed today:** CTR, impressions and countries for the last 28 d. ToolDojo Studio is not
  logged in on any Chrome on this PC, vidIQ is connected to another Google account, and the OAuth
  token is only in Actions.
- **Live decision:** a 24x7 live does no measurable harm to the channel, but it produces nothing.
  Splitting it into 2 prime-time windows (05:30-11:30 and 18:00-24:00 IST) is blocked: this PC
  cannot create a broadcast on demand, and the Actions keeper ran only 4 times in 24 h. So the live
  stays continuous with fixed packaging, and the windows plan is written down.

## What changed
**Live title, before → after:**
`ToolDojo Radar LIVE | AI Tools & Models | 2026-12-05` →
`New AI Tools Today: Free & Open-Source Picks Trending on GitHub + Hugging Face | Dec 5`

- **Packaging:** "new ai tools" ≈196.7K searches a month. The description now opens with what the
  viewer gets, then links and hashtags; "automated" and "Nobody is watching chat" are gone, and the
  AI-voice disclosure moved to the end. Added 12 tags and category 28.
- **Keeper:** the broadcast keeper also renames a broadcast that still has the old title.
  `factverse/live_broadcast.py`, 12 tests pass. **It needs a merge to main to act.**

**Live runner:**
- **Reboot:** the PC rebooted at 10:54:58 IST and the live was dead until I restarted it at 11:02.
- **New task:** one standing task, `ToolDojo Live daily`, replaces the fixed-window tasks. It runs
  daily at 05:56 (the 4-min hot-handover rule) and at logon. `run_day.ps1 -UntilTime 06:00` works
  out its own window and holds a lock so two runners cannot ping-pong.
- **Old task:** `ToolDojo Live 5Dec` is disabled.

**Live narration (root cause found):**
- **Why it fell back:** this PC's Gemini key gets 404 on every 2.x model, and the 3.5 models are
  over quota. So every live session falls back to template narration ("written narration is slow
  and empty").
- **Fix:** I added `gemini-flash-latest` as the last fallback (both trees) and made the narration
  model configurable (`RADAR_NARRATION_MODEL`).
- **Still template:** that alias takes about 44 s an answer, longer than the live's slow breaker.
  **Real fix: a Gemini key with quota (billing) on this PC.**

**Clone titles, before → after** (all 5 languages added, schedules unchanged, read back):
- `Silk Road: 6,400 km Relay Trade` → `Silk Road History: How a 6,400 km Relay of Traders Really Worked`
- `Aswan Dam: Sediment Trap Explained` → `Aswan High Dam Explained: How It Traps the Nile's Sediment`
- `Earth in a Nebula: What Physics Actually Predicts` → `What If Earth Passed Through a Nebula? What Physics Actually Predicts`

**Country targeting:**
- **Done today:** all 8 scheduled clone videos have Hindi, Urdu, Indonesian, Vietnamese and
  Russian titles and descriptions. Only the first paragraph is translated; credits stay in English.
- **Every future upload** (ToolDojo and clones): `factverse/localize.py` is hooked into `yt_upload`
  and set by `upload_languages` in config. It is fail-soft and off in tests.
- **Publish times:** unchanged. 16:45 UTC is 22:15 IST (India evening) and 11:45 ET; the clone
  slots are 19:30-23:30 IST.

**Clone identity:**
- **Handles:** the handles in the channel files pointed to strangers' channels; fixed.
- **Channel settings:** each channel now has keywords and a default language. Descriptions and
  first playlists already existed.
- **World Mechanisms rename: NOT done.** Studio refused the name ("You entered too many names that
  can't be used. Try again in 24 hours"). Retry after 6 Dec ~11:45 IST in Studio → Customisation.
  Banner and picture are already set.

**OpenMAIC:**
- **Before:** no long-form pipeline used the explainer board (the clones used it only for their
  2nd Short).
- **Now:** it is hooked into the clone long-form, with no merge needed: writer rule, `_CARRY`, and
  `explainer.place` before the recut. It is switched on with `"explainers": true` in each
  `channels/cl-*.json`; 6 tests pass.
- **ToolDojo:** gets it only when `feat/maic-explainers` merges (C5's branch). That branch's
  quality-v3 commits are local and unpushed.

**Groq:**
- **Rotation:** `GROQ_API_KEYS` is a comma-separated list, rotated round-robin. A key is cooled per
  model on a 429 (Retry-After, at least 10 min for a daily limit, at most 24 h). A single
  `GROQ_API_KEY` works as before.
- **Where:** the clone writer and the debate panel in both trees. AI Pulse calls Groq only in the
  debate panel.
- **Tests:** 12 pass in AI-PULSE, 66 + 14 in the clones tree.
- **Clones CI:** `clones.yml` still passes only the single-key secret.

## Calendar (`docs/growth/CALENDAR.md`)
- **5 Dec:** 19:30 Starward long, 20:30 Chronicle long, 21:30 Starward Short and World long,
  22:15 ToolDojo long (CI), 22:30 Chronicle Short, 23:30 World Short.
- **6 Dec:** 00:15 ToolDojo Short, 07:00 Chronicle board Short, World board Short and ToolDojo
  Short.
- **Kept private on purpose (13 videos):** false claims, cut-off text, a hook the source does not
  support, or never gated. Reasons per video are in the calendar.

## Pipeline status
- **ToolDojo:** `publish.yml` ran 10 times in 5 days, all successful.
- **Clones:** renders run Mon/Tue/Thu/Sat by design (CL.5 spec). All three ran OK today; next run
  Mon 7 Dec.
- **Nightly AI desk:** OK.
- **Clone live tasks:** waiting for phone verification on each channel.
- **ToolDojo live:** streaming, **NOT public**. No broadcast is bound since 10:54, and this PC has
  no GitHub credential to trigger the keeper.

## Checks run
- **Tests:** live_broadcast 12 ✓, llm 4 ✓, localize 8 ✓ (main) and 4 ✓ (clones), MAIC hook 6 ✓,
  Groq 12 ✓ (main) and 21 ✓ (clones, llm + keys). The full suite was not run (live on this PC,
  memory-tight).
- **Read-backs:** every video edit was read back from the API (title, localizations, privacy,
  publishAt); every channel edit was read back.

## Owner actions (only these)
1. **Make the live public now:** github.com/Dev-Shivam-05/AI-PULSE/actions/workflows/live_broadcast.yml
   → Run workflow. Better: sign in to GitHub once on this PC (Git Credential Manager) so the runner
   triggers the keeper itself.
2. **Push both branches.** The Claude OS guard blocks pushes from this session:
   `git -C E:/House/E/YOUTUBE/AI-PULSE push -u origin growth-c6-1205` and
   `git -C E:/House/E/YOUTUBE/AI-PULSE-clones push origin v3-clones-clean`.
   Then open a PR for `growth-c6-1205` → main. The new title and localizations act only after the
   merge.
3. **6 Dec after ~11:45 IST:** rename the World channel to "World Mechanisms" in Studio.
4. **Optional:** a Gemini key with billing for this PC, so the live narration stops using the
   template.

## Update 2026-12-05 23:59 IST
- KPI: `TOTAL_VIEWS 26519` (ToolDojo 26,519; +129 since 10:47). Clones still 0 on the About panel.
- All six clone videos scheduled for 19:30-23:30 are public (oEmbed 200): `-X_LM1gFEm4`,
  `2E0BX0pejzQ`, `jycT3q_2-B4`, `GKMCTXsoEtE`, `HjE5NKIfx4I`, `IU-Dy4c6R-k`.
- Both branches are on origin (`growth-c6-1205` at 481560f, `v3-clones-clean` at 8d37ce3).
  The new live title and localizations act only after `growth-c6-1205` is merged to main.
- ToolDojo live: still NOT public. The keeper ran at 12:42 UTC, but `@tooldojo/live` points at the
  channel page and the encoder log shows ffmpeg errors. Next step: check Studio's stream health
  and dispatch the keeper again.
