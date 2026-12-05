# HANDOFF — Clone channels v3-CL.6 release gate and public posting (branch `v3-clones-clean`) — 2026-12-05

Owner order (through the Director): from 5 Dec every channel posts; a video goes public only if it
passes the fact and frame checks. Spec `docs/spec/v3-CL.6-release-gate.md`.

## Done
- Sentence check before the render, still screen, frame check after it
  (`factverse/vision.py`, `clone_gate.py`); private upload, then `clone_release.py` schedules a pass.
- All three channel files say `upload_privacy: schedule`. Board explainer is the second Short.
- Live slots registered (`AI-PULSE Clone live <id>`); live is not enabled on any channel yet.
- Dated plans are cut even when the source states them (rule 18a).

## 07:25 update — the three known defects (Director order)
Read back from the API at 07:02:
| Old | New | Public (IST) | Proof |
|---|---|---|---|
| world long `d9zN0HYePVQ` (private, no time) | `jycT3q_2-B4` | 5 Dec 21:30 | money paragraph spoken once (scenes 18-19 dropped), 0 labels, 1/24 off-topic frame (Suez bridge) |
| world board `bPnOu3z8KpM` (private, no time) | `7a0ig_ROrUA` | 6 Dec 07:00 | same checked board + narration, 4 boxes at ~1/14/22/26 s of 33 s |
| history long `plg60HrLYdE` (private, no time) | `2E0BX0pejzQ` | 5 Dec 20:30 | Director's call at 07:20: pass 3, 0 "Filter:", no repeats, 2/24 off-topic (gallery crowd) vs ~5 before |

`IU-Dy4c6R-k` and the new board link `jycT3q_2-B4`; `HjE5NKIfx4I` and `v0jgfR_oPik` link `2E0BX0pejzQ`. The new world long has no custom thumbnail
(the channel still needs youtube.com/verify). Best history candidate (pass 3, metadata matches):
`output/cl-history/videos/Silk_Road_6400_km_Relay_Trade_20261205_070821_final.mp4`; to swap it in:
`py -3 scripts/clone_rerender.py cl-history plg60HrLYdE --upload long`, then
`py -3 scripts/clone_release.py cl-history --cancel plg60HrLYdE`, then `--relink`.
Code: label strip + duplicate-scene drop for every clone script, subject in every image search with
both words of a two-word subject, no borrowed entity pools, era rule in the still screen, board
refused when a step cue is not spoken. `scripts/clone_rerender.py` re-renders from a gate record.

## Scheduled for 5 Dec (IST), read back from YouTube at 05:10
| Channel | Long | Shorts |
|---|---|---|
| cl-space | `-X_LM1gFEm4` 19:30 (approved by the Director) | `GKMCTXsoEtE` 21:30 |
| cl-history | `plg60HrLYdE` 20:30 | `HjE5NKIfx4I` 22:30, board `v0jgfR_oPik` 6 Dec 07:00 |
| cl-world | `d9zN0HYePVQ` 21:30 | `IU-Dy4c6R-k` 23:30, board `bPnOu3z8KpM` 6 Dec 07:00 |

`state/<id>/release.jsonl` is the record. Kept private after reading them by hand: history
`wO1t15RoEvQ` + `ubNt2MbcPpc` (false gear claims the first judge passed), world `jtc5rJefWuU` +
`Od9wlDgKsNY` (wrong cause on a board label; replaced), space Venus `wKqAjox9vSg` (a 2026 launch plan
nobody confirms).

## Known broken / skipped
- **The automatic gate is not proof.** It passed a false gear claim, a wrong cause, a Soviet-looking
  map and a spoken "Filter:" label before the rules were tightened. Read narration and frame sheet.
- `plg60HrLYdE` still has the spoken "Filter:" and, by eye, 5 of 24 frames off topic (gate said 2).
- `d9zN0HYePVQ` repeats its financing paragraph three times (padding from the length top-up).
- Board Short can be refused by its own check; the second cut Short is used then. In `bPnOu3z8KpM`
  step 4 appears only at the end.
- Groq's free quota (200K tokens a day) covers about two history renders; the writer then falls
  back to the shared Ollama server.
- Full test suite not rerun (ToolDojo was live); clone and writer tests only.
- Nightly AI desk, cl-world: `no Wikipedia article ... for 'ChatGPT said:'` (5 Dec log).
- Live waits for the owner's phone verification at youtube.com/verify.

## Next session starts here
- `Get-ScheduledTask -TaskName "AI-PULSE*" | Get-ScheduledTaskInfo`, then the newest
  `state/<id>/release.jsonl` lines.
- Keep this worktree: tokens, ledgers and the scheduled tasks live here.

---

# HANDOFF — Clone channels v3-CL.5 schedule, private uploads, live, plan (branch `v3-clones-clean`) — 2026-12-04

Director order: automate the clone channels like AI Pulse, plan live and the fastest honest path to
monetization, run space and history once for real (private), make cl-world ready.

## Done
- **Plan:** `docs/strategy/CLONES-MONETIZATION-PLAN.md` + `scripts/ypp_model.py`. Headline: base case
  (an assumption, 2-3x AI Pulse's mean views) ads at ~605 days history, ~712 space, not within 3
  years for world; at AI Pulse's measured numbers, never. The 4,000 h rule ends 1 Feb 2027.
- **Runner:** `scripts/clone_run.py` (lock, RAM guard, channel keys only, 3 attempts on a fact-check
  block). **Tasks registered:** `AI-PULSE Clone cl-space|cl-history|cl-world`, Mon/Tue/Thu/Sat
  06:00 / 07:30 / 09:00 IST, first run Sat 2026-12-05. Logs `logs/<id>/run_<date>.log` (UTF-16).
- **Uploads are PRIVATE** until `channels/<id>.json` says `"upload_privacy": "schedule"`.
- **Live:** `scripts/clone_live.py` over the API (auto-stop off, encoder keeper, public-page check,
  own-video marathon). Spec `docs/spec/v3-CL.5-clone-schedule-live.md`.
- **Fixed from the first real runs:** Gemini answers split over parts; clone duplicate guard read
  ToolDojo's ledger; stat cards cut off in Shorts; image credits cut at 900 chars; a passed advice
  rewrite was still held; scripts far under length (671 / 948 words); dead OpenRouter free model.

## Proof (2026-12-04, all PRIVATE, verified with `videos` API)
| Channel | Long | Short | Notes |
|---|---|---|---|
| cl-space | `-X_LM1gFEm4` (8.1 min) | `GKMCTXsoEtE` | **review these**; confidence 0.79, 1 soft claim unsupported |
| cl-history | `8PHSUXiSEnI` (9.1 min) | `1jlCdtLB8NQ` | confidence 0.62, **6 soft claims unsupported: watch before publishing** |
| cl-world | `057emorCoqE` (11.0 min) | `gyjgLaYIwrg` | confidence 0.92; about 3 of 15 sampled stills off topic; channel name still `worldmechanisms` |
| cl-space (old) | `R_t92-TSs-g` | `s5QwjbATUKY` | **do not publish**: cut-off cards in the Short, credits incomplete |

cl-world was set up by another session the same evening (`docs/CLONES-SETUP-LOG.md`); its run here
used the shared Ollama writer.

- Live test: `clone_live.py cl-space --stream --minutes 5 --privacy unlisted` exit 3, "live streaming
  is not enabled". No test URL exists. cl-history has no board; its marathon needs 3 h public.

## Tests
Full suite at 00:15 IST 2026-12-05: **1048 passed, 2 failed**. Both failures are
`test_k1_catalogue.py::test_task_alert_*` and come from the local date (IST) being one day ahead
of the UTC date; with `TZ=UTC0` that file passes 22/22. ToolDojo test, not changed here.

## Known broken / skipped
- Live runner and marathon have never run against real YouTube (live not enabled).
- Custom thumbnails are refused until phone verification; the picked frames are weak anyway.
- `whisper align unavailable ... metadata_errors` on this PC (faster-whisper / av versions):
  captions use the voice engine's own word timings.
- A video has no music bed (`assets/music/bed` has no mp3 in this worktree). Long: about -21 LUFS.
- A few off-topic stills remain (a battle painting and a castle in the aqueduct video).
- **ToolDojo has the same advice-hold bug** (`adv` not re-read after a passed rewrite). Left as is;
  owner's decision.
- Weekly sleep editions (the main watch-hour lever) and board narration are not built.
- `config.json`'s debate panel still names the gone `nemotron-3-super-120b-a12b:free`.

## Next session starts here
- After the owner's phone verification: `py -3 scripts\clone_live.py cl-space --stream --minutes 5
  --privacy unlisted`, check the watch URL logged in `logs\cl-space\live_*.json`.
- First command: `Get-ScheduledTask -TaskName "AI-PULSE*" | Get-ScheduledTaskInfo` and read the
  newest `logs\<id>\run_*.log`.
- Watch out for: another session also commits in this worktree. Keep the worktree: tokens, ledgers
  and the scheduled tasks live here.

---

# HANDOFF — Clone channels v3-CL.2a on-topic stills (branch `v3-clones-clean`) — 2026-12-04

Director order: the Roman-concrete QA sheet was half off-topic; target >= 10 of 12 QA frames
on topic per clone, fix the silent script-lengthen step, re-render one clone at a time on nvenc.

## Done
- **Root cause.** Commons got the model's bare `visual_query` ("lime chemical reaction",
  "volcanic rock") with no subject and no relevance check; an empty scene then retried the
  query's last two words. Captions were never the query.
- **Fix (`factverse/sources.py`, spec v3cl §4):** subject = grounding Wikipedia article title
  ("Battle of X" -> X); per scene: `"<subject> <scene words>"`, then the raw query, both refused
  unless file name/description/categories name the subject; then the Wikipedia article images of
  the entities THIS scene names, then a topic pool (subject article images + subject search),
  then the other entities. A URL is used once per video. NASA filtered the same way.
- **Length:** the full re-emit pass failed silently; a clone now asks for the missing scenes only
  (grounded) and the pass logs when it fails. Live: cl-space 990 -> 1294 words.
- **`FV_ENCODER=nvenc`** swaps libx264 for h264_nvenc in local renders (CI untouched); a 9-min
  clone renders in ~10 min of encode. **`clone_dryrun.py`** now keeps `script.json`.
- **QA frames on topic (strict count, read by eye):**
  | Clone | Before (CL.1 sheet) | After | Notes |
  |---|---|---|---|
  | cl-history | 3/12 (Roman concrete) | attempt 1 **0/12** (Ain Jalut: "battle" matched any battle, 3 stills for 24 scenes) -> attempt 2 **11/12** (Actium) | 5 of 12 frames are busts; Short crops them to nose close-ups |
  | cl-world | 3/12 (Suez) | **8/12** (Panama Canal) | off: Caspian satellite + generic lake (the "Lake"/"River" entities, fixed after this render), a navy crowd. Replay of the fixed picker on the same script: ~45/48 stills on topic BY FILE NAME, not re-rendered |
  | cl-space | 3/12 (Moon) | **11/12** (James Webb Space Telescope, 9.8 min, -20.2 LUFS) | attempt 1 (Sun) blocked by the fact-check gate on a scene-1 hook claim, not an added scene; off frame: a "stress area" map; frame 3 is the stat card |
  Samples: `C:\Users\A\Videos\AI-PULSE-clone-dryruns\<id>-v2\` (cl-history attempt 1 sheet kept in
  `attempt1-0of12\`).
- **Tests:** full suite **1014 passed, 0 failed** on HEAD 3092931 + this branch's other session's commits (it adds tests on
  this branch too); `tests/test_clones.py` 44 passed.

## Known broken / skipped
- cl-world was not re-rendered after the multi-word-entity fix; >= 10/12 there is unproven.
- Weak entities still get through: "Roman", "Republic", "Earth", "Kelvin", "Sun Earth" (a
  capitalised word that is a class, not a name, fetches a generic article).
- Visual variety: a person-heavy subject gives many busts in a row; crop Shorts of a bust are
  nose close-ups. Signature visuals (v3-CL.2/CL.3) are the real fix.
- A junction whose C: target folder was deleted fails `config.py`'s mkdir with WinError 183
  (`temp/cl-space` today); recreate the target folder.
- Another Claude session commits on this same branch in this worktree (visual_v3, ai_desk).

## Next session starts here
- Re-render cl-world with HEAD and count; then v3-CL.3 visuals.
- First command: `git log --oneline -12` (two sessions commit here).

---

# HANDOFF — Clone channels v3-CL.1 (branch `v3-clones`) — 2026-12-04

Director order: 2-3 clones of the pipeline (long-form + Shorts + live) for NEW channels in
big-audience niches, each on a different free AI API. ToolDojo's own run is unchanged when
`FV_CHANNEL` is unset. The ToolDojo Live 24h stream on this desktop was not touched.

## Done
- **Niches, decided by research + 2 ChatGPT rounds** (`docs/debate/2026-12-04-clone-niches/`,
  RESULT.md, "approved for pilot"):
  - space / astronomy: "space documentary" 1.05M searches/mo, comp 60, overall 70; small-channel outlier 87x.
  - history documentaries: "history documentary" 5.70M/mo, comp 53, overall 79 (best measured).
  - How the World Works (geography, trade, infrastructure): "country comparison" 158.5K/mo, comp 39;
    the 8 seed keywords were not measured (vidIQ credits ran out).
  - Personal finance = reserve 4th (YMYL risk); true crime rejected (policy + low-RPM audience).
- **Clones** (spec `docs/spec/ai-pulse-v3cl.md`, generator `scripts/make_clone_channels.py`):
  | id | Channel | LLM | Visuals | Live |
  |---|---|---|---|---|
  | `cl-space` | Starward Explained | Gemini (new project key) | NASA, then Commons | space data board |
  | `cl-history` | Chronicle Lane | Groq gpt-oss-120b / qwen3.8-27b | Commons | - |
  | `cl-world` | World Mechanisms | Ollama qwen3.8:27b, OpenRouter free fallback | Commons | - |
- **Code:** `FV_CHANNEL` overlay (config.py), Ollama + OpenAI-compatible providers (llm.py),
  Wikipedia-grounded explainer lane (the fact check now runs on every clone video),
  `factverse/sources.py` (Commons/NASA licence filter, credits, Ken Burns, dHash dedupe),
  `factverse/live_board.py` + `scripts/clone_live.py`, `scripts/clone_dryrun.py`,
  `.github/workflows/clones.yml` (Mon/Tue/Thu/Sat, skips a channel without its token),
  `state_merge.channel_path`. 25 test functions in `tests/test_clones.py`.
- **Dry runs on this desktop** (render only, no upload; QA sheets read frame by frame):
  | Clone | LLM actually used | Title | Long | Short | Confidence |
  |---|---|---|---|---|---|
  | cl-space run 1 | Ollama (Gemini key at its daily cap) | Sun-Mass Black Hole: 10^67 Years to Vanish | 9.1 min, -20.2 LUFS | 35 s x2, -20.3 | 0.79 NOTIFY |
  | cl-space run 2 (after the fix) | Ollama | Moon Retreating: 3.8cm/Year | 6.8 min, -20.0, **21 dissolves applied** | 35 s x2, -20.0 | 0.69 NOTIFY |
  | cl-history | Groq code path against Ollama /v1 (no Groq key here) | Why Roman Concrete Beats Modern Cement | 9.3 min, -21.3 | 35 s x2, -21.2 | 0.82 AUTO |
  | cl-world | Ollama | Suez Canal: 193km Trade Shortcut | 7.4 min, -20.5 | 35 s x2, -20.4 | 0.94 AUTO |
  Sample renders: `C:\Users\A\Videos\AI-PULSE-clone-dryruns\<id>\` (long.mp4, short.mp4,
  thumb.jpg, qa_long.jpg, qa_short.jpg, description.txt, report.json); `cl-space-run1\`,
  `cl-space-live\` (board + preflight frames). Run 2's packaging gate caught a title number the
  script never says and swapped in the alternate: the existing gates do run on clone scripts.
- **Live preflight (cl-space), 60 s local encode, no YouTube:** 10/10 checks pass (1080p30, h264,
  2 s GOP, AAC 44.1k stereo, 0 dropped, real time 60.2 s for 60 s, board changes while
  streaming). 6/7 feeds on the first fetch; the ISS panel filled in later (see Known broken).
- **Dissolve join fixed for clones.** The Ken Burns stills were tagged bt470bg while the stat
  card is untagged; one scene holding both changed colour tags mid-segment, ffmpeg reconfigured
  the dissolve graph and the join stopped at 247 of 540 s, so all 3 dry runs fell back to hard
  cuts. Stills are now limited-range and untagged (reproduced and fixed on the saved segments:
  14.5 -> 26.5 of 26.5 s), and a fresh cl-space render with a stat-card scene then logged
  "transitions: 21 applied". CLAUDE.md trap updated.
- **Verification:** full suite 968 passed in 181 s (Python312 on this desktop), merge-tree
  with origin/main clean, no Ollama host/key or API-key pattern in the branch diff.

## Files changed
- `factverse/`: config.py, llm.py, ai_pipeline.py, sources.py (new), live_board.py (new),
  branding.py, shorts.py, l2.py, state_merge.py; `scripts/factverse_engine.py`.
- `scripts/`: make_clone_channels.py, clone_live.py, clone_dryrun.py (all new);
  `channels/cl-*.json` (generated).
- `.github/workflows/clones.yml`, `.gitignore`, `tests/test_clones.py`,
  `tests/test_pipeline_logic.py` (one patch for BRAND_ASSETS).
- Docs: spec v3cl, `docs/CLONES-OWNER-TODO.md`, debate folder, PHASES rows v3-CL.1-4,
  CLAUDE.md (colour-tag trap), this file.

## Decisions made
- 4 long-forms a week per clone to start, 8-12 min scripts (min 1,250 / max 1,800 words), crop
  Shorts x2. Live only on Starward, 2 x 8 h windows (streams over 12 h may not archive).
- Cerebras dropped (one-time credit, not a free tier); OpenRouter free (50 req/day) is a
  fallback only.
- The owner's private debate prompt and the ChatGPT screenshots are NOT in this branch's
  history, because the repo is public: the same commits were replayed onto origin/main's base
  with those paths filtered out (local branch `v3-clones-clean`, pushed as `v3-clones`).
  The unfiltered local branch `v3-clones` must never be pushed.

## Known broken / deliberately skipped
- **Visual relevance is the biggest quality gap.** About half of each long-form's QA frames are
  off-topic (relevant: cl-world 6/12, cl-history 5/12, cl-space 6/12 and 7/12; both cl-space
  Shorts and its first thumbnail background are weak). Commons/NASA keyword search returns
  loosely related photos. This is v3-CL.2 (signature visuals + a measured relevance check).
- **2 of 4 Ollama scripts came out under 8 min** (cl-world 7.4, cl-space run 2 6.8): the
  expand pass (qwen) returned nothing usable and the floor is soft by design. Not investigated.
- **Whisper alignment is off locally** (`open() got an unexpected keyword argument
  'metadata_errors'`: faster-whisper 1.2.1 + PyAV 19). CI installs both unpinned, so ToolDojo's
  CI runs may have the same fallback. Existing code, not changed here. Check a CI log.
- **wheretheiss.at answers in 7-20 s from this PC** (1 of 3 probes timed out); the ISS panel
  shows its stale badge when it misses. Add a second keyless ISS source in v3-CL.4.
- **The local Gemini key is at its free-tier daily cap** (ToolDojo's live narration uses it), so
  the cl-space dry run used Ollama; Gemini itself was not exercised for clones today.
- **No real Groq or OpenRouter call was made** (no keys here); the OpenAI-compatible code path
  was exercised against Ollama's /v1 endpoint.
- `origin/v3-fix-publish-day-guard` conflicts with this branch on CLAUDE.md and PHASES.md, but it
  already conflicts with origin/main on its own (stale since 11-12). Not caused here.
- Owner steps (channels, Cloud projects, tokens, keys, secrets, stream key) are not done:
  `docs/CLONES-OWNER-TODO.md`. Handle availability is unchecked.

## Next session starts here
- Phase v3-CL.2: visual relevance first. Measure on the 3 dry-run scripts how many stills match
  their scene, then add the per-channel signature visual (space scale simulator, history atlas,
  world route map) rendered to the scene's exact share.
- First command: `git log --oneline origin/main..v3-clones` and read `docs/CLONES-OWNER-TODO.md`
  to see which owner steps are done (secrets present = clones.yml will publish).
- Watch out for: the E: drive is a busy HDD here; a 9-min render's join read at ~0.5 MB/s and
  timed out. Point `temp/<id>` and `output/<id>` at the C: SSD with a junction for local runs.

---

# HANDOFF — ToolDojo — Radar Live 12 h days (branch `v3-live-12h`) — 2026-11-26

The previous handoff on this branch (v3-R.2 to R.4, 2026-11-12) is in git history:
`git show 198e9fb:docs/HANDOFF.md`. Its owner items (A2 retitle text, D7 reserve) still stand.

## Done
- **Status check, 2026-11-26 21:27 IST.** The owner asked for Radar Live until 02:00 IST on
  2026-11-27 and an earlier session said it would run. What was actually true:
  - The stream was **off from 19:08 to 21:32 IST** (2 h 24 min).
  - 19:08 IST: the laptop went on battery, the session ended, and the runner correctly refused
    to start a new one on battery.
  - 21:12 IST: mains power came back and `resume_on_power.ps1` restarted the runner. The first
    session failed before it connected (`Page.screenshot: Unable to capture screenshot` on the
    standby render), and the runner's short-session rule then waited 15 minutes.
  - 21:29 IST: the retry worked. The encoder connected at 21:31:46 IST and the channel was
    public at 21:32 IST (broadcast `3zbpWrHdJnc`, read from the public `/live` page twice).
- **Today's public live time** per `logs/live_metrics_20261126.log`: about 323 min (5.4 h)
  between 09:57 and 19:08 IST, over 8 broadcasts. With the 21:32 to 01:55 IST session the day
  ends at about 9.8 h if nothing else fails. **The 12 h goal is not reached today.**
- **A dead headless page no longer ends the session** (commit `5e4e30d`). `Producer._render`
  catches the raise, closes the page, and the next segment launches a new one. The failed
  segment counts toward `MAX_FAILURES` (spec v3l2 row 21a) and standby covers the gap. The
  standby render at session start gets the same `MAX_FAILURES` tries.
- **A standing keep-alive** (`temp/live/keepalive_1126.ps1`, PID 8252 at 21:38 IST) restarts the
  runner and the GO LIVE watcher whenever mains power is on and either is not alive, until
  01:30 IST. It replaces the one-shot `resume_on_power.ps1`.
- **Verification:** `tests/test_radar.py` + `tests/test_l6_radar.py` 78/78 (5 new). The full
  suite was NOT run, to keep memory free for the live stream. Playwright's restart rule was
  checked on this laptop with the driver only: a second `start()` without `stop()` is refused,
  `start()` after `stop()` works.

## Files changed
- `scripts/radar_live.py` — `Producer._render` (relaunch on a render raise), `make_standby`
  retries, `Renderer.__init__` stops a half-started Playwright, `Renderer.close` tolerates a
  missing browser.
- `tests/test_radar.py` — 5 tests for the above (`_l2_dead_page`, `_L2DeadPage`).
- `temp/live/keepalive_1126.ps1` — runtime script, gitignored, dated for tonight only.
- Docs: this file, `docs/PHASES.md`, `docs/DECISIONS.md`, `CLAUDE.md`.

## Decisions made
- **A render raise is a failed segment, not a dead session.** Row 21a already says "5 spotlights
  in a row that fail (voice or render) end the session"; the code ended the session on the
  first raise. No new number was introduced.
- **The fix was committed while the stream was live.** The running session loaded the old code,
  so the fix applies from the next session start. That only happens if the current one dies.
- **No owner apps were closed** to free memory. That is the owner's call.

## Known broken / deliberately skipped
- **The machine is out of memory headroom**, and this is the most likely cause of the dead
  pages. Commit charge was 26.0 of 27.6 GB at 21:30 IST (page file fixed at 12 GB), and Git
  Bash failed a fork with "Resource temporarily unavailable". Four sessions ended on a page
  error today (about 11:16, 13:50, 16:15 and 21:13 IST). The fix above survives the crash; it does not
  remove the cause. Owner options: close ChatGPT desktop, Slack and spare Chrome windows
  during a live day, or raise the page file (admin, in System settings).
- **A power cut still stops the stream.** The runner never starts a session on battery, and
  the router may be down too. The keep-alive only shortens the restart.
- **The relaunch path has not run against a real crash.** It is covered by stub tests only.
- **`v3-live-12h` is not pushed.** The Claude OS guard hook blocked `git push`
  ("cannot read the current branch: spawnSync git ENOENT"). Every commit on it is local only.
- **The runner, watcher and keep-alive are dated scripts** (`*_1126`). Nothing starts a live
  day tomorrow by itself.
- **GO LIVE was never pressed by the watcher today** ("GO LIVE never became enabled", 21 of 21
  attempts). The broadcasts went public on their own, some after a long wait.
- **The full test suite was not run** on this commit (see Verification).

## Next session starts here
- Phase v3-L.8 (reliability): make the 12 h day survive a normal laptop day. Replace the dated
  scripts with one undated runner + keep-alive, and measure memory before a session starts.
- First command:
  `Get-Content E:\YOUTUBE\AI-PULSE\logs\run_until_20261126.log -Tail 20`
  then `Get-Content E:\YOUTUBE\AI-PULSE\logs\radar_sessions.jsonl -Tail 3`
- Watch out for: a test that reaches `make_standby` must patch `rl.LIVE_DIR`. It deletes
  `temp/live/standby`, and `temp/` in this worktree is a junction to the live stream's folder.

---

<!-- Merged from v3-fix-ci-browser: the CI browser handoff, still open until PR #64 lands. -->

# HANDOFF — ToolDojo — v3-R.2c (CI browser outage) + live today — 2026-11-24

## Why nothing was published 2026-11-12 .. 11-24
- **Ledger:** the last long-form went public 2026-11-12, and since then every row is
  `COHORT_REST_DAY` or `VISUALS_BLOCKED` (gpu-unlock, 8 times). There is one
  `FACTCHECK_BLOCKED` row (11-22).
- **Root cause: CI has had no working browser since 2026-11-03.**
  - `ubuntu-latest` began moving to Ubuntu 26 on 10-19.
  - Since then `playwright install --with-deps chromium` fails in about 1 s on every run.
    `continue-on-error` hid it: the step shows green, and the only trace is the "exit code 1"
    annotations.
  - The cache key changed with the edge-tts bump, so there is no cached browser either.
  - The cohort refuses stock visuals (D8/D9), so with no browser there is no video.
- **Reproduced locally.** Without a browser, `screencap.capture` returns None in 3 s. With one,
  it produces 53 readable stills and 10 scene clips for gpu-unlock.
- **Not read:** the CI log itself. There is no token on this machine, and reading it with the
  git credential was refused.
- **Amplifiers:**
  - The cron fires 4-12 h late, and on 11-23 it did not fire at all. Monday runs therefore roll
    to a Tuesday rest day.
  - The queue never retires a topic on `VISUALS_BLOCKED`, so every allowed day retried
    gpu-unlock.

## Done
- **Branch `v3-fix-ci-browser`** (committed in worktree `E:\YOUTUBE\AI-PULSE-wt-cifix`, NOT
  pushed):
  - The publish job is pinned to `ubuntu-24.04`.
  - `install-deps` and `install chromium` are separate steps.
  - A new `Check Chromium launches` step emits `::error::`.
  - A 02:23 UTC cron is added.
  - It carries `v3-fix-publish-day-guard` (R.2b, never merged).
  - The `replied.json` test now asserts shape: CI already wrote 3 real replies, so it was red
    on main.
  - Tests: 925/925.
  - `git merge-tree` against origin/main is clean.
- **Live today on this laptop:**
  - **Morning session:** started at 02:00 UTC (07:30 IST). It is a 120-minute session and is
    PUBLIC on youtube.com/watch?v=EN2ts_mLYaQ (`isLiveNow: true`, seen logged out).
  - **Pre-check:** a 3-minute local session gave 4 segments, 0 standby and 0 restarts. Two
    frames were read.
  - **Laptop fix:** Playwright 1.65.2 had no browser on this laptop, so
    `playwright install chromium` was run.
  - **Morning result:** the session ended cleanly at 04:00 UTC with 206 segments, 3 standby
    and 0 restarts.
  - **Afternoon runner (12:31 IST):** the owner asked to go live again for as long as the
    laptop stays on.
    - `temp/live/run_until.ps1` (gitignored) runs 120-minute sessions back to back until
      22:00 IST. A lock file keeps it to one stream, it stops when the laptop is on battery, and
      it logs to `logs/run_until_20261124.log`.
    - The 20:00 one-time task was removed so that two streams cannot share the key.
  - **NOT live for viewers.** The afternoon session reaches the ingest, but
    `@tooldojo/live` never went live. The morning used the 10-05 broadcast `EN2ts_mLYaQ`, and
    auto-stop ended it. A new broadcast needs Studio's "Go live" (the scratch Studio profile's
    login had expired) or the v3-L.7 API insert.

- **v3-L.7a broadcast keeper** (same branch):
  - `factverse/live_broadcast.py` plus `.github/workflows/live_broadcast.yml`.
  - Every 15 minutes, it creates a PUBLIC broadcast with auto-start and auto-stop and binds it
    to the laptop's stream whenever none is waiting. After the merge, a running session goes
    live without Studio.
  - It has not been tested against the real API, because the token is only in Actions
    secrets. The first workflow run is the proof.

## Owner steps (in order)
0. **Today, while the runner is streaming:**
   - Open studio.youtube.com, then Create, then Go live, then the Stream tab. The preview
     should show the Radar board.
   - Set visibility to Public and click GO LIVE if it is not already live.
   - To stop everything early, end the `powershell.exe` running `run_until.ps1` (in Task
     Manager, under Details).
1. **Push the branch.** The Claude OS guard hook blocked `git push` because its own git check
   failed with ENOENT. Run in a terminal:
   `git -C E:\YOUTUBE\AI-PULSE-wt-cifix push -u origin v3-fix-ci-browser`
2. **Open and merge the PR:** https://github.com/Dev-Shivam-05/AI-PULSE/pull/new/v3-fix-ci-browser
3. **Run the broadcast keeper once.** In Actions, run "ToolDojo — live broadcast keeper"
   (Run workflow) while the laptop is streaming. Its log should say
   `live broadcast created: https://www.youtube.com/watch?v=...`, and `@tooldojo/live` should
   go live within about a minute.
4. **Optional:** in Actions, run "AI Pulse — Auto Publish" with `format` = tool on a Mon, Wed or
   Fri. Check that the `Check Chromium launches` step is green.

## Known open
- **Fact-check on gpu-unlock.** The 11-22 check judged the README's own "Linux only"
  unsupported. If it fails once more, `mark_failed` reaches 2 and the queue moves to the next
  topic.
- **No safety valve yet.** Nothing retires a topic that cannot render for a non-infrastructure
  reason.
- **The R.4 day-14 read (11-30) covers about 0 cohort videos.** The cohort window needs to
  restart from the first published cohort video. That is an owner decision.
- **Radar seam lags** of 0.3-1.6 s are still present (known since L.3).
