# Director report A3 - clone channels to ToolDojo quality (6 Dec 2026, night run)

Status: DONE 6 Dec 03:05 IST. 11 long videos scheduled across the three clones (4 + 3 + 4), every one
read back from the API as private with its publishAt. No pause, no public-now, no push.

## Before (Data API, own channel tokens, 6 Dec ~00:05 IST)

| Channel | Subs | Channel views | Public long/short | Scheduled long/short | Private long/short |
|---|---|---|---|---|---|
| Chronicle Lane (cl-history) | 1 | 0 (33 on Shorts) | 1 / 1 | 0 / 2 | 3 / 3 |
| Starward Explained (cl-space) | 1 | 0 (80 on Shorts) | 1 / 1 | 0 / 2 | 2 / 4 |
| World Mechanisms (cl-world) | 0 | 0 | 1 / 1 | 0 / 1 | 3 / 4 |

Held long videos (gate kept them private) and why:

| Channel | Video | Held because (gate / audit) | A3 action |
|---|---|---|---|
| cl-history | wO1t15RoEvQ Antikythera | false gear claims the first judge passed (gear counts, Saros dial, planet display, dates); schedule later cancelled | corrected script, re-voiced, re-rendered |
| cl-history | 8PHSUXiSEnI Roman aqueducts | confidence 0.62, 6 unsupported claims (780 km total, gradients, Frontinus figures, volumes, population) | corrected script, re-voiced, re-rendered |
| cl-space | wKqAjox9vSg Venus | unconfirmed "2026 launch of Venus Life Finder"; every number suspect; also a slot clash | corrected script, re-voiced, re-rendered |
| cl-space | R_t92-TSs-g Jupiter | private at confidence 0.74 (facts 0.6) | NOT fixed tonight (time) |
| cl-world | jtc5rJefWuU Corinth Canal | wrong cause on a label, Suez picture; audit: width as single cause, "no locks because shallow" (false), Suez locks (false), chronology | corrected, retitled "Why Can't Big Ships Use the Corinth Canal?" |
| cl-world | 057emorCoqE St. Lawrence Seaway | off-topic pictures; false Welland history (1824, "rebuilt four times"), 1941 "legal footing", unsupported claims | corrected script, re-voiced, re-rendered |
| cl-world | d9zN0HYePVQ Aswan Dam | slot clash (jtc5rJefWuU held the date), off-topic stills | left private: the public Aswan video jycT3q_2-B4 covers it |

## After

Read back 6 Dec 03:02 IST with each channel's own token (`E:\a3work\after.json`). All are
PRIVATE + `publishAt`; YouTube makes each public at its slot. Thumbnails could not be set (see owner steps).

| Channel | Video id | Title | Publishes (UTC / IST) | Length | Loudness | ASR min | Replaces |
|---|---|---|---|---|---|---|---|
| Chronicle Lane | b1df8Y-PWo8 | How Was the Great Pyramid Built? What the Evidence Shows | Sun 6 Dec 15:00 / 20:30 | 11:18 | -15.0 LUFS | 0.916 | - |
| Chronicle Lane | bSrdP90mT8U | Why Did the Western Roman Empire Fall? The Chain of Causes to 476 | Wed 9 Dec 15:00 / 20:30 | 11:36 | -15.0 | 0.964 | - |
| Chronicle Lane | ZEE_CaDWdLc | How Does the Antikythera Mechanism Work? | Fri 11 Dec 15:00 / 20:30 | 10:48 | -15.0 | 0.957 | wO1t15RoEvQ (kept private) |
| Chronicle Lane | VO8M36594MA | How Did Roman Aqueducts Work? Gravity, Arches and Siphons | Sun 13 Dec 15:00 / 20:30 | 9:51 | -15.0 | 0.952 | 8PHSUXiSEnI (kept private) |
| Starward Explained | KOJcu3nFLnE | How Do Black Holes Form? From Dying Star to Event Horizon | Sun 6 Dec 14:00 / 19:30 | 10:41 | -15.3 | 0.963 | - |
| Starward Explained | 3bmqfrEhDfg | Why Pluto Is Not a Planet Anymore: The 2006 Vote Explained | Wed 9 Dec 14:00 / 19:30 | 10:45 | -15.3 | 0.967 | - |
| Starward Explained | BHpzvGAJnkM | Why Is Venus So Hot? The Runaway Greenhouse Explained | Fri 11 Dec 14:00 / 19:30 | 10:05 | -15.3 | 0.985 | wKqAjox9vSg (kept private) |
| World Mechanisms | 5Barqlu-o4w | How Does a Dam Make Electricity? Hoover Dam Explained | Sun 6 Dec 16:00 / 21:30 | 9:57 | -15.1 | 0.987 | - |
| World Mechanisms | DRDnhHX08-U | How Does the Panama Canal Work? The Water Staircase Explained | Wed 9 Dec 16:00 / 21:30 | 9:27 | -15.1 | 0.952 | - |
| World Mechanisms | VQaV96IYzVc | How Do Ocean Ships Reach the Great Lakes? The St. Lawrence Seaway | Fri 11 Dec 16:00 / 21:30 | 9:37 | -15.1 | 0.950 | 057emorCoqE (kept private) |
| World Mechanisms | OIP1TSkP8gQ | Why Can't Big Ships Use the Corinth Canal? | Sun 13 Dec 16:00 / 21:30 | 9:07 | -15.1 | 0.956 | jtc5rJefWuU (kept private) |

Before -> after:

| Channel | Held videos fixed | New renders | Scheduled long videos (were 0) |
|---|---|---|---|
| Chronicle Lane | 2 (Antikythera, Aqueducts) | 2 (Pyramids, Rome) | 4 |
| Starward Explained | 1 (Venus) | 2 (Black holes, Pluto) | 3 |
| World Mechanisms | 2 (Corinth, St. Lawrence) | 2 (Dam, Panama) | 4 |

Every corrected re-render wrote a `kept_private` row for its held original in
`AI-PULSE-clones/state/<channel>/release.jsonl`, so no runner re-schedules the false version.
Subscriber and view counts are unchanged (1 / 1 / 0 subs) - nothing new is public yet; the first
three go out tonight (6 Dec 19:30-21:30 IST).

Contact sheets (16 frames each, read frame by frame) and thumbnails - `E:\a3work\<slug>\qa\contact_sheet.jpg`
and `E:\a3work\<slug>\thumb.jpg`, slugs: `pyramids_built`, `rome_fell`, `antikythera_fix`,
`aqueducts_fix`, `black_holes_form`, `pluto_not_planet`, `venus_fix`, `dam_electricity`,
`panama_canal_works`, `stlawrence_fix`, `corinth_fix`. Per-video evidence (script, claims,
verifier, QA, sign-off, upload read-back): `growth/explainers/<slug>.json`.

Fixes made while reviewing the frames (not caught by any automatic check):
- Rome: three wrong-subject stills found by reading Commons titles (an Alaric II battle of 507,
  the "Breviary of Alaric" law code under Augustine, a Flemish "Odaker") - replaced, chapters
  3 and 5 re-rendered.
- St. Lawrence: thumbnail said "OCEAN SHIPS" over a laker - remade on an ocean-going ship.
- Corinth: thumbnail was an aerial where the canal is invisible at 168 px - remade on the gorge.
- Aqueducts: thumbnail half white sky - remade on the Pont du Gard.
- Panama: first QA run read the voice back as empty (decode failed during the 00:00 memory
  crash); chapters 1, 3, 4 re-rendered and ASR re-ran clean (>= 0.952).

## How each video was made (same bar as ToolDojo)

1. Script: every factual sentence carries two independent sources (`growth/explainers/<slug>.json`
   holds the script, the claims, the independent verifier's verdicts and the fixes).
2. Voice: Kokoro-82M on the GPU (kokoro-onnx), speed 0.92 - cl-history `bm_george`,
   cl-space `am_michael`, cl-world `af_heart`.
3. Pictures: Wikimedia Commons only, with credits in the description. Every still was placed
   under the sentence it shows (per-slot `image_order`), and every still's Commons file title was
   read, not only its thumbnail (this caught an Alaric II battle, the "Breviary of Alaric" and a
   Flemish "Odaker" in the Rome video, and a LEGO model under a research sentence in Antikythera).
4. Captions burned in, chapter cards, chapters in the description, sources, AI disclosure
   ("Narration: AI voice (Kokoro-82M) ... researched and drafted with AI assistance").
5. QA per video: contact sheet read frame by frame, integrated loudness (target -18..-12 LUFS),
   true peak, black/silence scan, Whisper read-back of the voice against the script per chapter.
6. Upload: `growth/explainer_upload.py` with the channel's own token only - PRIVATE with a
   `publishAt` on the channel's own slot, read back, and written to the clone release log. A
   corrected re-render writes a `kept_private` row for the held original (`--supersedes`).
   Publish days are Sun/Wed/Fri, the days the automatic clone runner does not use.

## Topic plans

4-week plans ranked by YouTube autocomplete breadth: `docs/strategy/CLONES-TOPIC-PLAN-A3.md`.

## Safety (Director's rule, 01:30 IST)

- Work moved from `C:\a3work` to `E:\a3work` (8.7 GB). C: is not written to any more.
- `growth/explainer_a3.py` now gates every ffmpeg/Kokoro child: starts only with >= 5 GB free
  commit and C: >= 3 GB, runs BelowNormal, and is killed if free commit drops below 3 GB.
  `growth/explainer_kokoro.py` checks before every chapter and sentence and uses A2b's lean ORT
  memory settings (no CPU arena, GPU arena capped). Tests: `tests/test_a3_explainer_guard.py`.
- One render at a time (queue runner). The live encoder and its runner were never touched.

## Owner steps (each under 2 minutes)

1. **Custom thumbnails (all 3 channels).** The API refused every thumbnail with 403: a channel
   must be phone-verified first. On your phone, signed in to each clone channel, open
   `https://www.youtube.com/verify` and verify (one SMS per channel). Then tell the Director
   "thumbnails ok" - the 11 `thumb.jpg` files above are ready to set with the same token, or set
   each in Studio > Content > the video > Thumbnail > Upload. Until then YouTube shows an
   auto-picked frame.
2. **Push the branch** (the guard hook blocks pushes from this session):
   `git -C E:/House/E/YOUTUBE/AI-PULSE-a3 push -u origin growth-a3-1206`
   then open a PR into main in the GitHub UI.
3. Nothing else is needed for tonight: the first three videos publish on their own at
   19:30 / 20:30 / 21:30 IST.

## Notes and what is left

- **Jupiter R_t92-TSs-g** (Starward, private at confidence 0.74) was not fixed - next in line.
- **Aswan d9zN0HYePVQ** left private on purpose: the public jycT3q_2-B4 covers the same dam.
- **No Shorts** were cut from these long videos tonight (the order was long-form first).
- **ASR read-back runs on the CPU** (faster-whisper small.en): this Python has no cuBLAS 12 for
  ctranslate2, and the GPU is shared with the live stream. Renders and Kokoro used the GPU (NVENC / CUDA).
- **Upload limit:** Chronicle Lane took 5 uploads in one Pacific day (1 Short + 4 long) without
  `uploadLimitExceeded`; Starward 4 (1 Short + 3 long), World Mechanisms 4 long. The earlier refusal pattern did not hit.
- **Disk:** everything is on `E:\a3work` (8.7 GB moved from C:). Deleting intermediates was
  refused by the permission layer, so chapter mp4s and canvases are still there - safe to delete
  `E:\a3work\<slug>\video\*.mp4` and `canvas\` for all 11 slugs now that they are uploaded.
  A 5 MB `C:\a3work\voices` folder (Kokoro voice samples, duplicated on E:) remains on C:.
  Scratch: `E:\a3work\_ak_tmp`, `_rome_tmp`, `zz_test`, `C:\a3scratch_bh`.
- `docs/strategy/CLONES-TOPIC-PLAN-A3.md` cites `C:\a3work\suggest.json`; the file is now
  `E:\a3work\suggest.json`.
- Release rows were written to the clones worktree state (`AI-PULSE-clones/state/*/release.jsonl`,
  uncommitted there by design - that worktree's own runner commits its state).
- The clone `ai_desk nightly.py` was running on all three channels during this work; it was not
  touched, and the slot guard checks the release log before every upload, so the two never
  booked the same slot.
