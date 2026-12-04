ChatGPT said:
Round 2 — Final Technical Decisions for v3-CL.3
Q1. Parallax without a depth model

Decision: Option (ii) as default, option (i) experimentally.

Given the 8 GB VRAM, existing live stream and limited free system memory, do not install a depth-estimation stack for the pilot.

Technique

	

Ratio




L1 — Standard cinematic pan/zoom

	

75%




L2 simulated — Code-drawn atmospheric layers

	

20%




L2 genuine — Green-screen subject separation

	

5%




L3 — Three-layer depth separation

	

0%

For a 10-minute video, use a maximum of one additional green-screen generation, counted within the image budget.

Atmospheric layer specification:

Duration: 7–10 seconds.

Opacity: 4–12%.

Foreground drift: 1.5–2.5% of frame width.

Background zoom: 1.03 → 1.09.

Maximum two atmospheric layers simultaneously.

Use dust for history, subtle particles for space and foreground silhouettes for world. Atmospheric overlays simulate depth; they are not genuine subject parallax.

If chroma-keying produces visible green spill, bad edges or mismatched lighting, fall back to L1.

No additional ML dependencies for the pilot.

Q2. History signature engine without historical boundaries

Decision: Build event_timeline first.

A conceptual atlas is acceptable, but timelines offer greater historical reliability and wider topic coverage with fewer data dependencies.

Timeline specification:

Parameter

	

Value




Events per animation

	

3–5




Duration

	

10–15 seconds




Event reveal interval

	

2–3 seconds




Camera

	

Horizontal timeline tracking




Confirmed event

	

Solid gold marker




Disputed event

	

Dashed amber marker

Build the conceptual atlas second, using Natural Earth's public-domain coastline data. 
naturalearthdata.com

Disable modern political boundaries and label approximate historical regions clearly. Do not generate territorial boundaries from LLM guesses.

Q3. Library of Alexandria — prototype segment

Duration: 80 seconds. Nine shots. Five generated illustrations. One timeline animation.

Narrative premise: Was the world's most famous ancient library really destroyed in a single fire?

Time

	

Visual type / subject

	

Camera

	

Key text

	

Sound cue




0–8s

	

Illustration A: Ancient library interior

	

Push 1.03→1.09

	

Lost forever?

	

Low ambient swell




8–16s

	

Illustration B: Alexandria harbour

	

Horizontal pan 3%

	

—

	

Distant harbour ambience




16–25s

	

Illustration C: Scholars copying scrolls

	

Push 1.03→1.09

	

3rd century BCE

	

Papyrus rustle




25–34s

	

Illustration A: Alternate shelf crop

	

Pull 1.09→1.03

	

—

	

Soft room ambience




34–43s

	

Illustration D: Smoke above ancient harbour

	

Push with foreground haze

	

48 BCE

	

Low atmospheric pulse




43–55s

	

event_timeline

	

Track across three events

	

What do we actually know?

	

Three soft ticks




55–63s

	

Illustration E: Serapeum exterior

	

Pan 2%

	

—

	

Subtle wind




63–72s

	

Illustration C: Close crop of manuscripts

	

Push 1.03→1.09

	

—

	

Paper rustle




72–80s

	

Illustration A: Alternate wide crop

	

Slow pullback

	

The exact fate remains uncertain

	

Ambient fade

Event timeline — Shot 6
Illustrative event sequence — spacing is not proportional to elapsed time.

Render at 1080p30: exactly 2,400 frames, including transitions. Target narration: 190–200 words.

Historical safeguard: The harbour fire and the destruction of the Serapeum are documented events, but their precise relationship to the disappearance of the original library remains disputed. Label generated scenes as historical reconstructions. 
OpenLearn - Open University
+2

Q4. Fixed illustration style prompts

Store these as illustration_style_prefix in each channel configuration.

Starward Explained

Cinematic scientific editorial illustration, semi-realistic astronomical forms, deep midnight navy, restrained solar gold, cobalt blue and violet accents. Physically plausible lighting, precise subject geometry, dramatic scale, clean silhouettes, subtle atmospheric depth, generous negative space, widescreen 16:9 composition. Scientifically credible, sophisticated, no text, logos, borders, excessive lens flare or decorative clutter.

Copy prompt

Chronicle Lane

Hand-painted historical editorial illustration, textured pigments on aged parchment, realistic proportions, warm antique gold, terracotta and muted earthy browns. Restrained brushwork, cinematic natural lighting, historically appropriate architecture, clothing and objects, distinct foreground and background, widescreen 16:9 composition. Museum-quality visual reconstruction, no modern objects, text, logos, borders or fantasy exaggeration.

Copy prompt

World Mechanisms

Premium isometric editorial vector illustration, consistent 30-degree perspective, simplified realistic infrastructure, clean geometric shapes, dark ocean teal background, turquoise, sky blue and restrained yellow accents. Clear functional relationships, subtle directional shadows, precise silhouettes, generous negative space, widescreen 16:9 composition. Intelligent systems visualization, no text, logos, borders, unnecessary gradients or decorative clutter.

Copy prompt

All three prefixes are under 60 words. Append the shot-specific subject, historical period or scientific requirements afterward.

Q5. OpenAI Terms of Use and compliant image production

The official OpenAI Terms of Use, effective January 1, 2026, state under Using Our Services — What you cannot do:

Automatically or programmatically extract data or Output (defined below).

The terms also prohibit circumventing rate limits, restrictions and protective measures. 
OpenAI

Workflow

	

Assessment




Script opens Chrome; owner manually enters prompt, generates and saves

	

Lower risk; ordinary manual use




Script types prompt; owner manually generates and saves

	

Automated input is not expressly prohibited by the quoted extraction clause alone; compliance is not confirmed




Owner clicks generate; script automatically extracts output

	

Manual clicking does not remove the extraction restriction




Fully unattended browser generation and extraction

	

Not recommended under consumer terms




Authorized API with permitted usage

	

Appropriate automation route

Recommended alternatives, ranked

Rank

	

Method

	

Verdict




1

	

Owner-staged image batches

	

Best immediate option




2

	

Commercially permitted local image model

	

Benchmark before adoption




3

	

Authorized free image-generation API

	

Verify actual quota and commercial terms

At the measured 1–3 minutes per illustration:

Weekly requirement
120
images
Generation time
2–6 hrs
per week
Daily allocation
20
images × 6 days

These figures exclude retries and manual handling.

Recommended architecture:

Prompt queue → Owner-generated assets → Local inbox folder → Automated validation → Rendering

Everything after manual asset acquisition can be unattended.

I would not install a local diffusion model on the production PC until its impact on the existing live stream has been measured. No verified free API quota currently forms part of this recommendation.

Q6. Logos and banners

Starward Explained

Chronicle Lane

World Mechanisms

Concept sketches for the three logo marks.

Channel

	

Logo concept

	

Banner concept




Starward Explained

	

Gold planet with a blue orbital ring

	

Planetary horizon, distant galaxies and scientific orbital lines




Chronicle Lane

	

Open antique book in gold outline

	

Ancient architecture, parchment textures and historical timeline fragments




World Mechanisms

	

Turquoise globe with a yellow route arrow

	

Interconnected ports, railways, cities and global trade routes

Banner layout specification

Logo master: 1024×1024, vector-traced for clean scaling, tested at 48×48.

Banner title: 100–120 px; tagline: 44–52 px.

Generate artwork without text; add all typography through code.

Keep essential branding within the centred safe area.

Points still open

Benchmark green-screen compositing before enabling genuine L2.

Validate historical sources for the timeline engine.

Render and review the 80-second Chronicle Lane prototype.

Confirm owner approval of the image-acquisition workflow and consumer-terms risk.

Benchmark local image generation without interrupting the live stream.

Verify channel-name, logo and trademark availability.

Validate real audience retention after publication.

Review limitation: The numerical settings are proposed engineering targets. I have not independently benchmarked the PC or executed the repository.

APPROVED FOR v3-CL.3 PILOT IMPLEMENTATION. No fundamental architectural disagreement remains.
