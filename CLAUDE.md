# AI Pulse — project rules

Read `docs/HANDOFF.md` → `docs/PHASES.md` → the spec for the phase you are starting.
The specs in `docs/spec/` are contracts: never introduce a number, colour, threshold, or field
name that is not written there. If a decision is missing, add a row and get one word of approval.

## Environment facts (verified 2026-08-22 — do not re-derive)
- Run everything with system **`py -3`** (Python 3.11.9). It already has playwright + chromium,
  pygments and reportlab. Tests: `py -3 -m pytest tests/ -q`.
- There is **no `.venv` in the repo** despite README/setup.ps1 describing one, and the old
  "CI-mirror venv" lives in a session temp dir that can vanish. Do not depend on it.
- **`gh` CLI is not installed** on this machine (neither Bash nor PowerShell). Do not plan around
  it — ask the owner to click things in the GitHub UI, or use `curl` for public endpoints.
- **No API keys exist locally** — `GEMINI_API_KEY` / `PEXELS_API_KEY` / YouTube OAuth live only in
  Actions secrets. A supervised publish run is therefore a CI `workflow_dispatch`
  (`format` input: news | evergreen | roundup | tool), never a local command.
- Emoji in test/script output crashes the Windows console (`cp1252`). Prefix with
  `PYTHONIOENCODING=utf-8`, or write output to a file and read it.
- **The suite takes ~2 minutes and will blow a 120 s tool timeout** — even a `-k` subset,
  because collection imports the whole package. Run it in the background and read the output
  file; do not shorten the run to fit a timeout.
- Git Bash heredocs choke on nested quotes/emoji — write Python and Markdown files with the
  Write tool, not `cat > file << 'EOF'`.
- **ffmpeg 8.1.2 is on PATH** (winget) and **OBS Studio is installed but has never been launched**
  (verified 2026-10-01). For screen capture use `ddagrab` (Desktop Duplication, what OBS uses):
  `gdigrab` was measured at ~20 of 30 fps at 1080p on this laptop. `scripts/live_preflight.py`.
- **`.env` is read from the checkout's own root** (`config.BASE`), so a worktree needs its own
  gitignored copy. Without one, Radar Live silently uses template narration (no Gemini key)
  or exits with "Radar Live is off" (no stream key). `E:\YOUTUBE\AI-PULSE\.env` holds
  `GEMINI_API_KEY`, `YT_STREAM_URL`, `YT_STREAM_KEY` (verified 2026-10-05).
- **Studio from a script:** launch Chrome with `--remote-debugging-port=9222
  --user-data-dir=<scratchpad>/chrome-yt`, let the owner log in, then read the page through
  Playwright `connect_over_cdp`. The stream key was written straight into `.env` and never
  printed. Close that window afterwards: while it is open, anything local can drive the
  logged-in browser. A stream key's next broadcast inherits Private (verified 2026-10-05).
- **A Radar Live session only reaches viewers while a broadcast is bound to the key.** On
  2026-11-24 the morning session went out on broadcast `EN2ts_mLYaQ` (the 10-05 one, reused),
  auto-stop ended it, and the afternoon session streamed into the ingest for 20+ min with
  `@tooldojo/live` never going live. A new broadcast needs Studio's Live Control Room (the
  owner's login; the scratch Studio profile had expired) or `liveBroadcasts.insert`+`bind`
  (v3-L.7; the OAuth token is only in Actions secrets). Verify a session by the public
  `@tooldojo/live` canonical URL, never by the encoder log.
- **Another Claude session may own the shared working dir.** Work in a separate worktree, and before
  committing shared docs (PHASES/HANDOFF/DECISIONS/CLAUDE.md) run the read-only
  `git merge-tree --write-tree origin/<their-branch> <your-branch>` — a board row placed next to a
  row their branch rewrote is a merge conflict the owner then has to resolve in the GitHub UI.

## Traps in this codebase
- **`_CARRY` (factverse/ai_pipeline.py)** — every LLM rewrite pass (critique, expand, tighten,
  advice-gate) re-validates the script and DROPS any top-level key not in `_CARRY`. A new
  script-level field that is not added there disappears silently and changes the published video.
  This has caused two real bugs (`deliverable`, `filter_segment`). Add the key AND a test.
- **`_validate_script` rebuilds scenes**, keeping only `scene_num / narration / visual_query /
  speaker`. Per-scene markers (e.g. `filter`) must be read BEFORE that rebuild.
- It also appends `\n\nSource: …` and `\n\n#AI …` to the description — any "first paragraph"
  logic must account for that manufactured blank line.
- **Visuals are fetched before audio exists** (`step3_download` at ~line 1027, durations at
  ~1057). Anything visual must be duration-agnostic; `step5_build` loops/cuts clips to fit.
- **A scene's time is split equally between its clips** — adding a clip to a scene shortens the
  others. Replace, don't stack.
- **Importing `ai_pipeline` pulls in the whole package plus `scripts/factverse_engine.py`.** CI's
  test job installs only pytest/requests/Pillow/edge-tts/faster-whisper/soundfile/numpy/pygments/
  reportlab, so heavy or optional deps (playwright, cv2, kokoro) must be imported INSIDE the
  function that uses them — the `faster_whisper` import in `captions.py:87` is the pattern.
- Every provider seam must **fail soft** (return `None`), never raise: the daily run is unattended
  and a raise costs the day. The 14:53 UTC cron is the only retry.
- **Nothing may raise between `eng.yt_upload` and `record_run` in `run()`.** Past that upload the
  video is live on YouTube; if no `PUBLISHED` row is written, `already_published_today()` answers
  False and the retry cron publishes a SECOND video into the same slot. Put new validation
  *before* the upload (see `normalize_shorts_meta`), or wrap it.
- **`_validate_script` mutates the LLM's dict IN PLACE, so a top-level key the model invents
  SURVIVES into the script.** Any key that run() computes itself (`receipts`) must be popped
  before the computing code runs, or a planted value impersonates the real one — and a planted
  non-dict read in the post-upload zone raises into the double-publish window.
- **requests' `timeout` is never a deadline.** It bounds the gap between socket reads; a
  slow-drip URL streams forever and holds the unattended run until the CI job kill. Every
  streamed download needs its own `time.monotonic` wall clock and a byte cap (`receipts.py`
  is the pattern).
- **Path strings burned into artifacts must split on BOTH separators** (`receipts._basename`).
  `pathlib .name` is platform-native: a backslash path keeps its full machine layout on the
  ubuntu CI runner — the test was green on Windows and red on CI. git's `Cloning into
  '<abs path>'` stderr is the same leak from the other direction.
- **Raw LLM output is never type-safe.** `_validate_script` had `setdefault("tags", [])`, which
  fills a missing key but does not coerce a wrong type — a comma-string answer raised and killed
  the run. Coerce every list/dict field you read from the model; `deliverable._as_list` is the
  pattern.
- The tool lane **teaches** its subject, so `gates.tool_unsuitable` rejects candidates rather than
  penalising them. It is the only gate in the repo that refuses a topic outright. It guards the
  tool lane ONLY — nothing stops another lane picking the same candidate up.
- **`signal_engine.rank()` returns ONE mixed list**, tool signals included (v3-A added the
  GitHub/HF/Product Hunt trending feeds for the tool lane). Anything that treats `ranked` as
  stories must go through `ai_pipeline.news_candidates()` first, or a repo becomes the news story.
- **A roundup's `source_url` is story 1's URL**, because that is what `_validate_script` is
  handed. Never read it as "the" source of a roundup: doing so stamped one outlet on the caption
  chip and every stat card. Use `source_chip()`; per-story data lives in `roundup_items`.
- **A clip is rendered before its duration is known — unless you move the call.** `step5_build`
  gives each clip in a scene `scene_dur/len(clips)`, so any GENERATED clip with an animation
  (the stat card) must be rendered to that exact share or it loops or gets cut mid-animation.
  `inject_cards` now runs after `scene_durations`; `inject_code_card` must stay after it,
  because `_lead_with` replaces a leading stat card rather than stacking a third clip.
- **Text burned on a frame must be MEASURED, never sized by character count.** Every surface got
  this wrong independently (Shorts hook, both thumbnail composers, the stat card) and every one
  of them shipped clipped or silently truncated text. `branding.fit_font` is the shared loop —
  and measure with the font that will actually be drawn (Shorts render with `short.ttf`, not
  `br._font`).
- **A tracked state file the run writes must be in BOTH `publish.yml`'s stash list AND
  `state_merge.FILES`.** `git checkout -B main origin/main` reverts anything that is in neither,
  silently, on every CI run. `state_merge` also needs merge semantics for its shape first — the
  fallback is a list union and raises on a dict, which under `bash -e` would lose ALL state.
- **A fail-soft seam must still SAY whether it worked.** `l2.splice` returned its input on both
  success and failure, so the caller burned a one-use clip and recorded it as injected on a
  failure. Fail soft means return `None`, not return something indistinguishable from success.
- **A keyword screen means different things on a name and in a document.** `UNSUITABLE_TOOL`
  was matched against both a 90-char repo title and 5,000 chars of README, so `bypass` refused
  unsloth's own PowerShell install line and ComfyUI's ctrl+b hotkey, while `c2pa`/`nsfw`/
  `deepfake` refused the C2PA SDK and two detectors — the tools that DEFEND against the subject.
  A term list needs a surface (`UNSUITABLE_NAME_ONLY`) and subject terms need a defensive
  exemption. Measure a policy list against real candidates before trusting it; every one of
  those was found by running the gate over live feeds, not by reading it.
- **Grounding and SCREENING are different jobs.** `script_tool` grounds the writer in the raw
  README (the rendered GitHub page is a mean 1,637 chars of chrome first) but passes README +
  page to `gates.tool_unsuitable`, because the page's topic tags are the only place a repo like
  `facefusion` declares itself. Narrowing what the writer reads must not narrow what the gate
  reads.
- **Anything published under `docs/` must be HTML.** `docs/.nojekyll` is committed, so
  GitHub Pages serves the directory verbatim — markdown is served as raw text and no Jekyll
  plugin (readme-index, relative-links) is available. `factverse/site.py` renders the pages.
- **A DERIVED artifact should be regenerated after `state_merge`, not stashed.** The site's
  HTML is rebuilt from `state/tools_index.json` in CI; only the source of truth needs the
  both-halves treatment (stash list AND `state_merge.FILES` AND merge semantics). The cheat
  sheet PDFs are the exception — an LLM wrote them once and they cannot be reproduced.
- **A key run() computes itself must be popped inside `_validate_script`, not once in run().**
  `cheat_sheet` and `receipts` are both `_CARRY` keys the model can plant. Popping in run()
  only covers the FIRST validation: `critique_pass` / `enforce_length` / `enforce_max_length`
  each validate again afterwards, and `_carry_over` restores only a key it finds in the source
  — so a value planted in a later rewrite answer survives. `_validate_script` pops both, and
  `_carry_over` hands the legitimate value back a line later. A planted `cheat_sheet` reached
  the PUBLISHED description (`.../tools/` with no file name) and escaped `docs/tools` via
  `../../../`. **Any artifact name derived from model output goes through
  `deliverable.safe_name`** — note its first cut split on `/` only, the Windows-green/CI-red
  separator trap for the third time in this repo.
- **A URL from the model is not safe to put in an `href` just because it is escaped.**
  `html.escape` does nothing about a scheme: `deliverable.url` is written by a model grounded
  in a third-party README, and `javascript:` on our own Pages origin is script execution.
  `screencap.py` guards this field with `startswith("http")`; `site.safe_link` is the same
  guard. Any NEW consumer of a model-supplied URL needs it too.
- **A loop that writes artifacts must isolate each item.** One unreadable page file aborted
  `site.rebuild`'s loop, skipping the index and sitemap writes below it — the site froze at
  its last good state on every future run while `publish_page` still returned a URL and the
  ledger still said `tool_page=True`. Per-item `try/except: continue`; a whole-loop `try` is
  a silent freeze waiting to happen.
- **`tests/test_pipeline_logic.py` is ONE 4,000-line module, so a helper name is global to
  every test in it.** v3-D appended its own `_row()` below notify's `_row(**over)`; the later
  `def` silently replaced the earlier one and 16 Telegram/X tests failed with a TypeError in
  code nobody touched. Grep `^def <name>` before adding a helper; prefix it with the phase's
  subject (`_ledger_row`).
- **A picker that reads the REAL ledger makes every older test of it depend on what was
  published.** v3-B.5's evergreen subject screen calls `learn.read_runs(RUNS_LOG)`; two older
  tests went red the day it landed because the live ledger's "The Chip Revolution" and LLM
  evergreens blocked their fixture ideas. Stub the reader as the consumer sees it
  (`ap.learn.read_runs`) in every test that reaches the picker, not just the new ones.
- **A learning metric needs the numbers per VIDEO, not the top-N.** The collector's top-25
  report is crowded out by Shorts; 11 of the first 33 v3 long-forms never appeared in any
  snapshot. `analytics.ledger_query_args` asks for the ledger's own ids. And `json.loads`
  accepts `Infinity`: coerce with `math.isfinite` (`learn._num`) before any `int()`.
- **In the storyboard page, hide with `opacity`/`display`, never child `visibility`.** A child's
  `visibility: visible` overrides a hidden parent — typed chat words leaked into every later beat.
  Tests passed; only rendered frames showed it. Render and LOOK after any template change.
- **Free LLM routes move.** GitHub Models was retired 2026-07-30; Groq/OpenRouter free rosters
  change monthly. `debate.panel()` skips a seat whose call fails — fix the config row, not code.
- Tests never run ffmpeg, the LLM, or the network. Build command args in a pure function and
  assert on the args; stub module attributes as the consumer sees them (`ap.llm.generate_json`).

- **The long-form is PRIVATE until `publishAt` fires.** `eng.yt_upload` schedules
  (`longform_slot_utc`, 16:45 UTC) while the run itself happens at ~12:23 UTC. Anything that
  ANNOUNCES the video — Telegram (`notify.py`), X, Reels — must run after that slot, off the
  ledger, not from `run()`'s post-upload zone; a link posted at upload time is dead for four
  and a half hours. `notify.pick_row` refuses a row whose `publish_at` is still in the future.
- **A secret in a URL leaks through the library's own exception messages.** `requests` quotes
  the full request URL inside `ConnectionError` ("Max retries exceeded with url:
  /bot<TOKEN>/sendMessage"), and Actions logs are public. Any seam that puts a token in a path
  must redact before printing — `notify._redact` is the pattern. Actions masks its own secrets;
  a local run and a fork do not.
- **Escape for the destination, not for Python.** `html.escape(quote=True)` emits the numeric
  reference `&#x27;` for an apostrophe; Telegram documents only `&`/`<`/`>` and never promises
  to decode numeric references, so every "OpenAI's …" title was at risk. And a hard size limit
  (4096 chars) is handled by shedding whole blocks, never by slicing — a cut mid-tag is its own
  API error.
- **A platform's character cap may not be measured in characters.** X's 280 limit counts
  WEIGHTED chars (twitter-text v3): every URL is 23 whatever its length, every emoji and
  CJK char is 2, everything else 1. `notify.weighted_len` is the count; `len()` would ship
  posts the API refuses with "Text is too long". Read the platform's counting rules before
  assuming a limit is a length.
- **Two surfaces announcing the same video need two idempotence lists.** `notified.json`
  (Telegram) and `notified_x.json` (X) are separate because ONE list would mark a video
  done for X the moment Telegram took it, and X would never post it. Each still needs the
  full both-halves treatment (`state_merge.FILES` AND every workflow's stash list) — the
  count of files that trap applies to now grows with every surface.
- **A fail-soft seam has to be fail-soft all the way to the top.** `_post_x` read its
  config flag and its secrets OUTSIDE its `try`, and `main()` has no handler of its own —
  a raise there fails the workflow the module exists to keep green. `_post_telegram` had
  the same shape. Both now open the `try` first; note the handler redacts with the token
  it captured rather than calling `_token()` again, because the read that raised must not
  be re-run inside the handler meant to survive it. The test that finds this stubs EVERY
  seam name to raise — a happy-path test never will.

- **A surface that re-uploads a FILE cannot live on the notify workflow.** `output/shorts/`
  is gitignored and dies with the runner, so the Short exists only inside publish.yml's job:
  `reels.py` runs as a step there, above the state-save. And the 16:45 publish-slot rule is
  about LINKS, not about content — a Reel carries no YouTube URL, so it may ship at 12:30 UTC
  while the long-form is still private. Before moving any future surface, ask which of the two
  it is.
- **A token in a query string is a token in a public log.** `requests` quotes the whole
  request URL inside its own exception text. Graph API POSTs send `access_token` as a form
  field and the GET sends `Authorization: Bearer` — verified live: a bad token in that header
  answers OAuthException **190** ("could not be decrypted"), no token at all answers **2500**,
  so the header is genuinely read and the URL stays clean.
- **A URL the SERVER hands back is still a URL you have to check.** Meta returns `upload_url`
  so clients need not hard-code a host, but that URL is where the Page token is about to be
  sent. `reels._upload_url` honours it only on `https://rupload.facebook.com/` (note
  `https://rupload.facebook.com.evil.test/` passes a naive `in` test and fails this one) and
  falls back to our constant otherwise — `site.safe_link` one layer down.
- **Every new surface repeats the same three files, and the count keeps growing.** A config
  kill switch, an entry in `state_merge.FILES`, and an entry in the writing workflow's stash
  list — now four times over (`notified.json`, `notified_x.json`, `notified_ig.json`,
  `notified_fb.json`). Never share one list between two surfaces: whichever posts first
  retires the video for the other, which then never posts it at all.

- **The checker must read everything the writer was ORDERED to use.** `script_tool` gave the
  writer `verified_facts` with the order "use these verbatim", then `run()` fact-checked against
  `grounding` (the README) alone. After B.1 opened the tool lane, all 4 tool scripts were blocked
  on their own true star and like counts. `gates.fact_sources` is the single source text for the
  check. Any new input a prompt hands the writer belongs in it, and must be popped in
  `_validate_script` so the model cannot plant it.
- **"Fallback to evergreen" can publish NEWS.** `build_script("evergreen")` falls through to news
  when `pick_evergreen_topic` returns no topic (09-29: tool blocked → news blocked → news
  published). Read the ledger `format`, not the log line that announced the fallback.

- **Captions and drawtext live in different coordinate systems.** `build_ass` writes PlayRes
  units, which libass scales to the real frame, so it stays at `captions.LAYOUT_W/H`
  (1280×720) whatever the canvas is. `drawtext` (the citation chip) is in VIDEO pixels and must
  scale with `fv.VIDEO_H`. Since v3-G.4 the long-form is 1920×1080, while every generated card
  is still a 1280×720 layout that the engine scales up. A new overlay has to pick the right
  system.
- **Re-binding `fmt` to the script's own format changes what the fallback sees.** An
  "evergreen" fallback that `build_script` turned into news looked like a fresh news block,
  and the chain re-ran without limit (09-29: 3 attempts). `MAX_DAY_ATTEMPTS` (v3-B.3) bounds it
  through `run(attempt=…)`. A new recursion into `run()` must pass `attempt`.

- **A source with no code block can never pass the tool lane.** v3-E containment needs the
  deliverable verbatim in grounding, so Product Hunt pages (stripped HTML) were rejected 3/3
  for days while the ledger showed "news"/"evergreen". v3-B.4 admits GitHub/HF only. And **a
  fence is not a command**: `_first_fenced` takes the FIRST block whatever its language —
  OpenDots' is a mermaid diagram. A fetch window can also cut a fence in half; the dangling
  opener then pairs with the next fence (`_fenced_block_raw` drops the cut copy).
- **A model-authored field not in `_CARRY` is a fallback that silently isn't there.** `titles`
  was dropped by the rewrite passes, so 2 of the 8 gutted titles had no alternate left.
  Model-written keys are CARRIED; only keys `run()` computes are POPPED. Decide which first.
- **`amix` normalizes by default.** `normalize=1` divides every input by the input count, so
  adding a quiet bed halved the voice (−19.8 → −25.7 LUFS) with no error. A bed under speech
  needs `normalize=0`. Measure a mix with `ebur128`; do not listen for it.
- **`xfade` emits one extra frame** (ffmpeg 8.1.2): a `concat` after a dissolve lands a frame
  late. `xfade_graph` trims to the probed length (`trim=end_frame`) before a hard cut. And the
  TS scene segments start at pts 1.4 s, so every input needs
  `setpts=PTS-STARTPTS,…,settb=AVTB` or xfade fails "timebase do not match". Count frames
  with `ffprobe -count_frames`; the audio-trimmed duration hides it.

- **Mixed colour tags inside a scene make the dissolve join drop frames.** v3-P.2's untagged
  stills next to recording pieces lost 9 s and fell back to hard cuts. Opening clips are tagged
  `bt470bg`; tag any new generated clip the same way. **But a clip must match what shares its
  SCENE:** the stat card and stock clips are untagged, so the v3-CL Ken Burns stills are untagged
  too (tagged, they cut a clone dissolve join to 247 of 540 s, with ffmpeg reporting
  "Reconfiguring filter graph"). The change is inside a segment, not between two of them. Find it
  with `ffprobe -show_entries frame=color_space` per segment. A JPEG also decodes full-range
  (yuvj420p), so convert it with `scale=out_range=tv`.
- **A free-image search needs the video's SUBJECT in it, and a filter on the subject's NAME.**
  Commons full-text search on a model's 2-4 word `visual_query` returned lumber, a baseball crowd
  and a nicotine molecule for a Roman-concrete video. The first fix filtered on every title word,
  and "Battle of Ain Jalut" then admitted any battle: 0 of 12 frames on topic. `sources.topic_words`
  keeps only X of "<Class> of X"; a narrow subject needs the Wikipedia articles of the people it
  names (`script_entities`, multi-word names kept whole: "Lake" alone is the generic article).
  Count on-topic frames on the QA sheet after every change; file names lie less than tests do.
- **Wording fixed by contract is recomputed where it is RENDERED, never carried in a dict.**
  The evidence `label` / status `wording`, and every catalog href, are rebuilt at render time.
  A clean merge of P.1 into K.1 silently swapped K.1's recompute for P.1's pass-through, so a
  planted "Best tool ever" label would have reached the public catalog. A test now pins it.
- **A hosted demo's frame 0 is not a settled page, and a changed page is not a visible
  result.** Some Spaces pre-load their first example's output, and Gradio 6 puts no element ids
  on components. A quota error shows in a toast, not on the red "Error" badge.
  `evidence.py` checks a visible pixel change in the output region; keep it that way.
- **Whisper clamps the first word to 0.00 s.** Any "speech starts by N s" gate needs the
  measured audio onset (`silencedetect`); take the later of the two.
- **Word budgets are a property of the voice.** edge-tts reads ~3.1 words/s and Kokoro ~2.5,
  so a 150-210 s band in words is only right for one of them. The opening gate measures the
  encoded duration; re-tune the budgets from CI's first pilot day.
- **Experiment fields reach `record_run` as ONE merged dict** (`{**_s1_ledger, **_p2_ledger}`).
  A second `experiment=` keyword is a TypeError inside the double-publish window. AST-check
  the PUBLISHED call for duplicate keywords after any merge.
- **`creatorContentType` is a dimension, never a filter**, in the YouTube Analytics API. Filter
  the on-demand rows in code.
- **Shorts "stayed to watch" and feed impressions are in NO public API** (Analytics or
  Reporting, checked 2026-11-04). Pilot B reads a Studio CSV export instead.
- **Screen candidates BEFORE cutting to N.** The shadow queue's first live pass spent all 3
  slots on Product Hunt pages that the free screen rejects anyway, and never reached the
  eligible repo.
- **A kill switch that defaults ON reaches every older test that walks that path.**
  `tests/conftest.py` pins the new growth switches OFF, and each phase's own tests turn them on.
  A new default-on switch belongs in that fixture too.
- **The node runs jobs as another user in session 0.** Its consequences:
  - A per-user Python/git install is invisible to that user, so `install.ps1` requires
    machine-wide installs.
  - A child started with `DETACHED_PROCESS` flashes a console; use `CREATE_NO_WINDOW`.
  - A `.env` saved with a BOM breaks its first key.
  - A node-wide env var reaches every job that imports your module.
  - Never test the installer for real on the owner's laptop: `-DryRun` only.

- **A fit loop has two ways to report success while the text is clipped.** A `display:none`
  element measures 0, so it always fits; and text measured before `@font-face` has loaded is
  fitted in the fallback font, then drawn in the real one. `trials.html` makes every state visible
  while measuring and sets `__ready` only after `document.fonts.load`. Both were found by reading
  frames, with `unfit` empty.
- **A timed reveal must hide the value, not only the tick.** The Live Trials rows ticked on time
  while "KEY WORDS 2/2" and the top score were already on screen before the replay. When checking a
  reveal, read a frame from BEFORE it.
- **`/boot` reads whichever branch the checkout is on.** While work sits on an unmerged integration
  branch, the main checkout's handoff is stale: on 2026-11-05 it was 5 weeks old and reported no
  phase to build. Before trusting it, compare `git branch -r --no-merged origin/main` and each
  branch's `docs/HANDOFF.md` title.
- **A clean stream is not a watchable show.** The first full Live Trials run had 0 decode errors
  and 75% of its time without voice. List each window's longest unchanged frame from `list.txt`.
- **A rule that can only block must be measured on real candidates before it ships.** The P.1
  evidence rule and the S.1 label gate passed every test, then blocked 7/7 tool videos and 6/6
  native Shorts in their first week, and the fallback published filler. The owner judged the
  whole review by that. Before merging a gate, run it over a week of real candidates and write
  down its pass rate. Since v3-R only truth, rights and usable-render failures may block (D8).
- **`_render_longform` has TWO if/elif chains that both start `if arm:` — read them apart.** The
  first places the opening or the evidence clip (before step5_build); the second decides who makes
  the thumbnail and Shorts (after it, `else: _make_extras` for every non-arm render). On
  2026-11-12 they were read as one chain, a "missing thumbnail" bug was reported that never
  existed, and dead code was added; an independent review caught it.
- **`recovery_cohort` was turned OFF on 2026-11-30** (owner: back to daily posting; the cohort
  had published 0 videos in 18 days). Turned on, it reaches `decide_format`, `run()`'s first lines,
  `_fallback_format`, the tool lane, `script_tool`, the rewrite passes, the render, the Shorts
  slots and `screencap`. conftest turns it off suite-wide; a test that needs it sets
  `RECOVERY_COHORT=1` (`tests/test_r2_cohort.py`).
- **The rewrite passes judge by the GENERIC rules.** `critique_pass` rule 5 wants a number or FREE
  on the thumbnail and rule 1 a "what you can do" scene 1 — it undid the cohort's answer-first
  packaging. A format with its own contract must skip it (Pilot A and the cohort do) and restore
  its packaging after the length passes.
- **A Playwright VIDEO ignores `device_scale_factor`; a SCREENSHOT honours it.** A 640x360 viewport
  at scale 3 records into one corner of a 1920x1080 video, but screenshots at exactly 1920x1080.
  Phone-readable page footage is therefore built from stills (`screencap._shoot_pages`).
- **`learn.video_id` only matches real 11-character ids.** A test fixture id like "VID1" makes every
  ledger lookup miss silently; use 11-character ids in tests.
- **Schedule rules are about the PUBLISH day.** `scheduling.long_slot` rolls to tomorrow when the
  run is late; check a weekday rule against the slot's date, never `utcnow()`. The duplicate
  guard too: `already_published_today` checked only the run day, so a late run on day N-1 and an
  earlier run on day N both filled day N's slot — 6 days in the ledger had two long-forms at
  16:45 (found 2026-11-12). The cron has fired 4-8 h late every day since 10-23.
- **`continue-on-error` hides an outage for as long as nobody reads the step.** The CI browser
  install failed in 1 s on every run from 2026-11-03 (`ubuntu-latest` became Ubuntu 26) and the
  cohort, which has no stock fallback, published nothing for 12 days while each job looked green
  or failed with a generic exit 1. A soft step that a lane depends on needs its own CHECK step
  that emits `::error::` (`Check Chromium launches`). Pin the runner image; move it only with
  the dependency that broke.

- **A test that reaches `Producer.make_standby` must patch `rl.LIVE_DIR`.** It deletes
  `temp/live/standby`, and in a worktree `temp/` is a junction to the main checkout — the folder
  the live stream is reading. `_l2_dead_page` in `tests/test_radar.py` is the pattern.
- **A half-started sync Playwright blocks the next `start()` on that thread.** If `launch()`
  raises after `sync_playwright().start()`, the event loop stays and every retry fails with
  "Sync API inside the asyncio loop". `Renderer.__init__` stops it before re-raising.
- **A "resume" script must be standing, not one-shot.** `resume_on_power.ps1` exited after its
  first restart, so a second power cut would have left the stream down. And **"the runner is
  alive" is not "the stream is live"**: a session that dies in under 10 minutes waits 15. Before
  telling the owner a stream will run until a time, read the public `/live` page and the last
  lines of `logs/radar_live.log`, and say what would stop it (battery, memory, router).
- **Radar Live dies when the machine is out of commit, not out of RAM.** 26.0 of 27.6 GB
  committed (12 GB fixed page file) gave `Page.screenshot` / `TargetClosedError` four times on
  2026-11-26, and Git Bash "fork: Resource temporarily unavailable". Check
  `Win32_OperatingSystem.FreeVirtualMemory` before a live day; do not run the full suite while live.
- **A clone that reads a ToolDojo path inherits ToolDojo's state.** The one-video-a-day guard read
  `origin/main:state/runs.jsonl`, so a clone would have skipped every day ToolDojo published. Any
  new `state/…`, `output/…` or env-key read must go through the channel (`fv.CHANNEL_ID`,
  `channels/<id>/.env`); `scripts/clone_run.py` blanks ToolDojo's keys for the same reason.
- **Gemini 3.x splits one answer over several `parts`.** Reading `parts[0]` returned 242
  characters and "No script produced" on the first real clone run. `llm._gemini_text` joins every
  non-thought part.

## Definition of done here
A phase is done when the tests pass AND the artifact was produced and inspected — watch the
frames, read the PDF, print the assembled description. "The code runs" is not evidence.
Commit per working unit, push the branch, never push to main, and finish with `/handoff`.
