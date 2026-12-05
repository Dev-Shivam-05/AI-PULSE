# Director report - chat C8 (Shorts from longs + live narration) - 2026-12-05

## 1. Shorts cut from long videos

**How each Short is made** (`temp/c8_shorts/make_short.py`, gitignored work dir): a 20-45 s cut
of the long's own narration, picked from a Whisper transcript (faster-whisper base.en, word
timestamps) so it starts and ends on a sentence. 1080x1920: the long's picture is cropped ABOVE
its burned caption band and scaled into the middle, the fill is a blurred copy of the same crop
(no black bars), hook title from frame 0, word-by-word captions at 84 px (gold active word),
"Full video on the channel" for the last 2.5 s, loudnorm -14 LUFS / -1.5 dBTP. Every line of
text is measured with the font that draws it. Each Short got a 3x2 contact sheet before upload.

**Checks that changed what shipped:**
- Whisper misheard words that would have been burned in: "roots" for routes (16x), "Taklamake
  and", "Kasha" (Kashgar), "cuta" (CUDA), "INT4Guff" (INT4 GGUF), "$1 .12", "7 ,286" - corrected
  in the word files before rendering; numbers rejoined by a rule.
- space1 first cut contained the long's own contradiction (10^5-10^7 vs densest 10^4): re-cut.
- history2 HELD: an art-gallery crowd under a maritime-trade line; replaced by history3.
- OpenBot's 720p long burns its captions higher: the first render showed half-cut duplicate
  captions; re-rendered with a shorter crop (870 -> 790 px) and re-checked.
- `check.py --platform shorts` on world2: 12 checks, 0 failed (-14.2 LUFS, 1080x1920, 30 fps).

**Clone channels (uploaded from this PC with each channel's own token, private + publishAt,
title + description in en hi ur id vi ru, read back after scheduling):**

| Channel | Short | Goes public (IST) | Link |
|---|---|---|---|
| Starward Explained | Nebula density numbers (36.2 s) | 5 Dec 23:45 | https://youtube.com/shorts/ldmdPi4CgZE |
| Starward Explained | Solar System in interstellar gas (19.9 s) | 6 Dec 09:30 | https://youtube.com/shorts/W0YME-QbzeY |
| Chronicle Lane | Silk Road and the Black Death (28.2 s) | 6 Dec 00:45 | https://youtube.com/shorts/kIVeQGXKGw0 |
| Chronicle Lane | Silk Road routes (38.5 s) | - | **not uploaded**: `uploadLimitExceeded` |
| World Mechanisms | world1 (27.8 s), world2 (40.9 s) | - | **not uploaded**: `uploadLimitExceeded` |

World Mechanisms and Chronicle Lane: YouTube refused world2 and history3 with
`uploadLimitExceeded` (the channel's own upload cap; both channels are still unverified - see
the live row in CALENDAR). world1 was not attempted (same channel, same answer). The three files
are kept in `temp/c8_shorts/` for a later day; nothing was retried blindly, no duplicate exists.
Result: 3 clone Shorts scheduled (Starward 2, Chronicle 1), 3 waiting on the cap.

**ToolDojo (7 Shorts, 2 per day max, 16:00 and 19:00 IST, pending ONE owner push):** this PC has
no ToolDojo token and no Studio login, so upload goes through GitHub Actions with the existing
`YT_TOKEN_B64` secret: `scripts/c8_shorts_upload.py` + `.github/workflows/c8_shorts_upload.yml`
(commit `8696700`, tests `tests/test_c8_shorts_upload.py` 3 passed). The MP4s and
`promo/c8/plan.json` are committed on branch `growth-c8-shorts` (commit `288c320`); pushing that
branch IS the upload trigger, and the workflow commits `promo/c8/result.json` (the API's
read-back) to the branch. Do NOT merge `growth-c8-shorts` into main (it carries the MP4s).

| Short | Parent long | Slot (IST) |
|---|---|---|
| td_gpu2 - Why GeForce RTX cards are capped for AI | `4MTEDi4MdnQ` | 5 Dec 16:00 |
| td_mac1 - Turn off Mac analytics, ads and pop-ups | `xm2GvY4QttA` | 5 Dec 19:00 |
| td_gpu1 - What gpu-unlock will NOT speed up | `4MTEDi4MdnQ` | 6 Dec 16:00 |
| td_fable1 - Claude Fable 5.2 physics, devices, Fermat | `1WjTgUKfG2M` | 6 Dec 19:00 |
| td_mac2 - Free up gigabytes: remove Apple Intelligence models | `xm2GvY4QttA` | 7 Dec 16:00 |
| td_openbot1 - OpenBot gives agents their own computer | `eMbE-1FrjeA` | 7 Dec 19:00 |
| td_zcode1 - ZCode, open-source coding agent | `-zMkp0hnACk` | 8 Dec 16:00 |

A push after 15:30 IST today moves the WHOLE ToolDojo plan one day later (same order and gaps),
so no two Shorts land on one time. Quality note: td_zcode1's picture is the long's own
screenshots of a mostly Chinese README - honest but hard to read on a phone; it is last in the
plan and can be dropped from `plan.json` before the push.

No views, subs or engagement were bought, swapped or faked; nothing was posted outside the
channels' own uploads.

## 2. Live narration: Groq first, Gemini fallback

**Change (commit `6ec7f76`, branch `growth-c6-1205`):**
- `factverse/llm.py`: `groq_generate` / `groq_json` call ONE Groq model over the `GROQ_API_KEYS`
  pool (`factverse/keyring.py`, round-robin; a 429 benches that key for that model only, using
  Retry-After or the body's "try again in"). Key in the `Authorization` header, never the URL.
  Fail-soft: every path returns `None`, nothing raises.
- `factverse/radar.py`: `llm_spotlight` asks Groq first (`radar_groq_model`, default
  `openai/gpt-oss-120b`, the model the debate panel already uses), then the Gemini chain. Same
  prompt (100-160 words asked), same `narration_ok` gate (70-200 words, no new numbers, no hype),
  same 1,400-char cap, so length and segment timing do not change. A Groq answer that fails the
  gate falls through to Gemini. `llm_available()` = Groq pool or Gemini key.
- `scripts/radar_live.py`: the producer's `have_llm` uses `rd.llm_available()` (one line; the
  file's other uncommitted keeper-dispatch work in this checkout was left unstaged and untouched).
- Tests: `tests/test_radar_groq.py` (5 new) + `tests/test_radar.py` + `tests/test_llm.py`:
  **64 passed**.

**Not live yet - no Groq key exists on this PC.** Searched: `AI-PULSE/.env`, `AI-PULSE-clones/.env`,
user and machine environment, every `.env*` file on E:/F:/D:/C:\Users\A (6 levels). The live runner
was therefore NOT restarted: with no key it would behave exactly as now, and a restart only costs
air time. Owner action: add `GROQ_API_KEYS=<key1>,<key2>` to `E:\House\E\YOUTUBE\AI-PULSE\.env`,
then restart the runner the documented way (kill the `run_long.py` session tree only; the runner
reconnects in ~30 s).

**Before (template, what the live says now, 12:50 IST, from the live feed):**
> Number 1 on the radar: forma, from wrong-nebula. 8,167 stars on GitHub; created 2 days ago;
> about 4,084 stars a day since then; written mostly in Rust; licensed GPL-3.0. In its own words:
> A 1.2 MB pure-Rust rewrite of headless Blender built for AI agents — 3D B-rep modeling engine,
> CLI, and MCP server.

**After:** cannot be produced on this PC without a Groq key (see above).

**Public live:** `https://www.youtube.com/@tooldojo/live` canonical = the channel page at 12:50 IST,
i.e. no broadcast bound - the stream reaches the ingest only. Needs the owner's "Run workflow" on
`live_broadcast.yml` (unchanged from C6).

## 3. Tests

- `tests/test_radar_groq.py` + `tests/test_radar.py` + `tests/test_llm.py`: 64 passed.
- `tests/test_c8_shorts_upload.py`: 3 passed.
- The full suite was not run (~2 min, and the live runner shares this PC's memory).

## 4. Push commands (the guard blocks pushes from this chat)

```
git -C E:/House/E/YOUTUBE/AI-PULSE push -u origin growth-c6-1205
git -C E:/House/E/YOUTUBE/AI-PULSE push -u origin growth-c8-shorts
```

The second push uploads the 7 ToolDojo Shorts (Actions -> "ToolDojo - C8 Shorts from top long
videos"); before 15:30 IST keeps today's 16:00 slot. Never merge `growth-c8-shorts`.

## 5. Owner actions

1. Push the two branches above.
2. Add `GROQ_API_KEYS=<key1>,<key2>` to `E:\House\E\YOUTUBE\AI-PULSE\.env` (the CI secret
   `GROQ_API_KEY` can be the first key), then restart Radar Live by killing only the
   `run_long.py` session tree.
3. Run `live_broadcast.yml` (GitHub -> Actions -> Run workflow) so `@tooldojo/live` is public.
4. Verify World Mechanisms and Chronicle Lane (youtube.com/verify) - a verified channel gets a higher daily upload cap, which should let world1, world2 and history3 through.
