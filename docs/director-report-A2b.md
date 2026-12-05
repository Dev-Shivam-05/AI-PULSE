# Director report A2b - Silk Road sleep edition v2 - night of 2026-12-05/06

Branch `growth-a2-1206` (worktree `E:/House/E/YOUTUBE/AI-PULSE-a2`). Not pushed. No browser, no Google page.

## Answer
- **The video is upload-ready. It is NOT uploaded.** Chronicle Lane's API status is
  `longUploadsStatus = "eligible"`. The channel has not been verified by phone, so YouTube rejects
  any video over 15 minutes for length. The uploader checks this before it sends anything, so no
  upload slot was used. One owner step unblocks it (below).
- **File:** `C:\a2work\silk_road\silk_road_sleep_v2.mp4`. Thumbnail: `C:\a2work\silk_road\thumb.jpg`.
  Description: `C:\a2work\silk_road\description.txt`.
- **Incident (my fault):** at 00:00 IST my first Kokoro GPU run used up the PC's commit
  memory, and the 328-minute live session crashed (WinError 1455).
  - The runner restarted the encoder at 00:08.
  - At 00:57 `@tooldojo/live` was still not public. Going public again needs the Actions
    keeper's cron, because this PC has no GitHub sign-in.
  - Fixed: `sleep_kokoro.py` now stops if free commit drops below 3 GB. Its footprint was
    measured at 4.0 GB, and free commit stayed at 5.2 GB or more.

## What changed (commits on growth-a2-1206)
| Commit | What |
|---|---|
| 813524a | v2 pipeline: Kokoro GPU voice, two-source description, contact sheet, thumbnail, guarded private uploader (`growth/sleep_upload.py`) |
| 3199de8 | Chapter 3 renamed "Around the Taklamakan" (the routes went around the desert). Chapter 7 renamed "Monks and Scriptures on the Silk Road" (it never mentioned paper). |
| 61e46ed | Voice pace: af_heart at 0.72, with 1.0 s pauses between sentences and 1.6 s between paragraphs (about 115 wpm) |
| 660b202 | Script v2 and the per-claim evidence: `growth/sleep/silk_road_v2/` |
| 9567acd | Kokoro memory guard |
| bc6e99a | Description cut from 6,553 to 4,523 bytes (YouTube's cap is 5,000) |

## Script (two sources)
- I ran 9 independent chapter audits (one agent per chapter). Each checked every claim against the Wikipedia
  article plus at least one non-Wikipedia source: Britannica, UNESCO, Encyclopaedia Iranica,
  Univ. of Washington, Gale encyclopedias, National Geographic, and the Shaanxi government.
- **255 claims checked: 75 kept, 124 corrected, 56 cut.** The script went from 8,482 to 6,855 words.
- The 13 medium errors were not listed one by one in AUDIT.md. They were caught by this full re-audit,
  together with errors copied from Wikipedia itself (for example the "Little Dipper").
- I read all 9 chapters myself and cut one dangling sentence (Bodhidharma).
- **One gap:** chapter 7's description line names one second source, not two.

## Licence
- **Voice:** Kokoro-82M, model and voices (af_heart) under Apache-2.0. It ran locally on the GPU.
  Edge-TTS is dropped.
- **Images:** 80 Wikimedia Commons stills.
  - CC BY and BY-SA files are credited by author, licence and file id.
  - Public-domain and CC0 files are listed by id only.
  - I removed 4 off-topic stills: an 1890s Amur River military caravan (3 images) and a modern festival photo.
- **Background sound:** generated brown noise. No music.
- **Disclosure:**
  - The description says the narration is an AI voice and that the script was AI-drafted and then checked.
  - The upload sets `containsSyntheticMedia: true`, as you asked. The repo's own engine keeps this flag OFF for
    its daily videos; this edition uses its own uploader.

## Checks (all on the final file)
| Check | Result |
|---|---|
| Duration | 60.29 min (target 55-75) |
| Loudness | -19.1 LUFS integrated |
| Silence longer than 6 s | 0 |
| Black longer than 2 s | 5, all at chapter starts, 6 s each: the dark title cards |
| Contact sheet | `C:\a2work\silk_road\qa_v2\contact_sheet.jpg` (title card + 1 frame per chapter): text readable, every image on topic |
| Thumbnail | 1280x720, "SILK ROAD for Sleep" readable at 160x90 (`qa_v2\thumb_160.png`) |
| Tests | `tests/test_a2_sleep_edition.py`: 14 passed |
| Not done | Whisper intelligibility check (this Python's faster-whisper fails on a library mismatch). No human listen yet. |

## Owner step (paste-ready, about 5 minutes)
1. Sign in to Chronicle Lane's Google account. Open https://www.youtube.com/verify and verify by phone.
   Without this, YouTube rejects any video longer than 15 minutes.
2. Upload it as PRIVATE: tell Claude "upload sleep", or run:
   `C:\Users\A\AppData\Local\Programs\Python\Python312\python.exe E:/House/E/YOUTUBE/AI-PULSE-a2/growth/sleep_upload.py --clones E:/House/E/YOUTUBE/AI-PULSE-clones --plan E:/House/E/YOUTUBE/AI-PULSE-a2/growth/sleep/silk_road.json --work C:/a2work/silk_road`
   The video id and Studio link are written to `C:\a2work\silk_road\upload.json`.
3. Listen to 2 minutes at 3 places: 0:00, 23:29 (Sogdians) and 44:56 (Byzantium). Then set it to Public in Studio.

## Left
- **Video id:** none yet. It is blocked by step 1.
- **Uploads on a new channel:** the channel refused a third upload on 12-05. If the upload answers
  `uploadLimitExceeded`, run step 2 again the next day.
- **Live:** read `@tooldojo/live` in the morning. If it is still not public, the keeper's cron or a GitHub sign-in on this PC is needed (existing task 5 in A2).
