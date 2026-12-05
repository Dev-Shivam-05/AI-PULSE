
## 2026-08-23 — story-lane hardening (Phase C.2)
The same treatment C.1 gave the tool lane, applied to news / evergreen / roundup — the lanes
that publish every day and had never been searched for defects of their own. 12 defects, each
reproduced before its fix, verified against the live signal engine. Contract:
`docs/spec/ai-pulse-v3c2.md`.
- **The story lanes now read story signals only** (`news_candidates`). v3-A put the GitHub / HF /
  Product Hunt trending feeds into the same `rank()` list, so the viral judge and the weekly
  countdown were scoring repos as news. Live 2026-08-23: ranked #1 and #2 were both `kind="tool"`
  and #1 was the AI-provenance stripper — which `gates.tool_unsuitable` refuses to *teach* and
  guards nowhere else. The news lane could still have written it up.
- **If the fact-checker cannot run, the lane does not write.** `gates.FACTCHECK_MIN_CHARS` (200,
  already inside `fact_check`) is now the news/roundup grounding floor. Below it every accuracy
  gate passed for free and the confidence `facts` component read 1.0 — the same score a fully
  verified script gets. Evergreen is ungrounded by design and is untouched.
- **The roundup's gates read the text the prompt read.** They used to re-fetch `picked[:3]`: a
  transient failure handed `verbatim_overlap` an empty string (a free pass on the copy gate) and
  stories 4-5 were never checked in either pass. Live pooled grounding is now 6,004 chars.
- **One outlet may not own the countdown.** The old dedup only skipped a repeat once three
  distinct sources were banked, so it never fired on a dominant feed: live today it produced five
  TechCrunch stories out of five, on the one format whose defence is curation. Now three outlets.
- **The roundup stops misattributing itself.** `source_chip()` — the caption chip and every stat
  card used to carry story 1's domain across all five stories, and the "Sources in description"
  branch was unreachable. The description now actually lists all five sources.
- **The advice gate reads the whole script.** Its LLM confirmation was armed from the first 2,000
  chars of a ~5,500-char narration.
- **Evergreen dedup is near-duplicate, at 0.7** (`EVERGREEN_DUP_OVERLAP`). Exact string equality
  was the only guard; the engine's 0.5 headline default over-blocks this lane's own
  "how does X actually work" template (measured: 0.67 for two different subjects, 1.0 for the
  true re-word).
- A dead roundup falls back to evergreen — Sunday is the only roundup slot there is.
- `record_run` can no longer raise (`default=str`, broad except): it is the last statement of the
  publish window C.1 closed. Rows now carry `grounding_chars` for v3-D.
- `_notify_review` no longer announces a veto window on an HTTP 404 — `requests.post` does not
  raise on 4xx, so the log claimed a review issue that did not exist.

## 2026-08-23 — tool-lane pre-flight hardening (Phase C.1)
Six-surface adversarial audit of the never-executed `format=tool` path, run because the next
step is a live supervised dispatch. 34 candidate defects → 8 confirmed after refutation, plus
2 found by hand. Every one reproduced before its fix. Full contract: `docs/spec/ai-pulse-v3c1.md`.
- **A tool video is an endorsement, so the tool lane now REJECTS, not just penalises.**
  `gates.tool_unsuitable` screens title and README for circumvention / safety-defeat / piracy.
  Verified live: the day's #1 tool candidate was `watermarks-remover: Strip multi-vendor AI
  provenance marks`, with two `Qwen3.8-27B-Uncensored` forks behind it. Without this the first
  tool video the channel ever published would have been a guide to defeating AI provenance.
- **Grounding floor 1200 chars** for the tool lane (owner-approved). Product Hunt's ~640 chars
  of nav chrome cleared both `fetch_text`'s 400 floor and `gates.fact_check`'s 200 skip, so
  claims were fact-checked against "Overview Reviews 1 Team More" and blocked the day. This
  corrects the Phase-C handoff's claim that PH pages "ground thinly, so script_tool often
  rejects them" — it accepted them.
- **Hugging Face grounds on the raw model card only**, never the page. The page's readable text
  is inlined `chat_template` JSON, so the old empty-page repair branch could never fire.
- **Nothing may raise between `yt_upload` and `record_run`.** A raise there left a video live
  with no `PUBLISHED` row, so `already_published_today()` said no and the retry cron published a
  second video into the same slot. The re-hook tripwire now fires before the upload instead.
- **`fmt` is re-bound from the returned script**, so a `tool → evergreen` fallback stops being
  logged as a tool video — that ledger is what v3-D is supposed to learn from.
- The cheat sheet renders the whole command; the wrap used to be sliced to two rows, shipping a
  command cut mid-flag that still looked copy-pasteable.
- State-save survives a dispatch from a feature branch by committing the run's tracked writes
  onto the throwaway branch — **not** by forcing the checkout, which would discard them.

## 2026-08-22 — v3 utility pivot (Phase A)
- **Pivot locked:** "about AI" news essays → "AI you can use today" tool videos. Driver: 90-day
  data (0:38 AVD, 5 subs); reference model = HyperAutomation Labs transcript (video as a
  transaction: viewer leaves with repo link + command + shortlist).
- News viral bar 7→8/10; word floors are sanity-only (600-620); **cap 900** is the new law.
- Blocked gate on an auto run falls back to forced evergreen — a blocked story never costs the day.
- Captions display script spelling force-aligned onto whisper timings (1:1 blocks only).
- Tool lane gated behind `tool_format:false` until the Phase-B screen-recording engine exists.
- Income path pre-YPP = description deliverables (PDF in Phase C), NOT ads.

## 2026-08-22 — v3 original-visuals engine (Phase B)
- **Tool videos are illustrated by the tool itself.** `factverse/screencap.py` records the tool's
  real page with headless Chromium (1920×1080, dark) and cuts it into sequential per-scene clips;
  Pexels is used for tool videos ONLY when capture fails (soft fallback), not as a ≤30% mix.
- Recording length is sized from the script's word count (60–300 s) because the script exists
  before visuals are fetched; scenes keep `step5_build`'s loop/cut fitting, so no exact cuts.
- Blank page-load head is trimmed by MEASURED `goto` latency (floor 2.5 s), not a constant.
- Code card = the deliverable rendered as a terminal card (Pygments bash, JetBrains Mono 22px);
  it leads the final scene and the first post-hook install/run scene, and REPLACES a stat card
  there rather than stacking (a scene's time is shared equally between its clips).
- Tool thumbnail = page screenshot + 2–4 word overlay (Inter Black, white on #DC2626, red
  baseline). Person-cutout retired for tool videos; fonts are bundled (OFL) in assets/fonts.
- Every LLM rewrite pass carries the same `_CARRY` key set — the advice-gate rewrite had carried
  only 4 keys and silently dropped `deliverable`. The deliverable description block is idempotent
  and re-appended before render for the same reason.
- CI: playwright pinned exactly (the browser cache key hashes requirements-ci.txt); the chromium
  install step is `continue-on-error` — a missing browser degrades to stock, never a lost day.
- `tool_format: true` at merge. The supervised first tool run happens in CI (no API keys exist
  locally): `workflow_dispatch` with `format=tool`, before the day's 12:23 UTC cron.
- HF model pages are JS-thin: `script_tool` grounds from `/raw/main/README.md` as a fallback.

## 2026-08-22 — v3 income + packaging (Phase C)
- **Every tool video ships a free 1-page cheat sheet** (`factverse/deliverable.py`, reportlab,
  A4, exactly one page). Sections come from one LLM extraction; on failure the sheet still ships
  with the deliverable. There is never "no PDF" — the transaction is the product.
- The PDF **name is decided before upload** (so the description can link it) and the **file is
  written after upload** (so it carries the video URL). The name rides on the script as
  `cheat_sheet` and is in `_CARRY`.
- **Links go above the fold**: `place_description_blocks` inserts 🔧 deliverable + 📄 cheat sheet
  + `promo_block` directly under the hook paragraph. v3-A appended the deliverable at the END of
  the description, which is below the fold and effectively invisible.
- Paragraph 1 is computed on the LLM's own text: `_validate_script` manufactures a
  `\n\nSource: …` tail, and splitting on that put the links below the whole body.
- **The description block is verified, not trusted.** An LLM rewrite pass can echo the block back
  mangled; matching on the 🔧 marker alone could ship a public link to a file we never wrote, so
  the exact expected block is compared and a stale fragment is cut and re-inserted.
- The cheat-sheet link is only added when a PDF will actually be written (`_has_cheat_sheet`
  mirrors `make_cheat_sheet`'s condition exactly: `format == "tool"` and a deliverable).
- **Affiliate slot** = config `promo_block`, empty by default, inserted verbatim. Income ladder
  is wired before there is anything to sell, so adding an affiliate is a config edit, not a code
  change. Still no ads, no email capture, no paid product (spec decision 9 stands).
- Hosting = GitHub Pages from `main` `/docs` (₹0), `deliverable_base_url` in config. Pages needs
  one owner click; `GITHUB_TOKEN` pushes may not trigger the Pages build, so the link is verified
  with `curl -I` after the first tool run rather than assumed.
- LLM list fields are coerced (`_as_list`): a bare string was being iterated into characters.
  Any future LLM-shaped list field must go through it.

## 2026-08-24 — v3-C.3 render-surface hardening
*Everything downstream of the finished script. C.1 covered the tool lane and C.2 the story lanes,
so every lane's selection and scripting path had been searched — the surfaces that turn a
validated script into what a viewer sees never had. 10 defects, each reproduced by a failing test
first. Spec: `docs/spec/ai-pulse-v3c3.md`.*

- **A stat card is rendered to the slot it will actually occupy.** `inject_cards` moved to after
  `scene_durations` and takes `scene_durs`; the card is rendered at `scene_dur/(clips+1)`, the
  share `step5_build` really gives it. At a fixed 4.0s it either looped (replaying the count-up
  mid-scene) or was cut before the count finished — measured, a 1.0s share of the 4.0s card
  displays `43%` for a true `54%`.
- `inject_code_card` must stay AFTER `inject_cards`: `_lead_with` REPLACES a leading stat card so
  a third clip cannot squeeze the command below readable length.
- **The card's final frame is the stat, verbatim.** `_count_seq` re-rendered the number through a
  format spec at its own end point: `120.5 billion` → `120 billion`, `154.7%` → `155%`. It also
  used to be cut mid-word by `stat[:12]` (`120.5 billio`) and to overflow the card
  (`2,400 percent` = 1,304px on 1,280px).
- **`branding.fit_font` is the one shrink loop.** Extracted from `make_tool_thumb`, the only
  surface that already measured its text; now used by the card, `compose`, `_text_block` and
  `make_tool_thumb` itself. A character-count ladder is not a width.
- **Two caption phrases are never on screen at once.** `build_ass` clamps each event's end to the
  next event's start. Measured over the 24 archived `state/assets/*/captions.ass`: 5,626 of 6,515
  boundaries overlapped (86.4%); re-timed, 0 of 6,511. Confirmed on screen — libass stacks
  overlapping events, so the incoming phrase was shoved up over the outgoing one for 0.1s at
  ~86% of phrase changes in every video shipped.
- **A Short's hook is fitted by measurement, not a character count**, using the font drawtext
  actually loads (`short.ttf`), not `br._font`. The old wrap dropped the pending word on reaching
  two lines: `Anthropic benchmark methodology quietly changed again` shipped as
  `Anthropic` / `benchmark`. `gates.fact_check` verifies the FULL hook_text, so that cut also
  broke the fact-check contract.
- **`find_best_moments` output is coerced** (`shorts.normalize_moments`). It ends in
  `return d["moments"]` on raw Gemini JSON; a string `scene_num` or null `hook_text` raised
  past the finished video, the thumbnail and every `record_run` call.
- **An empty `thumb_text` falls back to the title.** Both composers skipped the headline and still
  saved the image — publishing a graded photo with no text. A WHITESPACE value is truthy, so the
  `or` fallbacks already in the callers never fired for it.
- **`l2.splice` returns `None` on failure**, so `inject` consumes and records a clip only when it
  is really in the video. A failed splice used to burn a one-use clip AND satisfy the
  `require_insight_block` O1 gate with a video containing no human take.
- **`state/l2_usage.json` and `state/stock_ledger.json` survive the CI state-save.** Both tracked,
  both written by the run, both absent from the stash list and `state_merge.FILES` — so
  `git checkout -B main origin/main` reverted them every run. They are dicts and the fallback
  merger is a list union, so they needed their own semantics (`_merge_used`, `_merge_seen`)
  before being added, or the state-save step would have raised and lost everything.
- **A scene keeps its full duration when a clip fails to encode.** Measured with real ffmpeg:
  one corrupt clip in a 3-clip 30s scene produced a 50.00s video against 60.00s of narration —
  the tail cut off, and `qa_video` passes it (50 > 60 × 0.75). Now 60.00s, drift 0.00s.

## v3-C.4 — tool suitability screen precision (2026-08-24)
- **The suitability list is screened by SURFACE.** A term does not mean the same thing in a
  90-char repo name as in 5,000 chars of prose. Measured over 28 flagship AI tools, `bypass`
  refused unsloth (its own Windows install line is `-executionpolicy bypass`), ComfyUI
  (`ctrl+b` bypasses a node) and yt-dlp, and `crack` refused transformers ("a sassy,
  wise-cracking robot" in an example prompt). `UNSUITABLE_NAME_ONLY` matches the title only.
- **A tool that DETECTS the thing is not the tool that DOES it.** 6 of 11 defensive tools were
  refused by their own subject — including the official C2PA SDK and CLI, which the term `c2pa`
  was added to protect, plus two deepfake detectors and two NSFW safety classifiers.
  `UNSUITABLE_SUBJECT` exempts a document that reads as defensive within `DETECTOR_WINDOW`,
  unless an evasion claim ("undetectable", "anti-detection") sits in the same window.
- **`DETECTOR_WINDOW = 120`** — measured, the nearest defensive word was 5–69 chars away in the
  six blocked defensive tools and 1,049 in the live stripper. Covers the observed max with
  ~1.7x margin, ~9x below the control.
- **Repo punctuation normalises to spaces before matching.** The live
  `ShadowAqueduct/watermark-remover` PASSED the title screen because the list held
  `watermark remov` (space) and `watermarks-remover` (plural); it was caught only because its
  README quotes the other repo's name in ASCII art. One line closes the whole class.
- **A GitHub tool video is grounded in the raw README, not the rendered page.** Measured mean
  **1,637 chars of GitHub chrome** ("You signed in with another tab or window", the file
  listing) preceded every README, so ~1/3 of the 5,000-char window was UI — text the LLM was
  told to "ground every claim in" and that `gates.fact_check` verified against. Same 28 tools:
  1/28 blocked on the page window vs 4/28 on the full README, i.e. the verdict depended on
  where a word fell in a document.
- **Grounding and screening are different jobs.** The rendered page carries the repo's topic
  tags, the strongest intent signal GitHub exposes and the one thing the raw README lacks —
  `facefusion` is declared only by its topics (`deep-fake deepfake face-swap faceswap`), so
  grounding on the README alone would have let it through. The writer gets the clean README;
  `tool_unsuitable` reads both.
- **`FaceForensics` stays refused and that is correct.** It was on the defensive list until its
  README was read: it ships "the two stage FaceShifter face swapping method ... able to generate
  high fidelity identity preserving face swap results". Recorded because the first instinct was
  to force it green.

## v3-E — receipts + packaging precision, part 1 (2026-08-24)
- **The writer only states numbers it was HANDED.** `_verified_facts` fetches stars/license/
  last-update from the official APIs per candidate (GH_TOKEN when present, fail-soft {}),
  goes into the prompt as a VERIFIED FACTS block, rides `_CARRY`, feeds the stat cards and
  the PDF receipts line ("179,325 stars · MIT · checked 2026-08-24" — rendered and read).
- **The copy-paste contract is enforced, not requested.** A deliverable not verbatim in the
  source is replaced by the source's own first fenced block, else the candidate is rejected.
  This required `fetch_text` to stop collapsing newlines — the review proved the repair was
  dead code against real grounding, and the test had fabricated the only shape it could pass on.
- **A number promised on the packaging must exist in the video.** `gates.packaging_payoff`,
  token-exact, suffix-aware, mutating deterministically; the tool-lane title template never
  leaks to other lanes; a mangled thumb blanks so the title fallback fires.
- **The honest-limitation scene cites the tool's own bug tracker** (top-commented open
  issues, PRs filtered) instead of inventing humility from a vendor README.
- **Brand surfaces follow config.** Wordmark, tagline, banner and PDF header all render from
  `channel_name`/`tagline`; `assets/.brand` stamps what the bumpers were rendered for and
  mismatches force a regen — the ToolDojo rename applied itself and was frame-inspected
  (TOOL gradient + DOJO white, "AI YOU CAN USE").
- **The paid voice is a flag, not a dependency.** ElevenLabs runs first only when flag+key+
  voice id all exist, skips dialogue scripts, drops punctuation-only words, and any failure
  lands in kokoro→edge unchanged. publish.yml hands the secret through; unset = inert.
- **Verification is mutation-tested where it matters.** The PDF receipts test spies the
  canvas draw seam because the review deleted the render block and the suite stayed green.

## 2026-08-24 — v3-E.2 receipts.py
- **The check downloads, it never executes — absolute.** pip pinned to wheels
  (`--only-binary :all:`, an sdist download runs setup.py), `--no-cache-dir` (a cached
  wheel is a 0.1s "download" — a lie), shallow clone, wall-clocked+capped fetch. Refusal
  is the default for anything shell-shaped (`|`, `&&`, `;`, `$(`, backticks, docker, npx,
  `<(`, `pip install .`/`-e`/`-r`): a refused segment costs the beat, never the day, and
  never stamps a 10KB installer stub as "the download".
- **The beat's numbers are our own measurement, not source claims** — inserted AFTER
  fact_check on purpose, and BEFORE packaging_payoff so a thumb number spoken only in the
  beat counts as kept.
- **Only `add_beat` may set `script["receipts"]`.** `_validate_script` mutates the LLM's
  dict in place, so any top-level key the model invents survives into the script; run()
  pops `receipts` after the format re-bind and the post-upload ledger read is
  isinstance-guarded (a planted non-dict raised in the double-publish zone).
- **requests' `timeout` is never a deadline.** It bounds the gap between socket reads; a
  slow-drip URL held the run until the CI job kill on both cron firings. Every streamed
  fetch carries its own `time.monotonic` wall clock and byte cap.
- **Anything burned into an artifact splits paths on BOTH separators.** `pathlib .name`
  is platform-native — the Saved-line test was green on the Windows dev box and red on
  ubuntu CI, and git's `Cloning into '<abs path>'` line re-shipped the same leak.
- **Glyph width probes cannot detect tofu** (tofu has width). A glyph that must render
  becomes a word (`OK:`), not a probed fallback — second occurrence of this bug class
  after the thumbnail star.
- **Animated clip frame counts CEIL to their slot share** — `int()` flooring left the
  clip 1/30s short, step5_build looped it, and animation frame 0 flashed at the cut.


## 2026-08-31 — v3-F.1 the site (spec: docs/spec/ai-pulse-v3f1.md)
- **`docs/.nojekyll` is committed, so Pages serves the directory verbatim.** There is no
  Jekyll, no plugin allowlist and no build step — markdown would be served as raw text.
  Anything published under `docs/` must therefore be written as HTML. (This closes the
  jekyll-readme-index / jekyll-relative-links question: those plugins are irrelevant here.)
- **The catalog is the source of truth, the HTML is a build artifact.**
  `state/tools_index.json` is state (stashed + union-merged); `docs/*.html` is regenerated
  from it after `state_merge` on every CI run. The PDFs still stash to /tmp because an LLM
  wrote them once and they cannot be reproduced — HTML can, so regenerating beats copying.
- **A derived artifact needs no stash, but its SOURCE needs both halves of the trap.**
  `state/tools_index.json` is in `state_merge.FILES` *and* the publish.yml stash list, with
  its own merge semantics (union keyed by `page`) — the generic list union dedups on exact
  equality, so a retry with a new `video_url` would have printed the same tool twice.
- **The description's 📄 line links the PAGE, not the PDF** (supersedes v3-C decision 8).
  A PDF opened from mobile YouTube is a bad experience; the page carries the copy-button
  command, the embed and the PDF as a download, and it is the URL F.2/F.3 will share. The
  pinned comment carries the same promise, so it links the same place. One `<date>-<slug>`
  stem serves both files, so the name is still decided before the upload.
- **One extraction, two consumers** (`deliverable.sheet_for`): the PDF and the page render
  the same sheet. A second `extract_sheet` call would pay for it twice and could disagree
  with itself. A *raising* extraction now falls back instead of losing the sheet — the
  module's own docstring already promised that, and only the `return None` path honoured it.
- **`cheat_sheet` was the `_CARRY` trap in a new place, and it was already live.**
  `_validate_script` mutates the LLM dict in place, so a model-planted `cheat_sheet` key
  survived: it was stamped into the PUBLISHED description and joined onto `TOOLS_DIR`,
  where `../../../x.pdf` wrote outside `docs/` while the writer reported success. run()
  now pops it beside the `receipts` pop (run() computes the name itself), and
  `deliverable.safe_name()` basenames on BOTH separators and filters the charset.
  Any future artifact name derived from model output goes through `safe_name`.
- The first cut of `safe_name` split on `/` only — green on Windows, red on the ubuntu
  runner. That is the **third** time this exact trap has been hit in this repo.

### v3-F.1 review pass — what the 9 defects taught (2026-08-31)

- **Popping a plantable `_CARRY` key ONCE in `run()` is not a fix.** `critique_pass`,
  `enforce_length` and `enforce_max_length` each validate again afterwards, and
  `_carry_over` restores only a key it finds in the source — so a value planted in a
  *later* rewrite answer survives. The pop belongs inside `_validate_script`, which every
  pass runs before `_carry_over` hands the legitimate value back. This is why v3-E.2's
  `receipts` fix was incomplete too: both keys are now popped in one place.
- **`html.escape` is not URL validation.** A scheme is not a metacharacter, so an escaped
  `javascript:` href is still script execution — on our own Pages origin, from a URL a
  model wrote while grounded in a third-party README. `screencap.py` had guarded this exact
  field with `startswith("http")` since v3-B; the site did not inherit it. When a field is
  already treated as untrusted somewhere in the repo, find that guard before writing a new
  consumer.
- **A whole-loop `try` around artifact writes is a silent freeze.** One unreadable page
  file aborted `rebuild`'s loop, skipping the index and sitemap writes below it — the site
  froze at its last good state on every future run, while `publish_page` still returned a
  URL and the ledger still recorded `tool_page=True`. Per-item `try/except: continue`.
- **Sanitising the write path is not enough if other surfaces publish the raw value.**
  `rebuild` cleaned the file name; the canonical, the index href and the sitemap `<loc>`
  used the raw one, so they could advertise a URL the generator had refused to create. One
  function (`entry_name`) now answers for all four.
- **A guard placed after `sorted()` never runs.** `render_sitemap`'s `isinstance` filter
  ran on the sorted output, so the non-dict it was written for reached `.get()` first.
  Filter, then sort.
- **A boolean config key must use `fv.flag`, never `fv.setting`.** `setting` returns an env
  var as a string and `bool("false")` is `True`, so `site_pages` could not be turned off
  from Actions. Every new kill-switch goes through `flag`.
- **Truncating a file name must not eat its extension.** `safe_name`'s `[:120]` cut after
  the dot, leaving the PDF writer and the page linker looking for different files.
- **When a fail-soft seam returns `None`, the consumer must be told.** `make_cheat_sheet`
  returning `None` still produced a page advertising the download; `run()` had the answer
  and discarded it. Pass the result, do not re-derive the assumption.
- **An announcement belongs after the publish slot, not after the upload.** `yt_upload`
  uploads private with `publishAt`, so anything posted from `run()`'s post-upload zone
  links a video that is unavailable for four and a half hours. v3-F.2 is therefore a
  second workflow (16:55 UTC) reading the ledger, not a call inside `run()`. Any future
  distribution surface (X, Reels) belongs in the same place, for the same reason.
- **The generic merge fallback needed the same `isinstance` guard as the special cases.**
  `state/notified.json` was the first file since v3-F.1 to use `_merge_list`, and a
  corrupt or scalar body raised `TypeError` there - inside the one CI step with no
  `|| true`, where `bash -e` loses ALL state. Fixed in `_merge_list`, which also protects
  `used_topics.json` / `used_urls.json`.
- **A platform's escaping rules are the platform's, not Python's.** `html.escape(quote=True)`
  emits `&#x27;` for an apostrophe - a numeric character reference the Telegram Bot API
  documents no promise to decode, and "OpenAI's ..." is the commonest story title shape.
  Escape exactly what the target documents (`&`, `<`, `>`), and check the rendered output.
- **A hard API size limit must be handled by shedding, not slicing.** `sendMessage` rejects
  >4096 chars with a 400, which costs the whole post; a raw truncation can cut mid-tag and
  earn its own 400. Drop optional blocks by VALUE (prose, then the page link, then the
  command) and keep what the message exists to deliver.
- **Secrets go in `.env` locally and Actions secrets in CI - never a tracked file.**
  `config.py` loads `.env` on import and a real environment variable always wins, so the
  same code path serves both. `.gitignore:3` covers `.env`; after adding any secret,
  `git grep` for it before committing.
- **A character cap is not always measured in characters.** X's limit is 280 *weighted*
  chars (twitter-text v3): every URL costs 23 whatever its length, and every emoji or CJK
  character costs 2. `len()` would have shipped posts the API refuses with "Text is too
  long". Read the platform's own counting rules before assuming a limit is a length.
- **Two surfaces announcing the same thing need two idempotence lists.** One shared
  `notified` file would mark a video done because Telegram took it, and X would then never
  post it at all. `state/notified.json` and `state/notified_x.json` are separate, each with
  the both-halves treatment, so the surfaces fail and retry independently.
- **Hand-roll a protocol only against published known-answer vectors.** OAuth 1.0a is
  ~35 lines of stdlib and avoids a dependency in an unattended job — but only because
  RFC 5849's base string and Twitter's own signature example are pinned in tests. Without
  those, the first proof would have been a 401 from a live API with four ways to be wrong.
- **A fail-soft seam has to be fail-soft all the way to the top.** `_post_x` read its
  config and secrets OUTSIDE its `try`, and `main()` has no handler — a raise there would
  have failed the workflow the module exists to keep green. Found by the test that stubs
  every seam to raise, which is why that test enumerates names rather than a happy path.
- **A surface that re-uploads a FILE lives where the file is.** Telegram and X announce a
  link, so they run from the 16:55 notify workflow off the ledger. IG/FB Reels re-upload the
  Short itself, and `output/shorts/` is gitignored and dies with the runner — so v3-F.4 runs
  as a step inside `publish.yml` instead. The alternatives (an artifact handoff between two
  workflows, or hosting every Short on a public GitHub Release) both add a permanent seam to
  move one file that was already sitting in the working directory.
- **The publish-slot rule is about links, not about content.** Nothing may ANNOUNCE the
  long-form before `publishAt` (16:45 UTC), because the link is dead until then. A Reel is a
  re-upload, not an announcement: its caption carries no YouTube URL at all, so it can ship at
  12:30 UTC with nothing dead in it.
- **Instagram automation is only banned when it impersonates a human.** The old
  `instagrapi` path logs in with a username and password from a datacenter IP; the official
  Graph API is authenticated, rate-limited and first-party. `docs/CONTENT_PLAYBOOK.md` said
  "Instagram stays manual" about the former and has been corrected.
- **A token in a query string is a token in a log.** Graph API POSTs send `access_token` as a
  form field and the GET sends `Authorization: Bearer` — verified against the live API, where a
  bad token in that header answers OAuthException 190 ("could not be decrypted") while no token
  answers 2500. `requests` quotes the whole request URL inside its own exception text, and
  Actions logs are public.
- **A URL the server hands back is still a URL you have to check.** Meta returns `upload_url`
  so clients need not hard-code a host — but that URL is where the Page token is about to be
  sent, so `reels._upload_url` honours it only on `https://rupload.facebook.com/` and falls
  back to our own constant otherwise. Same rule as `site.safe_link`, one layer down.

## 2026-09-26 — v3-D learning loop v1 (spec: docs/spec/ai-pulse-v3d.md)

- **v1 measures first and pulls one guarded lever.** The queued goal was "feed the ledger
  into topic/packaging choices", but the data measured before locking cannot carry that: a
  long-form gets 1-43 views (median ~4), and `estimatedMinutesWatched` is an integer, so a
  2-view video reads as 0 s. A loop tuned on that learns noise. The only lever wired is the
  news hook rotation, behind thresholds (>=5 mature videos AND >=100 views per arm, drop below
  0.5x the best, never below 3 active) that keep it inert until the numbers mean something.
- **Ask the API for the ledger's own video ids, not the top-N.** The top-25-by-views report is
  crowded out by Shorts: 11 of the first 33 v3 long-forms never appeared in any snapshot.
- **Weighted AVD comes from the API's per-video `averageViewDuration` seconds**, weighted by
  views — never `minutes * 60 / views`.
- **No new state file.** The rotation is recomputed from `runs.jsonl` + `analytics.jsonl` on
  every run, so nothing needs the stash-list + `state_merge.FILES` treatment. Likewise the
  per-run `output/demo/learn/scoreboard.txt` is gitignored; the committed inspection artifact
  is `scoreboard_approx.txt`.
- **`pick_hook_pattern`'s no-repeat window became `len(active) - 1`.** With all 5 active that
  is the old 4, so behaviour is unchanged (tested against the old implementation over every
  recent-history up to length 6). A fixed 4-wide window over a pool of 4 would exclude every
  pattern and pin the fallback forever.
- **Format choice stays out of the loop**, and v3-B.1 (why the tool lane published 0 of 33
  videos with `tool_format: true`) outranks any loop v2: a loop can only tune lanes that run.

## 2026-09-26 — channel audit; browser automation declined; v3-B.1 and v3-G.1 locked

- **The audit (Studio screenshot + `state/`).** 3,920 views in 28 days, about 9 in 10 of them
  Shorts. Long-forms get ~4 views each (the 11 in the newest 7-day snapshot got 44 between them),
  10 subscribers (+3), 36 likes. Against the milestones in `docs/STRATEGY.md`: ~120x short on
  Tier-1 watch hours, ~270x on the Shorts-views path, ~12 years to 500 subscribers at this pace.
  The -47% watch time is consistent with the self-views having stopped.
- **The browser-agent approach (`docs/BROWSER_AI_AGENTS_AND_MCP_GUIDE.md`, from Shivam Brain) is
  NOT adopted here.**
  - It saves nothing: the LLM already costs ₹0 on the Gemini free tier (`factverse/llm.py`).
  - It cannot run in an unattended CI job: it needs a human-signed-in visible browser on the
    owner's PC.
  - OpenAI's Terms forbid programmatic extraction of Output, and the account at risk is the
    owner's main Pro account, which Shivam Brain also uses.
  - It breaks on every site redesign.
  - The guide's own P11 says not to extend it to more consumer sites.
  - This repo rejected the same pattern once already (instagrapi → official Graph API).
  - What carries over is the tool, not the target: Playwright + Chromium renders our own frames
    in v3-G.1.
  - Two habits are worth a later hardening row: log which Gemini model answered each call, and
    keep the raw reply when validation fails.
- **v3-B.1 locked: `VIRAL_THRESHOLD` 8 → 10, and blocked-day fallback tool-first (one level).**
  The judge returns the maximum of 8 scores and it cleared 8 on every weekday since 09-01 (22/22
  first attempts were news). The fallbacks were hard-coded to evergreen, so the pivot never ran:
  0 of 64 published videos were tool. The merge waits for one supervised `format=tool` dispatch.
  Spec: `docs/spec/ai-pulse-v3b1.md`.
- **v3-G.1 locked: storyboard Shorts, A/B against today's crop Shorts.** The picture is drawn from
  the Short's own narration (7 templates, a grounding gate, word-timed reveals), rendered natively
  at 1080×1920 by headless Chromium. Shorts come first because they carry the reach, and % viewed
  gives a verdict in ~10 days. Every layout number is traced to an existing constant. Spec:
  `docs/spec/ai-pulse-v3g1.md`.
- **Order: B.1 then G.1, each in its own session** (one phase per session). B.1 is small, and
  every day without it publishes another hype-news video under the ToolDojo name.

## 2026-09-27 — built B.1, H, G.1, G.3a in one session (owner: "implement everything, do not stop")

- **The owner's browser-automation idea was answered with official free APIs.** The goal was a
  multi-AI debate; the lane now uses Gemini + Groq + OpenRouter free tiers. There is no login,
  no account risk, and it runs in CI.
- **The Shorts "power words" prompt was the root cause of the hype titles.** It has been replaced
  and backed by a deterministic screen.
- **A storyboard beat starts on its first element's word**, so the stage is never empty. This was
  found by rendering.

## 2026-10-01 — v3-B.2: the fact-checker reads the tool's verified facts

- **The checker reads exactly what the writer was ordered to use.** After #33 opened the tool lane,
  4 of 4 tool scripts (09-27..09-30) were `FACTCHECK_BLOCKED`. Each was blocked on a star, like
  or download count that `_verified_facts` fetched and the writer was told to use verbatim, while
  `fact_check` read the README only.
  - `gates.fact_sources` puts the facts first, so the `[:12000]` cut cannot drop them.
  - `gates.facts_lines` is the one renderer for both the writer and the checker.
  - Spec: `docs/spec/ai-pulse-v3b2.md`.
- **`verified_facts` is now popped in `_validate_script`**, like `receipts`/`cheat_sheet`/
  `debate`. Once it counts as fact-check support, a model-planted value would license its own
  invented numbers. `packaging_payoff` already had that hole.
- **Merge B.2 before any supervised `format=tool` dispatch (Now #4).** A dispatch without it
  would have been blocked the same way.

## 2026-10-01 — v3-B.3: the blocked-day fallback chain is capped at 3 attempts

- **B.1's "one level only" was not enforced.** `build_script("evergreen")` falls through to news
  when `pick_evergreen_topic` finds no topic, and `run()` re-binds `fmt` to that news, so
  `_fallback_format` re-ran it as evergreen again. On 09-29 and 09-30 the chain was tool blocked,
  then news blocked, then news published. Nothing but the 90-minute CI kill bounded it.
- **The owner picked a cap, not the literal spec.** The literal reading ("a blocked evergreen
  fallback publishes nothing") would have published nothing on 09-29 and 09-30. With
  `MAX_DAY_ATTEMPTS = 3` (the longest chain observed), those days publish as they did, and the
  unbounded tail is gone. Spec: `docs/spec/ai-pulse-v3b3.md`.
- **Voice-cloning TTS projects stay refused** (PHASES Now #3, owner: "keep refusing"). No code
  change.
- **Why `pick_evergreen_topic` returned nothing on 3 days in a row is still unknown.** The CI
  logs answer 403. The used-topics list is full of "how LLMs think" and "agents go rogue"
  variants, so a 0.7 near-duplicate rejection of all 5 proposals is plausible but unproven.

## 2026-10-01 — v3-G.4: 1080p long-form (owner: "Build 1080p now")

- **Only the canvas changes.** `fv.VIDEO_W/H = 1920, 1080` is read by the engine and by the
  bumper and L2 splices. Every generated card keeps its spec-locked 1280×720 layout and is
  scaled, because re-laying them out would change locked numbers (the code card's 22 px) and
  every measured-text surface. Native 1080 cards are a possible G.4b.
- **Two coordinate systems.** ASS captions are in PlayRes units, which libass scales, so they
  stay at 1280×720. The `drawtext` citation chip is in video pixels, so its values scale by 1.5.
  Passing the canvas size to `build_ass`, which the old call did, would have shrunk every
  caption to two thirds.
- **Encoder settings are unchanged.** Measured locally, the render takes 2.6× as long. The first
  CI run is the real number.
- **Music and transitions were not built.** The music mix already exists and needs tracks from
  the owner. Transitions have no spec values.
- **Read from main's state on 2026-10-01:** evergreen's weighted AVD is 2:31 against news at 1:03.
  Evergreen is not trusted yet: 44 views, below the 100 threshold.

## 2026-10-05 — v3-L.3: Radar Live quality pass (owner: `go`)

- **First private YouTube session passed** (L.2 code): health Excellent, 16/16 LLM narrations,
  auto-stop worked. Its one visible defect was 3 silent standbys in the first minute.
- **Pre-roll of 3 segments, not a different LLM source.** The standbys were start-up timing:
  the stream connected with one segment in hand. After pre-roll: 0 standby in two sessions.
- **Driving ChatGPT/Gemini web apps from a browser was declined:**
  - both providers' terms forbid automated use of the chat UI;
  - the Google account is the channel's own account;
  - an unattended stream cannot pass a captcha.
  Same call as v3-H. Narration stays on the Gemini API, with `gemini-3.5-flash-lite` asked
  first, and is longer (100-160 words).
- **Music bed at 0.07**, the long-form constant. Tracks are the owner's YouTube Audio Library
  downloads in `assets/music/radar/`, gitignored. One track per session, by day of the year.
- **The facts row drops chips rather than changing the locked card layout.**
- **Dual stream stays off until a real vertical feed exists (L.4).** Shorts-feed placement
  is YouTube's decision and is not promised.

- **2026-10-05, after the session: the owner set Radar Live to Public** and merged L.3 (PR #38).
  The daily schedule is not installed yet, so nothing streams on its own.

## 2026-10-10 — v3-G.2 not built (A/B verdict)

- `learn.scoreboard()` over main's state: `A/B pairs: 9 · storyboard wins: 1`. The 10th pair
  can raise wins to 2 at most, which is ≤ 5, so the pre-registered rule says stop and rethink.
  Storyboard Shorts 49.7% viewed vs crop 54.1%. Many pairs are 1-20 views: weak evidence, but
  it all points one way.

## 2026-10-10 — v3-B.4: tool-lane supply fix (owner: `go`)

- **The tool lane was starved, not blocked.** 10-07..10-09: 9 of 9 candidates passed the floor,
  the screen and the facts, and none had a fence or install command in the 5,000-char
  grounding, so v3-E containment rejected each. 6 were Product Hunt pages that never could pass.
  (The exact gate is inferred: the CI logs need auth.)
- **Eligibility is a GitHub repo or an HF model**, checked in `build_script` before `[:3]`, so
  "3 tried" means 3 eligible. HF Spaces are excluded (no feed produces them).
- **Fetch 20000, write from 5000.** The writer window is byte-identical; only a first fenced
  block past the cut is appended, and the screen is built after the append.
- **Open:** the first fence is not always a command (OpenDots' is a mermaid diagram). Proposed:
  skip `mermaid` fences. Ranking bias toward Product Hunt (`feed_max` computed before the used
  filter, Atom `updated` read before `published`) is left for a ranking phase.

## 2026-10-10 — v3-G.3: packaging (owner: `go`)

- The viral judge stops rewarding shock/fear/outrage and stops punishing developer tooling; it
  scores the concrete change for people who build with or use AI. `VIRAL_THRESHOLD` unchanged.
- A title with an unsupported number takes the model's own first clean alternate (`titles`)
  before falling back to the strip — 8/78 published titles were stripped leftovers. `titles`
  is model-authored, so it is CARRIED, not popped.
- Fear terms are recorded in the ledger (`title_terms`), never blocking — measurement first.
  The approved list catches 13 of 78 published titles; "hacked", "danger", "risks", "worries",
  "backlash" are not on it.
- CTR/impressions come from the YouTube Reporting API (`channel_reach_basic_a1`), stored raw in
  `analytics.jsonl`; no new state file. Title/thumbnail A/B is out of scope: Studio-only, no API.

## 2026-10-10 — v3-G.4b: production basics (owner: `go`)

- Committed music must be CC0, because the repo is public and the Shorts carrying the bed are
  re-uploaded as Reels. The Audio Library tracks stay local (radar only, gitignored). No audio
  was committed; the owner adds tracks with a SOURCES.txt row recording measured LUFS.
- The bed has its own folder, `assets/music/bed/`, because `assets/music/` is also where
  `branding._audio` looks for the intro/outro stings.
- `normalize=0` is a bug fix, not tuning: it restores the voice level the mix always meant.
- Dissolves (0.5 s fade) END on the boundary, so every scene and every leading stat card starts
  on its own first frame. The sting and L2 boundaries stay hard cuts.
- The outro line is "for AI you can use" (the channel `tagline`), replacing "for daily AI news".

## 2026-10-10 — gemini-fallback cleanup (owner: `go`)

- `gemini-2.0-flash` removed from `_FALLBACK_MODELS` (shut down 2026-06-01 per Google's
  deprecations page). 3.5 flash-lite/flash stay at the end of the chain.
- **HELD candidates are re-rolled by the retry cron** (no `mark_failed` on HELD). Left as is:
  10-05's hold was followed by a clean publish of the same tool.

## 2026-11-01 — Radar Live + channel growth review (owner: `go for all`)

- The owner delegated the review's open choices ("whatever you think will be best"). Review
  table: `docs/debate/2026-11-01-radar-live-growth-review/RESULT.md`. Built so far: points 3, 4,
  5, 7, 8, 14 (L.6) and 16 (B.5). Points 9-12 are L.7, 1 and 13 are L.8, 6 is L.9.
- The session that built L.6 and B.5 ended before committing; a second session on the same
  day committed its work unchanged as `wip:` commits, then verified, fixed and documented it.

## 2026-11-01 — v3-B.5: daily lane mix + no-loop recordings

- News is no longer a daily contender; a hot story may replace one slot per ISO week. Judged
  from the ledger's `format`, never from a log line (the 09-29 "evergreen" fallback published news).
- A recording never loops: it is recut after the timings exist, stretched at most 1.35×, then
  held. A held frame was chosen over a loop; the cost (≈ 69% still frame on a short README) is
  recorded as a known limit, not tuned away.
- Evergreen repeats are screened by SUBJECT, not wording: the re-word check (0.7) missed all 8
  LLM/hardware repeats because their words differed.

## 2026-11-01 — v3-L.6: Radar Live viewer + inventory

- Labels and the subscribe line use the review's exact words. The built code had "NEW / BACK ON
  THE RADAR" and a shorter subscribe line; both were corrected to the agreed text.
- The verbatim subscribe line does not fit the 900 px centre slot at a readable size (it shrank
  to 18 px and ran under "SOURCE DELAYED" — rendered and seen). For its 5 s it takes the as-of
  slot too and spans the bar at 28 px. Hiding the as-of text for 5 s every 15 min was preferred
  over shortening agreed wording.
- `UPDATED` is not built: nothing in the radar's data can verify a change, and the review gives
  no threshold.

## 2026-11-04 — Channel growth review, 4 rounds (owner: `go for all`)

- Review table: `docs/debate/2026-11-04-tooldojo-channel-growth/RESULT.md`. It stays local, like
  every review folder: it holds Studio analytics and this repo is public.
  - Claude played the owner inside the rounds. The owner then answered the 18-row table with
    "go for all … do not stop until everything is done".
  - Programme spec: `docs/spec/ai-pulse-v3-growth.md`.
- **Row 1 diagnosis:** ToolDojo wins the click for exact-tool searches: 82% of long-form views in
  the 28 days to 2026-11-03 came from search. But no tool video ever showed the tool working.
  - The lane recorded a README page, and the command came last.
  - Retention on every tool video fell from 95% to 55-60% by 0:07.
  - gpu-unlock's "Get The Commands" chapter started at 4:42, with 12% of viewers left.
- **Row 2 bottleneck order:** proof → Shorts opening → memory → lane allocation → no reason to
  return → originality risk.
- **Row 18 data corrections:**
  - Studio's country watch-time rows exceed the channel total (US 155.2M ms + IN 202.5M ms >
    275.2M ms), so geography watch time is not used.
  - Long-form views across 2026-08-24/27 are not comparable: Studio flags a counting change
    ending 08-27. learn's long-form comparison now starts 2026-08-28; the 08-24 self-view
    cutoff is unchanged.
  - The storyboard/crop split was observational, not an A/B test.
- **North star:** on-demand long-form watch time per rolling 28 days, from **12.11 h** (Oct 7 -
  Nov 3) to 100× = 1,211 h.
  - Ladder: 2× by day 30, 5× by day 60, 10× by day 90. Day 0 = the first Pilot A publication.
  - Live and archived-live watch time are counted separately.
- **Evidence beats coverage.** A tool day with no admissible evidence falls back to another lane.
  On 2026-11-04 only 3 of 27 trending candidates had admissible evidence, so most tool days will
  fall back until supply grows. This is the agreed rule, not a defect.
- **Source (b), running candidate code, is not built.** Its containment gates (a gVisor-class
  sandbox, zero network, 2 CPU / 2 GiB / 120 s) cannot be met on GitHub runners or on a Windows
  Home PC. They are written in `ai-pulse-v3p1.md` as a later phase.
- **X is pay-per-use.** docs.x.com, checked 2026-11-04: $0.015 per post, $0.20 per post with a
  URL, and no free tier. `twitter` now defaults to false. Paying is the owner's decision.
- **Delegated values:** every value the rounds did not fix is listed in its phase spec as
  "delegated - default chosen: X, because Y". Counts: P.1 26, P.2 32, S.1 21, M.1 20. K.1's are
  the task families, "comparable" = identical fixed input, and 30 days to outdated. Owner
  confirmation pending.
- **On a day both pilots run, Pilot A owns the long-form row's `experiment` / `pair_id` / `arm` /
  `slot`.** Pilot B's slot lives in `state/pilot_b.json` and on each Short row.

## 2026-11-04 — Live-stream concept round (3 rounds, ChatGPT proposed freely)

- Folder: `docs/debate/2026-11-04-tooldojo-live-stream-ideas/RESULT.md` (local only). ChatGPT was
  told nothing about automation or Radar.
- Its bet, and Claude's: **ToolDojo Live Trials**.
  - One named tool, 12 min, fixed inputs, deterministic checks, a count scorecard.
  - Narration prepared in 4 branches, with the line "Prepared narration • Tool execution and
    scores live".
  - Saturday 18:45-18:57 UTC, vertical.
  - A 14-day test of 2 episodes, measured against an archive AVD of 1:02.
- **The integrator changed one thing.** The round wanted local CPU execution first. T.1 instead
  tests the tool's HOSTED demo through the P.1 engine, so no candidate code ever runs on the
  owner's PC. Running it locally would need the source-(b) containment the growth contract
  requires. Owner to confirm.
- **The owner supplied a dedicated PC for live work** (i3 5th gen, 8 GB, ~256 GB). Its
  requirements:
  - starts itself after a power cut, with zero manual steps;
  - nothing blocks;
  - the lowest possible load;
  - no AI assistant on the box;
  - never shows a window while the owner uses it;
  - setup is a ZIP, a few commands and the credentials once.

  This is phase v3-N.1.

## 2026-11-04 — v3-N.1: the node runtime

- **Account model:** a hidden local standard user `tooldojo`, not SYSTEM and not S4U.
  - Its random password is generated by the installer and never shown.
  - The startup task uses Password logon, so it runs in session 0 and can never show a window.
  - Not SYSTEM: Chromium renders third-party README text, so it must not run with system
    rights.
  - Not S4U: Chromium needs DPAPI keys, which S4U lacks.
- **Every child process** is CREATE_NO_WINDOW + SW_HIDE + BelowNormal, enforced on the whole
  tree by a Job Object. DETACHED_PROCESS is deliberately not used: it flashes console windows.
- **Hardware verdict:** the i3-5005U class scores 2,009 on PassMark. 720p30 x264 is expected;
  1080p30 is not safe.
  - Quick Sync on the HD 5500 most likely fails with current libvpl ffmpeg builds (MFX -9).
  - The node measures itself at install, and that measurement decides.
  - Upgrade, only if 1080p is wanted: a refurbished i5-8500T mini PC (M720q/M920q,
    PassMark 7,729), about ₹20-31k.
- **The measured stream profile lives in `data\node.local.json`**, never in a tracked file.
  Otherwise the next self-update would overwrite one machine's measurement with another's.
- **Before the node streams, the laptop's radar schedule must be removed**, so two PCs never
  stream to one key.

## 2026-11-05 — v3-T.1: verified, merged, still time left open

- **T.1 is merged into `v3-growth-1104` switched off** (`trials_live: false`, node row disabled).
  It was verified by a real 720 s episode to a local RTMP listener. It has not streamed to YouTube
  or run on the node.
- **The still time is a proposal, not a fix made in this phase.** Voice is 25% of the show, and
  401 of 720 s are stretches of 15 s+ where nothing changes. Fixing it needs new values, so it is
  row v3-T.1b, awaiting the owner's word. The locked 12-minute grid was not touched.
- **Rendering draws only the moments the page can change.** Radar's per-second frames exist for
  its moving clock; here they cost the time that put a hold card at 1:30.
- **`repeat_choice` stays on R3's wording** (first PARTIAL/FAIL, else the control). A timed-out
  test is not repeated unless the owner says otherwise.

## 2026-11-12 — v3-R: the recovery cohort (owner: "Go for all")

- **Why.** The 11-04 plan never reached a viewer: in its first week the evidence rule skipped
  7/7 tool videos and the native-Short label gate skipped 6/6 days, so filler was published.
  Every new rule could only block, and none was measured against a week of real candidates.
  Fresh Studio data: non-tool long-forms get a median of 2-7 views, the Shorts feed collapsed on
  2026-10-25 at ~13% stayed-to-watch, 18 returning viewers in 28 days, and no comment was ever
  answered. Diagnosis and the D1-D14 table were agreed with ChatGPT Pro in 2 rounds and locked by
  the owner (docs/spec/ai-pulse-v3r.md).
- **Only truth, rights and usable-render failures may block publishing.** Style rules warn after
  one repair (D8). A day with no qualified candidate publishes nothing rather than filler (D7).
- **No candidate is skipped for lack of a demo.** The documentation route labels the video
  "From the docs — not tested by ToolDojo" from 0:00 and forbids testing claims in the
  narration (D4). The P.1 labels stay unchanged outside the cohort, so Live Trials and the K.1
  site keep the contract they were built on.
- **The cohort waits for its start date.** Scheduled runs before 2026-11-16 publish nothing, so
  the six measured uploads all fall inside the 14-day window.
- **A latent P.1 hole is closed.** A non-pilot tool video with `evidence_engine` on took the
  clean-copy branch and never came back for its thumbnail and Shorts. No tool video was
  published after that merge, so it never showed; the first cohort video would have exposed it.
- **Not done here (R.3/R.4):** the reply module, the title gate, the visual rules, the reserve,
  and the measurement. The comment reply and the gpu-unlock retitle were left to the owner: the
  permission classifier refused the browser automation that would have posted them.

## 2026-11-12 — v3-R.3 / R.4 built; one claim corrected

- **Correction to the R.2 entry above.** "A latent P.1 hole is closed" was wrong. `_render_longform`
  has two separate `if arm:` chains; main already made the thumbnail and Shorts for every non-pilot
  render. The dead clause was removed. An independent review caught the error, and a CLAUDE.md trap
  now records the two chains.
- **The cohort skips `critique_pass`.** Its generic rules rewrote the answer thumbnail into a star
  count and scene 1 into a "what you can do" hook. The length passes still run, and the cohort
  packaging is restored after them. The query-map retitle is off in the cohort for the same reason.
- **D1 is checked against the publish day** (`scheduling.long_slot`), not the run day. A late Monday
  retry would otherwise have published on Tuesday.
- **D9 readable footage is built from stills.** Playwright's video ignores the device scale and its
  screenshots honour it, so a 640x360 viewport at scale 3 gives 1920x1080 stills with 48 px text.
  Within the cohort there is no fallback to the desktop scroll or to stock; such a day publishes
  nothing (`VISUALS_BLOCKED`), per D8 (readable evidence is render integrity).
- **The docs route blocks first-person testing claims only.** The hosted-demo over-claim pattern
  matched attributed sentences ("the model card says it works offline"), which is exactly the
  wording the docs brief asks for. It would have burned queue item 3 for good.
- **Replies are posted as the channel, so they are screened.** The model must answer
  `question: true` and `on_topic: true` literally (not "false" strings). Links, bare domains,
  handles and contact or money bait are refused, because a viewer comment can carry instructions.
- **Not built: the D7 reserve.** CI keeps no rendered video between runs. A reserve would mean
  private uploads on the channel, and that is an owner decision.
- **A2 stays manual.** The API route to retitle the gpu-unlock video was refused by the permission
  classifier, like the browser route before it. The verified text is in docs/HANDOFF.md, and the
  README lists RTX 20 as supported too ("Experimental").

## 2026-11-26 — Radar Live: a dead headless page fails a segment, not the session
- **What happened.** The owner asked for Radar Live until 02:00 IST. The stream was off from
  19:08 to 21:32 IST: a power cut, then a first session that died on its standby render
  (`Page.screenshot: Unable to capture screenshot`) and cost the runner's 15-minute wait.
  Four sessions ended on a page error that day, each one a new broadcast.
- **Decision.** `Producer._render` catches a render raise, closes the page and lets the next
  segment launch a new one. The failed segment counts toward `MAX_FAILURES`, which is what
  spec v3l2 row 21a already said ("voice or render"). The standby render gets the same count.
  No new number.
- **Likely cause, not fixed.** Commit charge was 26.0 of 27.6 GB with a 12 GB fixed page
  file. Closing owner apps or raising the page file is an owner decision.
- **Runtime only.** `temp/live/keepalive_1126.ps1` restarts the runner and the GO LIVE watcher
  when mains power is on and either is gone. It is dated and gitignored, like the runner.

## 2026-12-05 — growth C8: Shorts cut from long videos; Groq first for live narration
- **ToolDojo Shorts upload through a push-triggered workflow** (`c8_shorts_upload.yml` on branch
  `growth-c8-shorts`), because the OAuth token exists only in Actions secrets. The branch carries
  MP4s and must never be merged into main.
- **A late push shifts the whole plan by whole days**, never one slot, so the 2-3 h stagger and
  the order survive and no two Shorts share a time.
- **A Short is cut from the long's own narration and picture** (no new script, no new claims);
  Whisper's words are corrected by hand before they are burned, and a cut that carries a
  contradiction or a picture that does not match the words is held, not shipped.
- **Radar narration: Groq pool first, Gemini fallback**, with the same prompt and gate so segment
  length and timing are unchanged. Not activated: no Groq key on this PC.

## 2026-12-05 — growth A2: monetization strategy
- **Fan funding (500 subs + 3,000 h) is the first target**: from 1 Feb 2027 new ads applicants need
  8,000 h or 20M Shorts views (YouTube blog, 10 Aug 2026); fan-funding thresholds are unchanged.
- **`tool_first` instead of suspending lanes**: the tool lane is the only one with demand (median 88
  views vs 4-8), but the owner ordered daily posting on 30 Nov, so other lanes run only on days with
  no tool candidate. A demand screen ranks candidates; it never blocks a day (D8).
- **A verbatim-quote check is not a fact check**: the Silk Road sleep pilot passed quote matching
  and a checker, and an independent read still found 8 high errors. Sleep editions need a full read
  against sources and a second source before any upload.
- **GPU benchmarks only in an owner-approved hour**: the card is shared with the owner's services;
  `benchmark_8gb.py` refuses below the needed free VRAM or 4 GB free commit.
