# v3-CL.5: clone scheduling, private-first uploads and live sessions

> Rows 1-3 are replaced by `v3-CL.6-release-gate.md` (2026-12-05): uploads are always
> private and `schedule` arms the release gate.

Ordered by the owner through the Director, 2026-12-04. Why each number is here:
`docs/strategy/CLONES-MONETIZATION-PLAN.md`.

## 1. Uploads

| Row | Rule |
|---|---|
| 1 | A clone uploads **private** unless its channel file says exactly `"upload_privacy": "schedule"`. Any other value is private. ToolDojo (`FV_CHANNEL` unset) is unchanged |
| 2 | A private upload has no `publishAt`, creates no playlist and posts no comment |
| 3 | `schedule` = private + `publishAt` at the channel's `longform_slot_utc` (space 14:00, history 15:00, world 16:00), Shorts on the existing grid (+2 h first) |
| 4 | Category: space 28 (Science & Technology), history and world 27 (Education) |
| 5 | A clone's one playlist is named by its `channel_tagline` |
| 6 | Shorts metadata is built from the hook, the video title and its source URL, with the image credits. No model writes it |
| 7 | The one-video-per-day guard reads the channel's own ledger (`state/<id>/runs.jsonl`) |
| 24 | When the advice rewrite passes its re-check, a clone's confidence router reads the re-check. It read the first answer, so a repaired script was always held |
| 25 | A clone script under `min_words` gets up to 3 more "new scenes only" asks |
| 21 | A clone video has no stat card: its Short is a centre crop of the same picture and cut the card's number and label (seen on the first real upload, 2026-12-04) |
| 22 | Image credits get up to 3600 bytes, and the whole description stays under 4900 bytes (YouTube refuses over 5000). The old 900-character cut dropped CC BY authors |

## 2. Rendering on this PC

| Row | Rule |
|---|---|
| 8 | `scripts/clone_run.py <id>`; one clone render at a time (lock `%USERPROFILE%\AI-PULSE-desk\render.lock`) |
| 9 | RAM guard = the AI desk's (3 GB free RAM, 4 GB free commit). Wait up to 90 min, then exit 4 |
| 10 | The channel's keys come from `channels/<id>/.env` (cl-world also the shared Ollama secrets file). ToolDojo's keys are blanked |
| 11 | Scheduled tasks `AI-PULSE Clone <id>`: Mon, Tue, Thu, Sat at 06:00 / 07:30 / 09:00 IST (`scripts/clone_schedule.ps1`) |
| 12 | `clones.yml` has no cron: the PC is the one publisher. It stays as a manual fallback. Never arm both |
| 23 | A fact-check block gets up to 3 attempts in one run (nothing was uploaded yet). No other status is retried |

## 3. Live

| Row | Rule |
|---|---|
| 13 | `scripts/clone_live.py`. Default privacy **unlisted**; `public` must be typed |
| 14 | Broadcast through the API: reusable stream per channel, auto-start on, **auto-stop off**, DVR on; the runner ends it (`complete`) |
| 15 | Session cap 11.5 h (a stream of 12 h or more may not be archived) |
| 16 | Encoder restart on death after 15 s; give up after 5 deaths under 120 s in a row |
| 17 | Proof of live = the public watch page says `isLiveNow: true`; checked every 300 s (sooner on short tests) and written to `logs/<id>/live_<stamp>.json`. A session that never was publicly live exits 1 |
| 18 | 6000 kbps (the upload line is shared with ToolDojo's stream) |
| 19 | Space: the data board. History and world: a **marathon** of the channel's own videos that are public on YouTube, labelled `REPLAY - <channel>`, only from 3 h of such videos |
| 20 | A private or unlisted video is never replayed |
