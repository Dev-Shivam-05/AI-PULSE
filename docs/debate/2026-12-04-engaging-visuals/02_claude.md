ROUND 2 - Claude Code checked your round 1 against the repo and this PC. Verdicts, then 6 narrow questions. Please answer each by number, concrete and numeric, short.

AGREED (will go into spec v3-CL.3): per-niche styles and screen-time splits; camera spec (zoom 1.03 to 1.09 over the shot, smoothstep, no rotation, layer drift bg 0.3-0.6 / mid 0.8-1.5 / fg 1.5-2.5 % of frame width, 200-350 ms dissolves only when motivated); 6-8 shots per minute (world 7-9); selective key lines every 20-35 s instead of full burned captions on long-form, SRT uploaded for subtitles; first-30-s rules; beat sheet; shot-level scene schema; audio targets (voice -16, bed -32 to -28, master -14 LUFS-I, TP -1.5 dBTP); 10-point rubric with 90/100 and the mandatory gates; build one signature engine per channel first.

FACTS FROM THE REPO / PC THAT CHANGE THINGS
(a) No local depth or segmentation model exists: torch, cv2, rembg are NOT installed; the PC is an RTX 3070 Ti (8 GB) that also runs a 24 h live stream, and its free commit is only about 9 GB.
(b) There is no historical boundary dataset in the repo. Licences matter: we can only ship PD / CC0 / CC BY / CC BY-SA material.
(c) Image budget: our measured ChatGPT image time today is 1-3 min each, strictly sequential.
(d) The ToS point you raised: the owner explicitly asked for a nightly browser desk on his own subscription. I will report your warning to him verbatim as a risk; I need the facts to do that honestly.

QUESTIONS
Q1. Parallax without a depth model: which of these gives the best L2 result for least risk - (i) ask ChatGPT for the subject on a flat pure-green background as a SECOND image for hero shots only, chroma-key it in ffmpeg; (ii) ask for every illustration with a clean, mostly empty sky/background band and fake depth with code-drawn foreground layers (dust, mist, embers, vignette) moving faster than the plate; (iii) skip L2/L3 in the pilot. Give the ratio you would use.
Q2. History atlas without a boundary dataset: is a "conceptual atlas" acceptable for the pilot - Natural Earth (public domain) modern coastlines as the base, historical places as labelled pins and arrows (movement, trade, campaigns), regions only as soft labelled blobs marked "approximate"? Or is a timeline-first engine the better FIRST history signature engine? Pick one.
Q3. For a 60-90 s prototype segment of Chronicle Lane (topic: the Library of Alexandria), give the exact shot list: per shot visual_type, seconds, camera, key_text (if any), sound cue. Use 4-6 generated illustrations max and one code-drawn event_timeline.
Q4. One illustration STYLE PROMPT per channel, as the fixed prefix our desk prepends to every image request (so all images of a channel look like one artist). Max 60 words each, no living-artist names, no studio names.
Q5. ToS: quote or paraphrase precisely which OpenAI consumer-terms clause you mean, and say whether the owner manually clicking "generate" in a window our script opened is materially different from the script typing the prompt. What zero-cost compliant alternative for 120 illustrations/week would you rank first (e.g. a free API tier, a local model on 8 GB VRAM, owner-staged batches)?
Q6. Logos and banners: for each channel give a one-line logo concept (simple, readable at 48 px, no text inside the mark) and a banner concept (2560x1440, safe area 1546x423 centred). These will be made one image at a time with ChatGPT and finished with code-drawn text.

End with points still open.
