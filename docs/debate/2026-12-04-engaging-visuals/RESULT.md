# Review - engaging faceless visuals for the 3 clones - 2026-12-04 - 2 rounds - prompt: faceless-niche-visual-director

ChatGPT in a temporary chat, own window. Round 1 "APPROVED FOR PILOT DEVELOPMENT - with corrections";
round 2 "APPROVED FOR v3-CL.3 PILOT IMPLEMENTATION. No fundamental architectural disagreement remains."
Every number it proposed is labelled by it as a pilot target, not a proven retention formula.
Locked result: `docs/spec/v3-CL.3-engaging-visuals.md`.

| # | Point | Proposed by | Evidence | Claude's verdict | Status |
|---|---|---|---|---|---|
| 1 | One identity per channel: space = cinematic scientific visualization (illus 25 % / code animation 60 % / NASA 15 %, 10 images/video); history = "living illustrated history book" (30 / 45 / 25, 12 images); world = isometric systems documentary (15 / 75 / 10, 8 images). 6-8 shots/min (world 7-9), shots 7-10 s | ChatGPT R1 | R1 §1 | agreed | spec §2 |
| 2 | Parallax: L1 pan/zoom 75 %, simulated L2 (code-drawn atmosphere layers, opacity 4-12 %, max 2 layers) 20 %, green-screen L2 5 % (max 1 extra image/video), L3 0 %. Zoom 1.03 -> 1.09, smoothstep, no rotation; drift bg 0.3-0.6 / mid 0.8-1.5 / fg 1.5-2.5 % of width; dissolves 200-350 ms only when motivated | ChatGPT R1, narrowed R2 after Claude reported no torch/cv2/rembg and 9 GB free commit | R1 §2, R2 Q1; this PC: `py -3` has no torch/cv2/rembg | agreed (no ML deps in pilot) | spec §2, built in `factverse/visual_v3/camera.py` |
| 3 | Signature engines: one per channel first. History = `event_timeline` FIRST (3-5 events, 10-15 s, reveal every 2-3 s, solid gold = confirmed, dashed amber = disputed); conceptual atlas second on Natural Earth PD coastlines, never LLM-drawn borders. Space = scale_comparison, world = route_comparison / system_flow | ChatGPT R1+R2 | R2 Q2 | agreed | timeline built (`visual_v3/timeline.py`); others = PHASES rows |
| 4 | No full word captions on long-form: key line (3-8 words, 56-72 px) every 20-35 s, chapter heading 76-92 px, one focal number 90-140 px, labels 32-42 px; full subtitles as an uploaded SRT. Shorts keep 3-6-word burned phrases | ChatGPT R1 | R1 §4 (multimedia-learning research; says retention effect must be A/B tested) | agreed, A/B after enough views | spec §4 |
| 5 | Beat sheet (hook 0-30 s with 0-5 / 5-15 / 15-25 / 25-30 rules, foundation, discovery, mechanism, complication, consequences, payoff, conclusion); writer rules; shot-level scene schema | ChatGPT R1 | R1 §5 | agreed | spec §5; desk prompt `scripts/ai_desk/nightly.py:script_prompt` |
| 6 | Audio: voice -16 LUFS-I +-1, bed -32..-28, master -14 +-1, TP <= -1.5 dBTP, 48 kHz; procedural beds per channel; a cue on reveals, NOT a whoosh on every cut | ChatGPT R1 | R1 §6 | agreed | spec §6, `visual_v3/sound.py` |
| 7 | 10-point pre-publish rubric, pass = 90/100 + all mandatory gates (relevance >= 10/12, text readability, factual integrity, audio, rights) | ChatGPT R1 | R1 §7 | agreed | spec §7 |
| 8 | Style prefixes per channel (<= 60 words, no artist names) | ChatGPT R2 Q4 | R2 Q4 | agreed | `scripts/ai_desk/styles.json` |
| 9 | Prototype: Library of Alexandria, 80 s, 9 shots, 5 illustrations, 1 timeline, premise "was it really destroyed in a single fire?", generated scenes labelled reconstructions | ChatGPT R2 Q3 | R2 Q3 | agreed | rendered (see spec §9) |
| 10 | **OpenAI Terms of Use (eff. 2026-01-01) forbid "automatically or programmatically extract data or Output"**; a script that types prompts and saves images unattended is "not recommended under consumer terms"; ranked alternatives: 1 owner-staged batches, 2 a commercially licensed local model (benchmark first), 3 an authorised free API | ChatGPT R1 §8, R2 Q5 | R2 Q5 | **owner decision** - the desk is built as ordered, with a `staged` path open; the risk is the owner's account | open |
| 11 | Never truncate a licence-required credit (our `Images:` block is cut at 900 chars) | ChatGPT R1 §8 | spec v3cl §4 | agreed - real issue in clone code owned by the other session | PHASES row |
| 12 | Add one independent source beyond Wikipedia; label AI reconstructions and use YouTube's synthetic-content disclosure when realistic | ChatGPT R1 §8 | R1 §8 | agreed | PHASES row |
| 13 | Logos: space = gold planet + blue orbital ring; history = open antique book in gold outline; world = turquoise globe + yellow route arrow. Banners: art without text, title 100-120 px + tagline 44-52 px drawn by code inside the 1546x423 safe area | ChatGPT R2 Q6 | R2 Q6 | agreed | `assets/channels/<id>/brand/` |

## Recommended next steps (not started - waiting for your go)
- Owner decides point 10 (auto desk vs owner-staged batches vs local model).
- Build space `scale_comparison` and world `route_comparison` engines; atlas second for history.
- Wire `visual_v3` into the clone render (after the other session's relevance work lands).

## Points still open
10 (ToS / acquisition workflow), green-screen L2 benchmark, historical map data, second source,
real retention data, standalone Shorts, overnight render capacity, handle availability.
