# Director report A4 - clone Shorts from the new long videos + the Jupiter fix (6 Dec 2026, night run)

Status: DONE 6 Dec ~04:00 IST. Jupiter corrected, re-rendered, passed the gate and is scheduled.
12 Shorts (11 asked + 1 from the new Jupiter video) uploaded PRIVATE with `publishAt`, every one
read back from the API and written to the clone release log. No `uploadLimitExceeded`, no token
error. Nothing public now, no push, no browser login.

## 1. Jupiter R_t92-TSs-g - verdict: FIXED, scheduled

| | |
|---|---|
| Why it was held | Auto-runner gate: confidence 0.74 (facts 0.6 "2 soft claims unsupported", format 0.6 - a 650-word script padded to 948 with repeated sentences, policy 0.8) |
| What was wrong | 22 errors in the narration (transcribed from the video; the runner kept no script). Worst: "fluid metallic hydrogen **core** generates the magnetic field, the strongest and second largest structure" (it is a layer around a dilute core). Also: IAU "adopted the name in 1976", "first planet to form" stated as fact, Great Red Spot "recorded continuously since 1831", a dense core "at the absolute centre", the mass sentence twice, "you will calculate the exact forces" |
| Fix | New script "What Happens If You Fall Into Jupiter? The Descent, Layer by Layer": 1,413 words, 6 chapters, 74 claims, each with two independent sources quoted (NASA, NSSDC, JPL, SwRI Juno, Nature/GRL papers, Wikipedia as one). 13 claims cut. Independent verifier: 1 high (the 1996 "half the expected helium" figure, superseded in 1998), 3 medium (equator winds, probe lightning, Juno "revealed" a core), 8 low - all applied |
| Re-made | Kokoro `am_michael` 0.92 on GPU (memory-gated), 69 Commons stills, each file title read and placed under its sentence (foreign-language diagrams, Europa/Io and an exoplanet rejected) |
| QA | 10:39, -15.3 LUFS, -0.4 dBTP, Whisper read-back 0.975-0.996 per chapter, contact sheet read; the two "black" spans are the chapter-4 card and the end card |
| Gate | `explainer_upload.py` guards passed (verified.json, qa.json, token = Starward, slot free) |
| Result | **6Er0lvaYiuQ**, private, publishes **Sun 13 Dec 14:00 UTC / 19:30 IST** (Starward's slot). R_t92-TSs-g stays private (`kept_private` row, superseded) |

Evidence: `growth/explainers/jupiter_fix.json`. Contact sheet `E:\a3work\jupiter_fix\qa\contact_sheet.jpg`,
thumbnail `E:\a3work\jupiter_fix\thumb.jpg`.

## 2. Shorts

Each Short: 1080x1920, cut from the long's final mp4 (C8 layout: picture above the long's caption
band, blurred fill, hook title from frame 0, word-by-word captions, pace 0.98, "Full video: link
below" in the last 3 s), loudnorm -14. Caption words come from the SCRIPT with Kokoro's sentence
timings, not from Whisper (no "roots for routes" errors). Description: the moment in 1-2 sentences,
AI disclosure, `Full video: https://youtu.be/<long>`, the long's sources and image credits.
Every Short publishes the day AFTER its long, so the link is already live; hours 04:00 / 04:30 /
05:00 UTC never meet a long (14-16 UTC) or the runner's 01:30 UTC Shorts.

| Channel | Source long | Short id | Publishes UTC / IST | Length | Loudness | Hook |
|---|---|---|---|---|---|---|
| Starward Explained | KOJcu3nFLnE black holes | XS9lMlqxQDU | Mon 07 Dec 04:00 / 09:30 | 0:45 | -14.8 LUFS / -1.4 dBTP | What is a black hole, really? |
| Starward Explained | 3bmqfrEhDfg Pluto | DIUNEPKR5GE | Thu 10 Dec 04:00 / 09:30 | 0:39 | -14.9 / -1.3 | Why Pluto is not a planet anymore |
| Starward Explained | BHpzvGAJnkM Venus | 0y3SWEUDSxk | Sat 12 Dec 04:00 / 09:30 | 0:49 | -14.9 / -1.4 | Why is Venus so hot? Follow the sunlight |
| Starward Explained | 6Er0lvaYiuQ Jupiter (new) | 0z_BsswoVcU | Mon 14 Dec 04:00 / 09:30 | 0:44 | -14.9 / -1.4 | What if you fell into Jupiter? |
| Chronicle Lane | b1df8Y-PWo8 pyramids | GWW9ySa09Gg | Mon 07 Dec 04:30 / 10:00 | 0:38 | -14.2 / -1.5 | Why pour water on sand to drag a sledge? |
| Chronicle Lane | bSrdP90mT8U Rome | sI3hEvnn5pE | Thu 10 Dec 04:30 / 10:00 | 0:43 | -14.3 / -1.3 | Did one battle start Rome's final crisis? |
| Chronicle Lane | ZEE_CaDWdLc Antikythera | 2kHXS280Ack | Sat 12 Dec 04:30 / 10:00 | 0:51 | -14.3 / -1.4 | How the Antikythera gears model the Moon |
| Chronicle Lane | VO8M36594MA aqueducts | coHGZc5Iea0 | Mon 14 Dec 04:30 / 10:00 | 0:49 | -14.2 / -1.5 | How Roman aqueducts kept water flowing |
| World Mechanisms | 5Barqlu-o4w dam | yokswyQuIJo | Mon 07 Dec 05:00 / 10:30 | 0:48 | -14.4 / -1.3 | How a water turbine makes electricity |
| World Mechanisms | DRDnhHX08-U Panama | pCJL74ApgHA | Thu 10 Dec 05:00 / 10:30 | 0:39 | -14.5 / -1.3 | How Panama Canal locks work without pumps |
| World Mechanisms | VQaV96IYzVc St. Lawrence | 9WHYpX6OMvI | Sat 12 Dec 05:00 / 10:30 | 0:41 | -14.5 / -1.2 | How ocean ships get into the Great Lakes |
| World Mechanisms | OIP1TSkP8gQ Corinth | o-FkoL7JSS4 | Mon 14 Dec 05:00 / 10:30 | 0:39 | -14.5 / -1.4 | Why big ships can't use the Corinth Canal |

Contact sheets (12 frames each, read one by one): `E:\a3work\a4_shorts\<slug>_sheet.jpg`
(slugs: black_holes_form, pluto_not_planet, venus_fix, jupiter_fix, pyramids_built, rome_fell,
antikythera_fix, aqueducts_fix, dam_electricity, panama_canal_works, stlawrence_fix, corinth_fix).
No black frames in any Short (blackdetect 0.3 s).

Fixes made from the sheets: four Shorts that start on a chapter's first sentence (Antikythera,
black holes, Venus, St. Lawrence) opened on the long's fading chapter-card text - re-cut with the
first second held on a clean frame. Rome's hook "The battle that began Rome's final crisis"
over-claimed the narration ("historians often treat...") - changed to a question.

Read back: all 12 `private` + `publishAt` as listed, titles end "#Shorts", 6 languages each;
one description printed in full (Corinth) - link, disclosure and sources present.

## 3. Upload limits

Today's Pacific day: Starward took 5 more (4 Shorts + Jupiter long), Chronicle Lane 4, World
Mechanisms 4, on top of A3's 4-5 each. No refusal, so no "upload later" command is needed.
If one is ever needed, the run is idempotent: `bash E:/a3work/a4_shorts/upload_all.sh`.

## 4. Intermediates - NOT deleted

All 11 longs are confirmed uploaded (video id in the release log) and every Short was built from
the final mp4, so `video\*.mp4` and `canvas\` are safe to delete. The permission layer refused the
delete again (as for A3); I did not work around it. 4.5 GB for the 11 slugs, plus Jupiter's.

## Owner steps (each under 2 minutes)

1. **Free 4.5+ GB on E:** (deletes chapter clips and canvases only; final mp4s and thumbnails stay).
   In PowerShell:
   ```
   foreach ($s in 'pyramids_built','rome_fell','antikythera_fix','aqueducts_fix','black_holes_form','pluto_not_planet','venus_fix','dam_electricity','panama_canal_works','stlawrence_fix','corinth_fix','jupiter_fix') { Remove-Item "E:\a3work\$s\video\*.mp4"; Remove-Item -Recurse "E:\a3work\$s\canvas" }
   ```
2. **Push the branch** (the guard hook blocks pushes from this session):
   `git -C E:/House/E/YOUTUBE/AI-PULSE-a3 push -u origin growth-a3-1206`
3. Custom thumbnails still need each clone channel phone-verified (youtube.com/verify) - same
   step as A3; Jupiter's `thumb.jpg` is ready alongside the other 11.

## What is left

- The runner's own Short of the held Jupiter video, `s5QwjbATUKY` ("Volume is 1,321 times
  Earth"), was not touched (it came from the old script; the 1,321 figure itself is correct).
- Starward has no long for Wed 16 Dec yet; topic plan next rows: "How Did the Moon Form?",
  "How Do Stars Form and Die?".
- Tooling: `growth/a4_shorts/` (timeline, build, QA, plan, upload). Commits on `growth-a3-1206`.
