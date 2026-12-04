# Spec v3-CL.3 — engaging faceless visuals + the nightly AI desk (2026-12-04)

Owner's order: the viewer must enjoy and understand the video, not "stock footage + voice +
captions"; cost must not rise; at night a browser window does the AI work. Source of every number:
`docs/debate/2026-12-04-engaging-visuals/` (2 ChatGPT rounds, "APPROVED FOR v3-CL.3 PILOT").
ChatGPT labelled all numbers as pilot targets, not proven retention formulas: re-tune them from
the first weeks of real CTR / retention. Clone channels only; ToolDojo is unchanged.

## 1. Principle
Narration tells the story, visuals explain it, animation reveals what a photo cannot show, sound
sets the feeling. A scene is no longer "one paragraph + one photo" but 3-4 directed shots.

## 2. Per-channel recipe
| | cl-space Starward Explained | cl-history Chronicle Lane | cl-world World Mechanisms |
|---|---|---|---|
| Identity | cinematic scientific visualization | the living illustrated history book | animated global-systems documentary |
| Illustration style | semi-realistic scientific editorial | textured editorial historical painting | isometric editorial vector, 30° |
| Screen time: generated illus / code animation / archival | 25 / 60 / 15 % (NASA) | 30 / 45 / 25 % (Commons PD) | 15 / 75 / 10 % |
| New illustrations per 10-min video | 10 | 12 | 8 |
| Shots per minute / typical shot | 6-8 / 7-10 s | 6-8 / 7-10 s | 7-9 / 6-9 s |
| First signature engine | `scale_comparison` | `event_timeline` (built), atlas second | `route_comparison` / `system_flow` |
| Atmosphere layer (simulated L2) | subtle particles | dust motes (built) | foreground silhouettes |
| Sound identity | soft synthesized ambience, low pulses | warm minimal texture, paper/page cues | clean rhythmic ambience, map/data cues |
| Avoid | random galaxies, inaccurate AI planets, lens flare, endless star-fields | wrong flags, modern objects, invented "photographs", inconsistent characters | generic business stock, random container ships, number walls, needless 3D |

Style prefixes (fixed, prepended to every image request): `scripts/ai_desk/styles.json`
(each <= 60 words, no artist or studio names, no text in the art).
Re-use: one illustration may appear 2-4 times with a different crop (`proto.CROPS`).

## 3. Camera / parallax
| Rule | Value |
|---|---|
| Frame | 1920x1080, 30 fps |
| Push / pull | zoom 1.03 -> 1.09 (pull reversed), smoothstep, no rotation |
| Pan | 3 % of frame width across the shot at zoom 1.06 |
| Layer drift | background 0.3-0.6 %, mid 0.8-1.5 %, foreground 1.5-2.5 % of width |
| Mix of illustrated shots | L1 pan/zoom 75 %, simulated L2 (code-drawn atmosphere) 20 %, green-screen L2 5 % (max 1 extra image per video), L3 0 % |
| Atmosphere layer | opacity 4-12 %, max 2 at once, 7-10 s shots |
| Dissolve | 200-350 ms, only when motivated (scene change, into/out of an engine) |
| ML depth / segmentation | none in the pilot (no torch/cv2/rembg on the production PC; 9 GB free commit) |
Fallback: any keyed layer with halos, spill or missing background -> L1.

## 4. Signature engines
- **event_timeline** (history, built `factverse/visual_v3/timeline.py`): 3-5 events, 10-15 s,
  one reveal every 2-3 s, camera tracking along the line; solid gold marker = confirmed, dashed
  amber ring + "disputed" = disputed; footer "Illustrative sequence - spacing is not to scale".
- Conceptual atlas (history, second): Natural Earth public-domain coastlines, no modern political
  borders, places as labelled pins/arrows, regions only as soft blobs labelled "approximate".
  Never draw a boundary the LLM made up.
- Space: `scale_comparison`, then `orbital_simulator`; label any non-proportional graphic.
- World: `route_comparison`, `system_flow`; arithmetic done in Python from validated inputs.
Each engine needs data from the script (schema §5); if the data is missing the shot falls back to an
illustration, never to an invented number.

## 5. Story and script
Beat sheet for 600 s (scale to real length, keep the 30 s hook): 0-30 hook / 30-90 foundation /
90-180 first discovery / 180-285 mechanism / 285-390 complication / 390-480 consequences /
480-570 payoff / 570-600 conclusion.
First 30 s: 0-5 s surprising fact or question + hero visual; 5-15 s why it matters; 15-25 s the
central mystery; 25-30 s direction of the story. No intro, logo or subscribe ask before the hook.
Writer rules: one central question; a new discovery every 45-90 s; <= 2 open questions at once;
every hook question paid off; causal explanations and comparisons; never invent numbers, dates,
quotes, boundaries or sources; no fake-suspense phrases; 145-155 wpm.
Shot-level schema (desk output, `scripts/ai_desk/nightly.py:script_prompt`): per scene
`story_function`, `narration`, `shots[] {shot_id, visual_type, seconds, image_ref, camera,
key_text, sound}`; top level `illustrations[] {ref, subject, prompt}`, `timeline[] {label, event,
status}`. Real durations come from the voice (each scene = spoken length + 0.35 s pause).

Typography (1080p): chapter heading 76-92 px for 3-5 s; key line 3-8 words at 56-72 px, one every
20-35 s on long-form; one focal number 90-140 px; labels 32-42 px; source/reconstruction label
26-30 px; ~7 % side margins; one font family per channel, max 3 weights, max 2 accents at once.
Long-form: NO full burned-in word captions; upload an SRT instead (A/B test later). Shorts keep
burned phrases of 3-6 words. Every generated scene carries "Historical reconstruction - AI
illustration" (history) or the channel's equivalent; use YouTube's altered/synthetic disclosure
when a realistic scene needs it.

## 6. Sound
| Stem | Target |
|---|---|
| Narration | -16 LUFS-I ±1 |
| Ambient bed (procedural, numpy) | -32..-28 LUFS-I (built at -30) |
| Master | -14 LUFS-I ±1, true peak <= -1.5 dBTP, 48 kHz |
| Pause between beats | 200-450 ms (built 350 ms) |
| Chapter sound transition | every 60-120 s |
| Cues | on reveals only (timeline ticks, paper rustle, low swell/pulse) - never a whoosh on every cut |
`amix` with `normalize=0` (CLAUDE.md trap). 4-6 bed presets and 10-15 cue presets per channel
is the target; the prototype has 1 bed + 4 cues.

## 7. Pre-publish rubric (pass = 90/100 AND every mandatory gate)
| # | Check | Threshold | Gate |
|---|---|---|---|
| 1 | Visual relevance | >= 10/12 QA frames and >= 95 % of shots on-topic | mandatory |
| 2 | Opening | central question within 5 s; nothing irrelevant first | |
| 3 | Pacing | 6-9 shots/min; no static composition > 12 s (an animation still developing may run longer) | |
| 4 | Original explanation | code-animation share within 10 points of §2 | |
| 5 | Signature engine | >= 4 meaningful uses per long-form, >= 1 per main chapter | |
| 6 | Narrative | every central question resolved; progress every 45-90 s | |
| 7 | Text | nothing clipped/overlapping/unreadable; subtitles timed | mandatory |
| 8 | Facts | 100 % of material claims supported | mandatory |
| 9 | Audio | master -14 ±1 LUFS-I, TP <= -1.5 dBTP | mandatory |
| 10 | Rights | full provenance, licence credits never truncated, AI disclosure where needed | mandatory |
Plus: a 12-frame sheet AND a first-30-s storyboard; a human watches one full video per channel
before unattended publishing. After publish: CTR >= 4 %, 30-s retention >= 65 %, APV >= 35 %.

## 8. Nightly AI desk (`scripts/ai_desk/`)
| Row | Rule |
|---|---|
| Browser | the shared /debate Chrome (`~/.claude-os/debate/browser.json` port), started by `start-chatgpt-browser.ps1`; a NEW window per job, closed after |
| Text | `ask_text`: one TEMPORARY chat per request (topic pick, script JSON) |
| Images | `make_image`: one NORMAL chat, exactly one image; saved to disk the moment it is finished, then the chat is deleted (sidebar "Delete" call, token stays in the page), then its Library copy is deleted permanently (`purge_library`: `DELETE /backend-api/files/library/files/<id>?soft_delete=false` for every Library item whose `origination_thread_id` is that chat - deleting a chat leaves the image in Space -> Images, verified 2026-12-04), then the window closes. A lock file (`~/.claude-os/ai-desk-image.lock`, stale after 20 min) makes two desk processes impossible to overlap |
| Fallback | script: Aaziko Qwen (`AAZIKO_OLLAMA_URL`, Bearer key from env, never printed); images: none (shot falls back to a crop of another illustration) |
| RAM guard | refuse when free RAM < 3 GB or free commit < 4 GB (Radar Live died at 1.6 GB free commit, 2026-11-26); `--force` only for supervised runs |
| Output | `C:\Users\A\AI-PULSE-desk\<channel>\<date>\` script.json, grounding.txt, img_<ref>.*, manifest.json (prompt + provenance + chat_deleted per image). Never in the repo |
| Schedule | `register_task.ps1`, REGISTERED 2026-12-04 as `AI-PULSE Nightly AI Desk` (current user, Interactive logon, no admin): daily 01:30 local, only if on AC power, wake not required, stops after 4 h |
| Dry run | `--dry-run` writes the prompts and opens no browser |
| Mode | **AUTO**, chosen by the owner 2026-12-04 after being told the OpenAI Terms of Use (eff. 2026-01-01) forbid "automatically or programmatically extract data or Output"; the risk is his own ChatGPT account. Owner-staged batches or a licensed local model remain the fallbacks if the account is warned |

## 9. Prototype (2026-12-04)
cl-history, "The Library of Alexandria: The Fire That Wasn't the End": script by the desk
(ChatGPT, grounded in the Wikipedia article), illustrations by the desk, rendered by
`py -3 -m factverse.visual_v3.proto <desk dir> <work dir>` with `FV_ENCODER=nvenc`.
Output: `C:\Users\A\Videos\AI-PULSE-clone-dryruns\cl-history-v3-proto\` (segment.mp4, .srt,
qa_sheet.jpg, qa.json, the 5 illustrations, script.json, manifest.json).

Measured (read from the files, not assumed):
| Check | Result | Spec |
|---|---|---|
| Length | 87.8 s, 2,633 frames counted (2,634 planned) | 60-90 s |
| Encode | h264_nvenc 1920x1080 30 fps, AAC 48 kHz | |
| Shots | 13, 8.9 shots/min; longest 13.3 s = the timeline (an engine, allowed) | 6-8/min (a segment runs hotter) |
| On-topic QA frames | 12/12 | >= 10/12 (was 5/12 with Commons stills) |
| Loudness | -14.7 LUFS-I, true peak -1.7 dBTP (two-pass; one pass gave -15.1 / -1.3) | -14 ±1, <= -1.5 |
| Illustrations | 5 ChatGPT images, 64-96 s each, one at a time, every chat deleted (HTTP 200) | |
| Render time | ~10 min for 88 s on the CPU (PIL frames) - too slow for 10-min videos as is | |
Weak points seen in the frames: illustration D carries 2 scenes back to back (3 of 12 sheet frames
are the same painting); the timeline background is a plain dark field; only 2 key lines in 88 s
(the script supplied 2 and the hook had none); brass globes in two paintings are period-doubtful.
