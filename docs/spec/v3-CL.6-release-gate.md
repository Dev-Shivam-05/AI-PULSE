# v3-CL.6 — release gate for the clone channels

Owner order, 2026-12-05 (through the Director): from Saturday 5 December every channel posts
publicly; a video goes public only if the fact check passes (no unconfirmed claim) and the frame
check passes (no cut-off text, off-topic pictures within the threshold); otherwise it stays
private and the run logs why. This replaces v3-CL.5 rows 2 and 3 (private vs schedule at upload).

## Rules

| # | Rule | Value |
|---|---|---|
| 1 | Upload | A clone ALWAYS uploads private, with no publish time, playlist or comment. |
| 2 | Arming | `"upload_privacy": "schedule"` in `channels/<id>.json` arms the gate. Any other value: nothing is ever published. |
| 3 | Verifier | The shared Ollama server, `qwen3.8:27b` (text and vision). No answer is never a pass. |
| 4 | Sentence check | Before the render, every narration sentence is judged against the source article: `supported`, `no_claim`, `unsupported`, `contradicted`. Only the first two stay. Batches of 12, 12,000 characters of the most related paragraphs. |
| 5 | Too much cut | More than 40% of sentences removed, or fewer than 3 scenes left: script unchanged, run unverified (stays private). |
| 6 | Length after the cut | Below 85% of the channel's minimum words: ask the writer for new scenes, check those too. |
| 6a | Length stop (owner, 2026-12-26) | Fewer than 5 scenes, or still below 85% of the channel's minimum words (1,062.5 of 1,250) after rule 6: the run stops before the render, nothing is uploaded, and the ledger gets `NO_SCRIPT` with the counts. Checked after the source repair and again after the sentence and repeat checks (`clone_too_short`). |
| 7 | Packaging | Unsupported title or thumbnail words keep the video private. Unsupported sentences of the description's first paragraph are removed. |
| 8 | Stills | Each still is looked at before use; not about the subject, or a diagram/map/document that must be read, is skipped. No answer keeps the still (rule 9 still applies). |
| 9 | Frame check, long | 24 evenly spaced frames, all judged, at most 4 off topic, none with cut-off text. |
| 10 | Frame check, Short | 8 frames, all judged, at most 1 off topic, none with cut-off text. |
| 11 | Short facts | A cropped Short needs the long video's fact check; a board Short has its own. Its hook must be supported too. |
| 12 | Order | Shorts are released only when their long video is. |
| 13 | Times | Long: the channel's `longform_slot_utc` (today, or tomorrow when less than 15 min away). Shorts: +2 h, then the daily grid. |
| 14 | One a day | One long video per channel per publish day (from `state/<id>/release.jsonl`). `clone_run.py` renders nothing when the day is already held (`--force` overrides). |
| 15 | Router | A `hold` from the confidence router keeps the video private. `notify` does not. |
| 16 | Never | `R_t92-TSs-g` and `s5QwjbATUKY` are never published. |
| 17 | Proof | After `videos.update` the video is read back; a publish time that was not kept is recorded as `kept_private`. |
| 18 | By hand | `clone_release.py <id> --approve long:ID --approved-by "..."` for a video a person has checked; `--cancel ID` takes a schedule back. Both are logged. |
| 18a | Dated claims | A sentence that states a plan ("scheduled", "upcoming", "on its way", "as of 20xx") or names a year from this one onward counts as `dated` and is removed, even when the source article says it. |

## What is logged

`state/<id>/release.jsonl`: one line per video per decision (`scheduled`, `kept_private`,
`cancelled`) with `publish_at`, `reasons`, the off-topic and cut-text frames.
`output/<id>/gate/<long id>.json` (run record) and `.qa.json` (frame verdicts); the sampled
frames are in `output/<id>/gate/frames/<video id>/`.

## Board Short (the OpenMAIC explainer idea)

| # | Rule | Value |
|---|---|---|
| 19 | Which | The second of the two Shorts is a board explainer; the first stays a cut of the long video. |
| 20 | Content | One question, 3-6 steps on a drawn board, ending in a check question. The writer is asked for 100-120 words; 55-140 words must survive the check. Three tries. |
| 21 | Facts | Rule 4 applies to its narration and every board label; a number on the board must be spoken (`explainer.numbers_ok`). Anything unsupported drops the board Short and keeps the second cut. |
| 22 | Frame | 1080x1920, captions below the board, channel name on top. |
