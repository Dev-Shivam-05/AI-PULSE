ChatGPT said:
AI Pulse Clone Channels — Visual Direction & Retention Strategy

Review verdict: APPROVED FOR VISUAL PIPELINE DEVELOPMENT, subject to pilot testing.

I agree with the owner's direction. The objective should not be to automate video production alone. It should be to automate the production of documentaries that people genuinely want to watch, understand and share.

The current pipeline automates production, but its primary weakness is visual storytelling. Even perfectly relevant stock footage cannot necessarily explain why something happened, how something works or why the viewer should care.

My recommended production principle is:

Narration tells the story. Visuals explain the story. Animation reveals what the viewer cannot otherwise see. Sound makes the viewer feel the story.

We should retain the existing Python, FFmpeg, Pillow, Chromium, GPU, TTS and LLM infrastructure. A completely new production system is unnecessary.

All numerical design targets below are proposed pilot specifications, not guaranteed YouTube retention formulas.

1. Per-niche visual format
Agree — redesign required

Each channel must have its own recognizable visual identity. Viewers should eventually recognize the channel even without seeing its logo.

A. Starward Explained — Space & Astronomy

Signature style: Cinematic Scientific Visualization

Visual direction references only; these are not approved production assets.

The viewer should feel as if they are watching a scientific expedition through the universe.

Parameter

	

Specification




Illustration style

	

Semi-realistic scientific cinematic art




Background

	

Deep midnight navy




Primary accent

	

Solar gold




Secondary accents

	

Blue and violet




Shots per minute

	

6–8




Typical shot duration

	

7–10 seconds




New generated images

	

10 per video




Signature element

	

Animated scientific scale simulator

Recommended visual screen-time distribution

Generated illustrations

25%

Code-generated animations

60%

NASA / licensed archival images

15%

For example, when explaining what would happen if Earth stopped rotating, the visuals should demonstrate rotation, atmospheric movement, relative speeds and consequences rather than displaying unrelated pictures of Earth.

Avoid: random galaxies, scientifically inaccurate AI planets, excessive lens flare, continuous star-field movement and decorative animations that explain nothing.

B. Chronicle Lane — History

Signature style: The Living Illustrated History Book

Visual direction references for illustration, cartography and archival presentation.

The viewer should feel as if a history book has come alive, with places, people, decisions and consequences unfolding in front of them.

Parameter

	

Specification




Illustration style

	

Textured editorial historical painting




Background

	

Dark earthy brown




Primary accent

	

Antique gold




Secondary accents

	

Terracotta and parchment




Shots per minute

	

6–8




Typical shot duration

	

7–10 seconds




New generated images

	

12 per video




Signature element

	

Animated historical atlas

Recommended visual screen-time distribution

Generated historical illustrations

30%

Animated maps, timelines and diagrams

45%

Licensed historical archives

25%

For example, a documentary about the Industrial Revolution should establish how people lived before industrialization, demonstrate changing production methods, show the expansion of cities and explain the consequences for society.

Avoid: inaccurate historical flags, modern objects in ancient settings, invented documentary photographs, inconsistent recurring characters and presenting AI reconstructions as genuine historical evidence.

C. World Mechanisms — Geography, Trade & Infrastructure

Signature style: Animated Global Systems Documentary

Visual direction references for infrastructure and systems explanation.

This channel should make complicated global systems understandable to an ordinary person.

Parameter

	

Specification




Illustration style

	

Isometric editorial vector art




Background

	

Dark ocean teal




Primary accent

	

Turquoise




Secondary accents

	

Sky blue and yellow




Shots per minute

	

7–9




Typical shot duration

	

6–9 seconds




New generated images

	

8 per video




Signature element

	

Animated global impact simulator

Recommended visual screen-time distribution

Generated illustrations

15%

Code-generated systems animations

75%

Licensed real-world photography

10%

For example, a documentary about why the Suez Canal matters should animate the normal trade route, the alternative route, additional distance, shipping time and economic consequences using verified figures.

Avoid: generic business stock footage, random container ships, excessive numbers on screen, unnecessary 3D effects and graphs without meaningful comparisons.

Image generation budget

The attached specification estimates 20–40 image generations per night across all three channels. The pipeline should therefore be designed around the lower end, rather than depending on maximum capacity.

Weekly image budget simulator
Assuming seven available production nights and 10, 12 and 8 new illustrations per space, history and world video respectively.

Images generated per night

20

10
20
30
40
Weekly videos per channel
4
5
7
Images required
120
Generation capacity
140
Total weekly videos
12
Remaining capacity
20
Budget utilization

86%

The proposed image budget fits the selected capacity before accounting for failed generations and retries.

At the starting cadence, approximately 120 new illustrations per week are required.

All remaining visuals should come from reusable procedural animation engines, channel-specific asset libraries and verified archival material.

This provides much greater visual variety without proportionally increasing image-generation cost.

2. 2.5D parallax animation
Agree — selectively, not on every image

2.5D parallax is worth implementing because it makes a still illustration feel like a designed documentary shot rather than a slideshow.

However, generating three separate images for every scene would consume too much of the available budget.

Separating the image into depth layers creates relative movement during a virtual camera move.
Exact camera specification

Parameter

	

Recommended value




Resolution

	

1920 × 1080




Frame rate

	

30 FPS




Normal shot length

	

7–10 seconds




Hero shot length

	

10–14 seconds




Starting zoom

	

103%




Ending zoom

	

109%




Average zoom speed

	

0.75 percentage points/sec over 8 seconds




Background movement

	

0.3–0.6% of frame width




Midground movement

	

0.8–1.5% of frame width




Foreground movement

	

1.5–2.5% of frame width




Layer overscan

	

Start at 12%; increase if necessary




Easing

	

Smoothstep or restrained ease-in-out




Camera rotation

	

Disabled by default




Dissolve transition

	

200–350 ms when motivated

Interactive parallax demonstration
Camera position

3.2 / 8.0 sec

Drag the slider to see the foreground move slightly faster than the distant objects.
Recommended implementation

Use three quality levels:

Level

	

Technique

	

Target share of illustrated shots




L1

	

Single-image cinematic pan or zoom

	

50%




L2

	

Two-layer subject/background separation

	

35%




L3

	

Three-layer depth parallax

	

15%

Generate one complete illustration, then attempt local subject segmentation or depth estimation using an appropriately licensed model.

Only generate separate layers for exceptionally important hero shots, within the existing image budget.

If segmentation creates visible halos, duplicated edges, distorted objects or missing backgrounds, automatically fall back to L1.

Important: Motion should reveal information or establish depth. Applying movement to everything is not cinematic direction.

3. Code-drawn signature animation engines
Strongly agree — highest development priority

This is where I would invest most of Claude Code's development effort. These engines can be reused indefinitely without additional image-generation costs, while the actual explanatory content changes for every video.

Starward Explained
Example: a scale comparison using approximately proportional planetary diameters.

Animation engine

	

What it explains

	

Required script data




scale_comparison

	

Sizes, distances, masses

	

Objects, values, units, scale mode, sources




orbital_simulator

	

Orbits, rotation, planetary motion

	

Bodies, periods, parameters, reference frame




scientific_cutaway

	

Planetary layers, stars, internal structures

	

Layers, dimensions, labels, process sequence




cosmic_timeline

	

Evolution of stars and the universe

	

Events, dates or ages, uncertainty ranges

The renderer must distinguish physically proportional visuals from conceptual diagrams. Label exaggerated or non-proportional graphics as such.

Chronicle Lane
Conceptual historical atlas with changing territories and an integrated timeline. Not an actual historical map.

Animation engine

	

What it explains

	

Required script data




historical_atlas

	

Territorial and political changes

	

Date, verified geometry IDs, regions, labels




event_timeline

	

Chronology and cause-and-effect

	

Dates, events, relationships, sources




before_after

	

Social, geographical or technological change

	

Two historical states, comparisons




historical_network

	

Trade, migration, political relationships

	

Entities, connections, dates, evidence

Do not ask the LLM or image generator to invent geographic boundaries. The LLM should reference validated historical datasets, and Python should render the corresponding geometry.

If reliable historical boundary data is unavailable, use approximate regions with clear labels or a timeline instead.

World Mechanisms
Example of a reusable supply-chain flow animation.

Animation engine

	

What it explains

	

Required script data




route_comparison

	

Shipping routes, transport, geography

	

Geographic paths, distance, time, assumptions




system_flow

	

Supply chains, energy, economic systems

	

Nodes, links, sequence, quantities




infrastructure_cutaway

	

Ports, dams, bridges, factories

	

Components, functions, processes




impact_simulator

	

How one change affects an entire system

	

Baseline, changed variables, calculation rules

Calculations should be performed by Python using validated inputs, rather than relying on arithmetic generated by an LLM.

Common rendering architecture
Grounded documentary script
Structured visual instructions
Data and asset validation
Visual type
SVG / Canvas animation
Illustration and parallax
Licensed archival asset
Frame renderer
FFmpeg composition
Visual and factual QA
Final video

I recommend building three signature engines first, one per channel, rather than developing all 12 templates simultaneously.

Use a shared rendering framework with niche-specific palettes, labels and data. Reuse the engine, not the actual story.

4. Kinetic typography and captions
Disagree with permanent word-by-word captions on long-form

Full animated captions are useful in some short-form formats. For an educational documentary, they can compete with the maps, diagrams and illustrations viewers need to understand.

Multimedia learning research supports relevant graphics, synchronized narration and selective visual cues rather than unnecessary duplication of information. However, this research does not establish that removing burned-in captions will necessarily improve YouTube retention. That must be tested. 
Cambridge University Press & Assessment
+1

Recommended long-form typography
Example composition: one visual subject, one key message, minimal competing information.

Element

	

Size at 1080p

	

Display rule




Chapter heading

	

76–92 px

	

3–5 seconds




Main key line

	

56–72 px

	

3–8 words




Important number

	

90–140 px

	

One focal number




Diagram labels

	

32–42 px

	

Near relevant object




Source or illustration label

	

26–30 px

	

Readable and unobtrusive




Optional full subtitles

	

42–54 px

	

Maximum two lines

Use one font family per channel, a maximum of three font weights and approximately 7% horizontal safe margins. Avoid using more than two accent colors simultaneously.

Long-form policy: Show a selective key line approximately every 20–35 seconds, synchronized with the narration. Keep full, accurate, selectable subtitles available using SRT or WebVTT.

Shorts policy: Retain burned-in captions by default, but use short phrases of 3–6 words rather than rapidly flashing every individual word. Respect the vertical platform interface safe zones.

After sufficient views, compare retention between two long-form treatments: selective text with optional subtitles, and restrained full burned-in captions. Do not judge the result from a single video.

5. Story structure and retention
Agree — redesign the script-generation prompt

The existing 20–24 scenes of 60–80 words can remain. However, a scene must no longer mean one paragraph with one photograph. Each scene should contain approximately 3–4 individually directed visual shots.

The writer must behave like a documentary storyteller rather than a Wikipedia article summarizer.

Master beat sheet — 10-minute documentary
Proposed distribution of a 600-second documentary

0:00–0:30

Cold-open hook

Surprise, stakes and the central question

0:30–1:30

Foundation

Give the viewer the minimum required context

1:30–3:00

First discovery

Deliver the first meaningful answer

3:00–4:45

Deeper explanation

Reveal the underlying mechanism

4:45–6:30

Unexpected complication

Challenge the viewer's existing understanding

6:30–8:00

Consequences

Show why the subject matters

8:00–9:30

Main payoff

Resolve the central question

9:30–10:00

Conclusion

Memorable insight and a brief closing

Scale this structure to the actual video duration, but preserve the first 30-second hook.

First 30 seconds — mandatory rules

Time

	

Narration objective

	

Visual objective




0–5 sec

	

Establish a surprising fact or compelling question

	

Strong hero visual




5–15 sec

	

Explain why it matters

	

Demonstration or comparison




15–25 sec

	

Introduce the central mystery

	

Reveal a contradiction or missing piece




25–30 sec

	

Establish the direction of the story

	

Transition into the first chapter

No channel introduction, logo animation, subscription request or generic welcome before the hook.

YouTube specifically recommends improving the opening 30 seconds, matching the expectations created by the thumbnail and title, and bringing compelling material forward in the video. 
YouTube Help

Example hooks by niche

Starward Explained

"If the Sun suddenly disappeared, Earth wouldn't know immediately. For roughly eight minutes, sunlight would continue to reach us. But what would happen to Earth's orbit?"

Chronicle Lane

"For centuries, Rome controlled an enormous empire. Yet one of the greatest mysteries isn't how it became so powerful. It's why that power eventually fractured."

World Mechanisms

"Imagine a container travelling from Asia to Europe. One geographical passage can determine whether it arrives on schedule or spends thousands of additional kilometres at sea. Why is that passage so important?"

These are illustrative script treatments, not fact-checked production scripts.

Mandatory instructions for the script LLM

The writer must:

Establish one central question and one clear educational promise.

Introduce a meaningful new discovery or development every 45–90 seconds.

Maintain no more than two unresolved narrative questions simultaneously.

Resolve earlier questions before introducing unnecessary new ones.

Use causal explanations, comparisons and relatable examples rather than disconnected facts.

Write visual instructions for every narration beat.

Never invent numerical data, historical boundaries, quotations or source references.

Ensure every important question introduced in the hook receives a genuine payoff.

Avoid repetitive phrases such as "But wait," "What happened next will shock you," and artificial suspense.

Produce 1,250–1,800 words, targeting 145–155 spoken words per minute.

Proposed structured scene output

Claude Code should extend the existing scene schema to support shot-level direction.

The following is a schema illustration, not a complete production scene:

JSON
{
  "scene_id": 7,
  "chapter_id": 2,
  "story_function": "mechanism_reveal",
  "narration": "...",
  "viewer_takeaway": "...",
  "target_duration_sec": 26,
  "claim_ids": ["C014", "C015"],
  "open_loop": {
    "opens": [],
    "resolves": ["L002"]
  },
  "shots": [
    {
      "shot_id": "7A",
      "visual_type": "illustration",
      "duration_sec": 8,
      "visual_intent": "...",
      "image_prompt": "...",
      "camera": {
        "type": "parallax",
        "zoom_start": 1.03,
        "zoom_end": 1.09
      },
      "key_text": null
    },
    {
      "shot_id": "7B",
      "visual_type": "scale_comparison",
      "duration_sec": 10,
      "data_ref": "D007",
      "key_text": "Compare the scale",
      "sync_phrase": "..."
    },
    {
      "shot_id": "7C",
      "visual_type": "diagram",
      "duration_sec": 8,
      "data_ref": "D008",
      "key_text": null
    }
  ],
  "audio": {
    "mood": "discovery",
    "transition": "subtle",
    "pause_after_sec": 0.3
  }
}

Final shot durations must be recalculated from actual TTS and faster-whisper narration timings.

Maintain a separate evidence registry containing each material claim, its supporting source, relevant excerpt, verification status and uncertainty.

Critical: If the script cannot provide verified data for a map, comparison or simulation, the renderer must not fabricate it.

6. Sound design at near-zero cost
Agree — audio deserves its own production engine

A video with excellent visuals can still feel cheap if the narration is monotonous and the soundscape never changes.

The objective is not to add background music everywhere. It is to create atmosphere, emphasis, transitions and emotional rhythm.

Channel-specific sound identity

Channel

	

Background atmosphere

	

Supporting sounds




Starward Explained

	

Soft synthesized ambient textures

	

Low pulses, restrained swells




Chronicle Lane

	

Warm, minimal atmospheric textures

	

Subtle paper, page and environmental sounds




World Mechanisms

	

Clean rhythmic electronic ambience

	

Map cues, mechanical and data sounds

Generate these procedurally using Python and FFmpeg, with original oscillators, filtered noise, envelopes and layered textures.

Do not represent atmospheric space sound effects as actual recorded sounds travelling through a vacuum.

Exact audio specification
Audio mixing targets
Proposed integrated loudness for individual stems and the final video.

Narration stem

-16 LUFS-I

Ambient bed

-30 LUFS-I

Final master

-14 LUFS-I

-40 LUFS
-20 LUFS
0 LUFS

Audio parameter

	

Target




Narration loudness

	

−16 LUFS-I ±1




Ambient bed

	

−32 to −28 LUFS-I




Final mixed audio

	

−14 LUFS-I ±1




Maximum true peak

	

−1.5 dBTP




Sample rate

	

48 kHz




Normal speaking speed

	

145–155 WPM




Important dramatic pause

	

200–450 ms




Major chapter sound transition

	

Approximately every 60–120 sec




Background ducking during narration

	

3–6 dB if necessary

These are mixing targets, not mandatory YouTube loudness requirements.

Use a subtle sound cue when a significant label, comparison or event is revealed. Do not add a whoosh on every shot change.

I would start with 4–6 original ambience presets and 10–15 restrained sound-effect presets per channel. Recombine them according to the chapter's mood rather than using one identical soundtrack for every video.

The selected TTS voices can remain for the pilot. Verify pronunciation of technical terms, geographical names, historical figures and numerical units before composition. Also verify the applicable production-use terms of the voice services and model assets.

7. Automated visual and retention QA rubric
Agree — mandatory publishing gate

The current 12-frame QA score establishes an important baseline: the history channel had 5/12 relevant frames, while space and world had 6/12 each, before the relevance correction.

However, on-topic imagery alone is not a sufficient quality test.

The new QA system should score storytelling, educational value, visual direction, factual accuracy and production quality.

Pre-publish quality scorecard
Production quality score
0/100
Not approved

1. Visual relevance

≥10/12 sampled frames relevant; ≥95% of all shots relevant

Mandatory gate

2. Opening quality

Central question established within 5 sec; no irrelevant introduction

3. Visual pacing

6–9 shots/minute; no static unchanging composition beyond 12 sec

4. Original explanation

Code-generated explanatory visuals meet niche target within 10 percentage points

5. Signature animation

At least 4 meaningful uses and at least one per main explanatory chapter

6. Narrative completeness

All central questions resolved; meaningful progression every 45–90 sec

7. Text readability

No clipped, overlapping or unreadable text; subtitles correctly timed

Mandatory gate

8. Factual integrity

100% of material claims supported; no unresolved material contradictions

Mandatory gate

9. Audio quality

Master −14 ±1 LUFS-I; true peak ≤−1.5 dBTP; no intelligibility problems

Mandatory gate

10. Originality and rights

Complete asset provenance, licence obligations and applicable AI disclosure

Mandatory gate

Minimum score: 90/100 and all mandatory gates passed.

Reset

A long animation may exceed 12 seconds if meaningful information continues to develop within it. The rule is intended to prevent stagnant visuals, not force unnecessary cuts.

What Claude Code can verify automatically

Check

	

Verification method




Shot count and duration

	

Timeline manifest




Visual change frequency

	

Frame similarity and animation event logs




Text clipping

	

Chromium bounding boxes and OCR where necessary




Black frames

	

FFmpeg analysis




Audio loudness

	

FFmpeg ebur128 / loudnorm




Narration alignment

	

faster-whisper timestamps




Repeated assets

	

Perceptual hashes and asset history




Semantic relevance

	

Visual model with narration context




Factual support

	

Claim-to-source verification




Licensing

	

Asset provenance manifest

Semantic relevance, historical accuracy and creative quality cannot be reliably established using numerical rules alone.

Keep the 12-frame contact sheet, but add a dedicated first-30-second storyboard and representative frames from every shot. For the initial pilots, a human should watch at least one complete video per channel before unattended publishing is enabled.

Post-publishing performance targets

These are the existing project's proposed pilot thresholds, which I agree with as initial decision rules.

Impressions CTR
≥4%
30-sec retention
≥65%
Average viewed
≥35%

For a 10-minute video, 35% average percentage viewed represents 3 minutes and 30 seconds of average watch time.

Do not increase publishing frequency just because the rendering pipeline has spare capacity. Increase it only after actual audience performance supports the decision.

YouTube's retention report identifies opening performance, stronger segments, rewatch spikes and abandonment dips. Those metrics should become feedback for the next documentary scripts. 
YouTube Help

8. Important production and compliance corrections

Although not explicitly part of the seven-point agenda, I found four issues that should be resolved before unattended production.

Issue

	

Required correction




ChatGPT browser automation

	

OpenAI's consumer terms restrict automated extraction of output. Use permitted integrations, an authorized API or manually staged generated assets rather than unattended browser scraping. API usage may introduce separate costs. 
OpenAI




Wikipedia-only grounding

	

Add at least one independent, authoritative source for each documentary and additional sources where its material claims require them.




Image credits capped at 900 characters

	

Never truncate legally required attribution. Preserve the complete asset-credit manifest and provide attribution in a licence-compliant manner.




AI historical reconstructions

	

Label reconstructions clearly and apply YouTube's AI-content disclosure requirements when realistic synthetic material requires disclosure. 
YouTube Help

YouTube's monetization policy also excludes generic, repetitive mass-produced content that lacks sufficient original value. Building original animation engines helps address this risk, but it does not automatically guarantee monetization eligibility. 
YouTube Help
+1

The appropriate solution is to make the production process reusable while making the documentary itself original.

9. Recommended implementation sequence for Claude Code

I propose calling this upgrade v3-CL.3 — Documentary Visual Engine.

01

Scene and shot direction

P0

Extend the current schema with visual beats, camera instructions, story functions and source references.

02

Shared rendering engine

P0

Implement deterministic SVG/Canvas rendering, typography, animation timing and channel palettes.

03

Three signature engines

P0

Build space scale comparisons, history animated atlas and world systems flow diagrams.

04

Illustration asset pipeline

P1

Add reusable asset libraries, provenance tracking, two-layer parallax and safe visual fallbacks.

05

Sound and narration engine

P1

Implement procedural soundscapes, voice normalization, mixing and pronunciation checks.

06

Production quality gates

P1

Extend existing fact-checking, relevance and video QA without duplicating working functionality.

07

Pilot documentaries

P2

Render three videos per channel and compare them against the existing visual pipeline.

08

Analytics feedback

P2

Use real CTR, retention dips, viewing duration and subscriber conversion to improve subsequent scripts.

Keep ToolDojo's existing default behavior unchanged. All new visual functionality should be enabled through the clone-specific configuration overlays.

For every rendering upgrade, Claude Code should verify that the actual encoded video duration matches the planned timeline, including transitions. This is especially important because the supplied specification describes a previous color-metadata mismatch that shortened an intended 540-second composition to 247 seconds.

10. Final decision summary

Agenda

	

Verdict




1. Niche-specific visual direction

	

Agreed




2. Automated 2.5D parallax

	

Agreed selectively




3. Signature animation engines

	

Agreed — priority




4. Full burned-in captions

	

Change required




5. Documentary storytelling

	

Agreed — priority




6. Procedural sound design

	

Agreed




7. Pre-publish quality rubric

	

Agreed

Points still open

Actual image-generation capacity and a compliant asset-acquisition workflow.

Local depth-separation model selection, licensing and performance.

Availability of sufficiently accurate historical map datasets.

Independent source integration and full-narration fact-checking.

Real audience-retention results for the proposed visual formats.

Standalone Shorts with their own storytelling structure.

Rendering speed, GPU utilization and overnight production capacity.

Existing unresolved channel-handle availability and space live-stream RTMP implementation.

Review limitation: This is a visual-direction and architecture review based on the supplied project specification. I have not inspected the repository itself, executed the rendering pipeline or measured the proposed designs against real viewers. The visual ratios, timing rules, image budgets and QA thresholds are my proposed starting decisions for the pilot.

Final recommendation

Do not build three automated channels that merely publish videos.

Build three automated documentary studios.

Starward Explained

Make the universe understandable.

Chronicle Lane

Make history come alive.

World Mechanisms

Make complex systems simple.

The biggest competitive advantage will not be AI-generated images or publishing frequency. It will be the ability to explain something complicated so clearly and interestingly that the viewer wants to watch another video.

APPROVED FOR PILOT DEVELOPMENT — with the above corrections and open points.
