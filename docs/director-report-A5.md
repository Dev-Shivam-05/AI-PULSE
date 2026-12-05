# Director report A5 - next week's long videos, one per clone channel (Wed 16 Dec)

> **Open issue found by A6:** the Great Wall long `V4c7GA1M224` shows a modern replica under the Ming
> narration. Decide before Wed 16 Dec 15:00 UTC. See section A6 at the end.

Status: DONE 6 Dec 05:10 IST. Three new long videos made with A3's pipeline, each uploaded
PRIVATE with `publishAt` on Wed 16 Dec, read back from the API with the channel's own token, and
written to the clone release log. No `uploadLimitExceeded`, no token error, no browser login,
nothing public now, no push.

## The three videos

| Channel | Title | Video id | Publishes UTC / IST | Length | Loudness | ASR min | Contact sheet |
|---|---|---|---|---|---|---|---|
| Starward Explained | How Did the Moon Form? The Giant Impact and Its Open Questions | 4SVQNtHknDE | Wed 16 Dec 14:00 / 19:30 | 10:36 | -15.3 LUFS, -0.3 dBTP | 0.973 | `E:\a3work\moon_form\qa\contact_sheet.jpg` |
| Chronicle Lane | How Was the Great Wall of China Built? Earth, Reeds, Brick | V4c7GA1M224 | Wed 16 Dec 15:00 / 20:30 | 11:22 | -15.0 LUFS, -0.4 dBTP | 0.967 | `E:\a3work\great_wall_built\qa\contact_sheet.jpg` |
| World Mechanisms | How Does Water Get to Your House? From River to Tap | 5V_6gpdxahw | Wed 16 Dec 16:00 / 21:30 | 9:30 | -15.1 LUFS, -0.4 dBTP | 0.967 | `E:\a3work\water_to_house\qa\contact_sheet.jpg` |

Read back 05:10 IST (`E:\a3work\a5_readback.json`): all three `private` with the publishAt above.
All three are `processed` (Great Wall re-checked at 05:13 IST).
Thumbnails are beside each video (`E:\a3work\<slug>\thumb.jpg`). The API refused them with 403
again: each channel must be phone-verified first, the same as in A3.

Topic choice: Starward's plan put the Moon on Sun 13 Dec, but A4's Jupiter fix took that slot, so
the Moon was still unmade and went first. "How Do Stars Form and Die?" moves to the next free slot.
Chronicle Lane got the Great Wall and World Mechanisms got water supply, both the plan's next rows.
`docs/strategy/CLONES-TOPIC-PLAN-A3.md` is updated.

## How each one was checked (same bar as A3)

| | Moon | Great Wall | Water |
|---|---|---|---|
| Words / chapters | 1,445 / 6 | 1,506 / 6 | 1,434 / 6 |
| Two-source claims (cut for one source) | 82 (13) | 81 (22) | 84 (17) |
| Independent verifier | 0 high, 4 medium, 6 low | 0 high, 5 medium, 6 low | 0 high, 2 medium, 7 low |
| Worst issue fixed | "formed in just hours" rested on NASA Ames alone; now "almost immediately", backed by Durham and the ApJL paper | earliest walls put in the Warring States period; they belong to the Spring and Autumn period | "whatever its source, our drop heads for the treatment plant", but most NYC water is not filtered |
| Fixes made after the sheet | none needed | 3 stills moved (Nanjing, Shouchang Bridge and Shanhaiguan sentences), chapters 4 and 5 re-rendered | chapter 5 ran fewer stills than listed (a water tower sat under the NYC tunnel line); chapters 2-5 re-rendered |

All verifier fixes were applied. Each verifier's source URL is now written into the claim, so it is
listed in the description. Each description has chapters, sources, Commons credits and the AI-voice
disclosure, and comes in under 4,900 bytes.

Pictures: every Commons file title was read. Rejected: Phobos, Io's interior and the Crab Nebula
(Moon); sewage and wastewater plants, irrigation pumps, a lookout tower and a dam spillway (Water);
French, Moroccan and US houses, a plantation and a 1688 garrison map (Great Wall). One choice to
know about: the Great Wall's rammed-earth sentences show a modern rammed-earth build in northern
Vietnam and a French pisé wall. They illustrate the method and do not claim to show the wall.

## Changes to the pipeline (on growth-a3-1206)

1. **Caption box** (the Director's review of A4's sheets). Captions now sit in a dark box that is
   about 75 percent opaque (ASS BorderStyle 3). I tested it on a white still first, then read it on
   all three sheets. It reads clearly on the light frames: the water main shots, the white sample
   container and the Ming brick. Test: `test_captions_sit_in_a_dark_box`.
2. **Respelling for the voice only.** Whisper heard Kokoro say "kin" for Qin and "kai" for Qi. A new
   plan key `say` respells words only in the text Kokoro reads (Qin -> Chin, Qi -> Chee,
   Xiongnu -> Shyong-noo), so the captions keep the written word. A new key `revoice` re-voices only
   the chapters you name. After the re-voice, chapter 1's ASR went from 0.988 to 0.996, with no Qin
   or Qi errors left. Test: `test_voice_respelling_is_whole_word_and_leaves_other_words`.
3. Tests: `tests/test_a3_explainer_guard.py` and `tests/test_a3_explainer_upload.py` pass (12 tests).
   The full suite was not run.

Commits: `ef6f527` caption box, `9827212` Moon, `4ba5741` Water, `f60f5be` respelling, then this
report, the Great Wall evidence and the plan update.

## Safety

- Memory was checked before every Kokoro or ffmpeg job: free commit stayed at 12.7-14.9 GB, and
  the built-in gate (start at >= 5 GB, stop below 3 GB, BelowNormal) was always on. Only one heavy
  job ran at a time. The research and fact-check agents ran in parallel, but they only read the web.
- C: stayed at 16.9 GB free and every file went to `E:\a3work`. The live encoder, its runner and
  the clone `nightly.py` runner were not touched.
- Uploads today (Pacific day): one more long on each clone, with no refusal.

## Owner steps (each under 2 minutes)

1. **Push the branch** (the guard hook blocks pushes from this session):
   `git -C E:/House/E/YOUTUBE/AI-PULSE-a3 push -u origin growth-a3-1206`
   then open a PR into main in the GitHub UI.
2. **Thumbnails**: as in A3, phone-verify each clone channel at `https://www.youtube.com/verify`.
   Then the three new `thumb.jpg` files (`moon_form`, `great_wall_built`, `water_to_house`) can be
   set with the same tokens, alongside the 12 from A3/A4.

## What is left

- No Shorts were cut from these three long videos. A4's tooling (`growth/a4_shorts/`) can make one
  each. A good day is Thu 17 Dec, the day after each long, at A4's 04:00 / 04:30 / 05:00 UTC slots.
- Intermediates were kept (`video\*.mp4`, `canvas\`, plus `old\` folders holding the replaced
  chapter clips). They total 3.7 GB for the three slugs. The A4 owner step's delete line covers the
  same folders. Add `'moon_form','great_wall_built','water_to_house'` to its list.
- A scratch folder from the Moon writer, `C:\Users\A\AppData\Local\Temp\moonsrc`, holds downloaded
  pages and is safe to delete. Its delete was blocked by permissions.
- Starward's next topic is "How Do Stars Form and Die?". Week 3 rows (Sun 20 Dec) are next for all
  three channels.

## A6 - one Short from each 16 Dec long (6 Dec, 05:22 IST)

Status: all three Shorts built and QA'd. **Two are scheduled; Chronicle Lane refused with
`uploadLimitExceeded`**, so its Short is kept on disk. No token error, no browser login, nothing public.

| Channel | Short id | Publishes Thu 17 Dec (UTC / IST) | Length | Loudness / true peak | Title |
|---|---|---|---|---|---|
| Starward Explained | `t39osJUuW2I` | 04:00 / 09:30 | 36.8 s | -14.8 LUFS / -1.3 dBTP | Did Earth's Day Once Last Only 5 Hours? The Moon Is Still Drifting |
| Chronicle Lane | **not uploaded** | 04:30 / 10:00 (planned) | 47.0 s | -14.2 / -1.4 | How Did Han Builders Make a Great Wall From Reeds and Gravel? |
| World Mechanisms | `nBuDIq5ifOI` | 05:00 / 10:30 | 46.3 s | -14.5 / -1.4 | Why Are Water Towers So Tall? Height Is What Pushes Your Tap |

- Read back with each channel's token: both `private`, publishAt as above, `processed`, 6 languages,
  description has the long's link, sources and image credits. Release rows are in
  `state/<channel>/release.jsonl`, as in A4.
- 1080x1920, no black frames. Sheets (each read): `E:\a3work\a4_shorts\moon_form_sheet.jpg`,
  `great_wall_built_sheet.jpg`, `water_to_house_sheet.jpg`. Files are `<slug>_short.mp4` beside them.
- Tooling is A4's (`growth/a4_shorts/`). Changes: captions now sit in A5's dark box (a separate layer,
  so the gold word does not split it), and the Short and QA ffmpeg calls use the memory gate (start at
  5 GB free, stop below 3 GB, BelowNormal). The water Short uses `A4_VSKIP=1.5`, so it opens on a tower
  and not on the previous line's pumps. `upload_all.sh` now takes keys as arguments.
- Tests: `tests/test_a4_short_box.py` and `tests/test_a3_explainer_guard.py` pass (7). Full suite not run.

### Finding: the Great Wall long has the wrong pictures (decide before 16 Dec 15:00 UTC)

`V4c7GA1M224` shows four stills that Commons describes as "a modern red brick structure resembling the
Great Wall ... not a cultural heritage site" (`20260823 Red brick Great Wall west of Chaoyangzhuang`
01, 03, 04, 05). They run for about 30 s under the Ming wall narration (about 7:08-7:22, 7:44-7:50 and
8:04-8:10), including bare concrete stairs. Frames: `E:\a3work\zz_a6check\wall_ch4.jpg`. A5 passed them
because the file title says "Great Wall". All stills in the three longs were scanned for this wording:
no other hit. I did **not** change the long (not in this order).

Recommended: replace it, as A4 did for Jupiter.
1. In `E:\a3work\great_wall_built\overrides.json`, chapter "4" positions 5, 6, 9, 11 (from 0): use real
   Ming stills. Move `video\ch04.mp4` aside, then run render, mix, meta, thumb and qa.
2. Remove `publishAt` from `V4c7GA1M224`. `--supersedes` only writes a log row; without this step the old
   video still publishes, and it also holds the 16 Dec slot.
3. `growth/explainer_upload.py ... --date 2026-12-16 --supersedes V4c7GA1M224`.
4. Re-run `make_plan.py` (it reads the new long id), then upload the Chronicle Short.

The Chronicle Short itself is clean: it was cut from chapter 3 (real Han walls and Aurel Stein's map). A
first pick from chapter 4 (sticky rice mortar) was dropped because of these stills.

### Upload the Chronicle Lane Short later

`uploadLimitExceeded` has lasted more than 10 hours before. If the long is being replaced, do that
first, because the Short's description links to it. Paste into PowerShell (before 17 Dec 04:30 UTC):

```
$env:PYTHONIOENCODING='utf-8'; Set-Location E:\House\E\YOUTUBE\AI-PULSE-clones; py -3 temp/c8_upload_short.py E:/a3work/a4_shorts/upload_plan.json great_wall_built
```

It is safe to repeat: a key that already has a video id is never uploaded twice. A read-only call
with the same plan reached the long about a minute after the refusal, so the token is fine.

### Left

- The Chronicle Short upload and the long-video decision above.
- Branch `growth-a3-1206` is still unpushed:
  `git -C E:/House/E/YOUTUBE/AI-PULSE-a3 push -u origin growth-a3-1206`
- Minor: during the Moon upload, `gemini-2.5-flash` answered 404 "no longer available to new users".
  Translations still came through (6 languages), so some call in the upload path names a retired model.
