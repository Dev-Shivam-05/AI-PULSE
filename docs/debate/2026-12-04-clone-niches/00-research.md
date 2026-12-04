# Clone-channel niche research (2026-12-04)

Goal: pick 2-3 niches for new faceless channels cloned from the AI Pulse / ToolDojo stack
(LLM script -> TTS -> stock/generated visuals -> long-form + Shorts + unattended 24/7 live board)
that can reach YPP fastest without tripping the inauthentic-content / reused-content policies.

**How to read the numbers**
- Searches/mo, competition (0-100, lower is easier) and overall (0-100, higher is better) are vidIQ
  `keyword_research` estimates for the seed phrase, pulled today. They are global and all-language;
  the top search markets for almost every seed are PK / IN / NG / VN, with US at 8-15%. High search
  volume does not mean high-RPM viewers.
- "Breakout" = vidIQ outlier score: the video's views divided by its channel's typical video. All outlier
  rows below are channels under 50K subs, English titles, published in the last 6 months.
- Channel AGE could not be pulled: vidIQ credits ran out before the `channel_search` calls (see Caveats).
  "Young" below means "small channel with a 2026 breakout video", not a verified creation date.
- RPM ranges are third-party estimates. YouTube publishes no niche RPM table. Two sources disagree
  a lot and both are quoted:
  - [1of10, Aug 2026]: rate bands, "directional, majority-US audience".
  - [AIR, Jul 2026]: medians measured from 300 managed channels' Analytics, May 2025-May 2026.

---

## Ranked top 5

| # | Niche (channel angle) | vidIQ seed: searches/mo · comp · overall | Outlier proof (small channels, 2026) | Long-form RPM (est.) | Shorts fit | 24/7 live fit | Policy risk | Fastest YPP route |
|---|---|---|---|---|---|---|---|---|
| 1 | **Space / astronomy science explainers** (incl. 1-3 h "fall asleep to the universe" docs) | "space documentary" 1.05M · 60 · 70; "space documentary sleep" 100.8K · 46 · 67 (**+134%**); "deep space documentary" 34.4K · 42 · 64 (+50%); "universe" 13.3M · 59 · 77 | Paleora (29.2K subs): 552.9K views, **87x**; CM Vox & Vision (44.6K): 82x; Magnetic Space (12.3K): 7.5K views on 3.5 h | Education & Science: **$10.22 median** [AIR]; education/explainers $3-7 [1of10] | High (scale/"what if" Shorts) | **Best of all.** Live NASA/NOAA data: ISS position, near-Earth asteroid passes, solar wind/Kp, launch countdowns, "sky tonight". Data changes continuously, so the stream is never a loop | **Low-med.** NASA/ESA imagery is mostly public domain, so visuals are real and not reused clips. Risk: same template every video | Long sleep docs (huge watch time per view) + archived live sessions |
| 2 | **History documentary storytelling** (incl. "history for sleep") | "history documentary" **5.70M · 53 · 79** (best overall score measured); "ancient history documentary" 393K · 47 · 71; "medieval history documentary" 47.9K · 48 · 63 (US/GB/CA top markets) | Old History Nights (8.2K): 29K views, 4.6x (AI-labeled); Pillows of the Past (19.6K): 7.3K views on 4 h, 5.4x; Sleepy Facts TV (45 subs): 25x | Education band $3-7 [1of10] to ~$10 [AIR Education & Science]; one creator self-reported $6.80 (vendor case study) | Medium | Medium. "On this day in history" timeline board, rotating date-driven events. Weaker than space: the data is not live | **Medium.** Sleep-history is filling with AI-labeled channels, the exact "templated storyline" pattern. Visuals: Wikimedia/public-domain art and maps | 2-4 h sleep docs: 1K views at ~30 min avg ≈ 500 watch hours |
| 3 | **Personal finance / money explainers** (how money works, not advice) | "personal finance" 3.19M · 56 · 76; "personal finance tips" 142.5K · 48 · 67 (-44%); "personal finance 101" 7.7K · 44 · 57 (+86%) | Money Theory Lab (8.4K): "Zero-Based Budgeting Explained" 13.3K views, **554x** (AI-labeled); Mini Majors 101 (1.1K): 13x; InvestingFlix (860): 20x | **Highest band:** finance & investing $8-20 [1of10]; personal finance CPM $15-25 [Virlo via OutlierKit]; BUT AIR measured median $2.01 (only 3 channels) | Medium-high (text-on-screen finance Shorts earn $0.15-0.45 per 1K [virvid, vendor]) | Good. Markets/macro board: indices, rates, FX, CPI calendar, mortgage rates (FRED, ECB, delayed quotes). Watch real-time exchange-data licensing | **High (YMYL).** The July 2026 clarification names an "AI 'podcast host' giving financial tips" as demonetizable. Must be explainer framing with sources, no AI-expert persona | Long-form explainers (8-20 min); Q4 RPM lift +60% [AIR] |
| 4 | **Psychology / human-behavior explainers** | "psychology facts" 1.04M · 57 · 71; "psychology facts about people" 24.2K · 35 · 65 (**+145%**); "human behaviour psychology facts" 10.2K · **21** · 67 | 20 Minute Professor (24.2K): "All of Human Psychology Explained in 20 Minutes" **827K views, 40x**; Psychology While You Sleep (6.9K): 39.8K views on 3 h; Mind Explained (2.8K): 19x | Personal development $2.50-6 [1of10] | **High** (fact Shorts) | Weak. No live data source; a quiz/poll board is the best option | **Medium.** "Dark psychology" clickbait drifts into mental-health YMYL; pop-science claims need citations | Shorts for subs + 20-min "explained" long-forms |
| 5 | **Geography / country data comparisons** | "country comparison" 158.5K · **39** · 71 (-43%); "country size comparison" 29.6K · 44 · 62 (**+145%**) | vidIQ not reached (credits ran out). Web: Geography Explained, Hindsight named as faceless examples, no verified sub counts | Travel $2-4 [1of10]; geopolitics faceless avg $10.6 (vendor audit, AutonoLab) | **Very high.** Data Shorts are the 10M-views-in-90-days route | Good. World population/births clock, live CO2 / energy-mix / flight counts, country-vs-country rotating boards built from World Bank/UN data | **Med-high.** Comparison videos built from one chart template are the definition of "generic or repetitive" | Shorts route (10M/90d); long-form ranking videos |

Not top 5, but close: **true crime** (search volume is the largest measured, but its policy, ad-suitability
and audience-RPM problems are the worst; see detail). Rejected: health/longevity, ambient/AI music,
crypto live boards, motivational/stoic, quiz-only Shorts, tech explainers (it competes with ToolDojo itself).

**Recommendation for the 2-3 clones:** #1 Space and #2 History share one sleep-doc + public-domain-visual
pipeline, and Space alone has an honest 24/7 live board. Take #3 Finance only if the owner accepts YMYL
review discipline: highest RPM, highest policy exposure.

---

## Policy baseline (applies to every niche)

- **July 15, 2025:** "repetitious content" was renamed "inauthentic content". YouTube called it a minor
  clarification. The policy applies at **channel** level, not video level.
- **Current YouTube wording** (monetization policies page, section "Generic or Repetitive Content"):
  - Not allowed:
    - "Similar or repetitive content with low educational value, commentary, narratives, or minimal variation across videos"
    - "Image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value"
    - "AI-generated content made with generic or unoriginal templates giving the impression of mass production"
  - Allowed: "Same intro and outro for your videos, but the bulk of your content is different".
- **The policy explicitly covers live streams.** The page says "video" means "Shorts, long-form videos, and live streaming".
- **Reused content** (a separate policy) bans, among others:
  - "Content that exclusively features readings of other materials you did not originally create", which kills audiobook-reading channels
  - "Collections of songs from different artists (even if you have their permission)"
- **July 2026 clarification** (Tubefilter, 2026-07-13) names three demonetizable categories:
  1. Generic/repetitive (template look).
  2. Unsatisfying/off-putting: emotionally manipulative formulas, disturbing themes without a narrative, stitched unrelated AI clips, deceptive realistic fakes.
  3. **AI personas on sensitive topics:** an AI posing as a human expert on health, legal, financial or political advice.

  AI tools and AI personas in general stay allowed.
- **Enforcement:**
  - January 2026: 16 channels with 35M subscribers and 4.7B views were terminated or wiped under this policy (Tubefilter).
  - Coverage in June 2026 says faceless human creators are collateral damage (The Next Web). The ranking system is said to lean on a visible host, so a faceless channel starts at a disadvantage.
- **What keeps a channel monetizable in this stack** (inferred from the policy wording, not a YouTube guarantee):
  - a distinct topic, structure and visual set per video
  - cited sources and real data
  - a narrative or explanation rather than a list read over stock footage
  - no AI persona posing as an expert
  - an honest AI label where visuals are synthetic
- **Live watch hours:**
  - Public, archived live streams count toward the 4,000 h once the replay is a public VOD. Unlisted, private or unarchived streams do not.
  - Shorts-feed watch time never counts toward the 4,000 h.
  - "Being live" creates no hours by itself: viewers must actually watch.
  - Per the AI Pulse CLAUDE.md, a session only reaches viewers while a broadcast is bound to the key.
  - To verify before relying on it: how YouTube archives a stream longer than 12 h. Plan sessions of 12 h or less so each one becomes a public VOD.

---

## Per-niche detail

### 1. Space / astronomy science explainers — RANK 1
- **vidIQ:**
  - "space documentary": 1,053,074/mo, comp 60, overall 70 (top markets PK 15%, VN 11%, IN 10%).
  - "space documentary sleep": 100,822/mo, comp 46, overall 67, demand **+134.4%**.
  - "space documentary 4k": 15,547/mo, comp **31**, overall 65.
  - "deep space documentary": 34,381/mo, comp 42, +49.8%.
  - Broad heads: "universe" 13.3M, "space" 30.7M, "astronomy" 958K (US 20%).
- **Outliers (under 50K subs, last 6 months):**
  - Paleora (29.2K): "The True Scale of the Universe" 552.9K views, 87x; "Cosmic Giants" 35.5K views.
  - CM Vox & Vision (44.6K): "From Earth to the Edge of the Universe" 17.1K views, 82x.
  - Magnetic Space (12.3K): 3.5 h universe story, 7.5K views, AI-labeled.
  - Cosmic Signal (6.6K): 2.6x, AI-labeled.
  - the sleepy observatory (604 subs): 1.6x on 1 h 40 m.
- **RPM:** Education & Science median $10.22 [AIR, measured]; education/explainers $3-7 [1of10, rate band].
  Expect the low end: search demand is mostly PK/IN/VN.
- **Shorts:** strong (scale comparisons, "what if" questions, today's sky).
- **24/7 live:** best of all niches. Free public sources:
  - NASA APIs: NeoWs asteroid close approaches, DONKI space-weather events, APOD
  - NOAA SWPC solar wind and Kp index
  - ISS position (open-notify / wheretheiss.at)
  - Launch Library 2 countdowns
  - "what's overhead now" sky charts

  Every refresh changes the content. It reuses the Radar Live board engine directly.
- **Policy:** low-medium.
  - NASA media is generally public domain (check ESA's per-image CC licences), so visuals are real and correctly sourced.
  - Main risk: one long-doc template repeated. Vary structure per video.
- **Automatability:** very high.
  - LLM script grounded in NASA/JPL fact sheets.
  - TTS, which works well for slow sleep narration.
  - Public-domain imagery plus generated scale cards.
  - The existing stat-card and board code applies.

### 2. History documentary storytelling — RANK 2
- **vidIQ:**
  - "history documentary": **5,703,947/mo**, comp 53, overall **79**, the highest overall score measured today.
  - "history documentaries": 564K, comp 54.
  - "ancient history documentary": 393K, comp 47, overall 71.
  - "medieval history documentary": 47.9K, comp 48. Top markets are US 20%, GB 13%, CA 13%, so a better-RPM audience.
  - "calm history documentary": under 750/mo but comp 26, a sign the sleep sub-niche is under-searched rather than saturated.
- **Outliers:**
  - Old History Nights (8.2K, GB): 29K views in 2 weeks, 4.6x, AI-labeled, 2.5 h.
  - Pillows of the Past (19.6K): WW2 sleep doc, 4 h, 7.3K views, 5.4x.
  - Sleepy Facts TV (45 subs): 25x on 2.5 h, AI-labeled.
  - Sleepy History Stories (1.8K): 4.8x, AI-labeled.
  - Absolute Sleep (36.3K): 1.6x.
  - Web (vendor case studies, unverified):
    - an ancient-history channel monetized at 9.4K subs in month 3 at $6.80 RPM
    - a WW2 channel at 40K subs by month 4
    - "Stellar Sagas" at 453K subs
- **RPM:** education band $3-7 [1of10] up to around $10 [AIR Education & Science]. There is no history-specific measured figure.
- **Shorts:** medium ("this day in history", one-fact Shorts).
- **24/7 live:** medium.
  - An "On this day" board (Wikipedia OnThisDay API), a rotating timeline and map of events.
  - Content changes daily, not minute-to-minute, so it reads closer to a loop than space or markets.
- **Policy:** medium.
  - The niche has many AI-labeled sleep channels, so differentiation is mandatory: real primary sources, maps, per-video structure.
  - Avoid realistic AI "photos" of real historical people. They are deceptive-visual risk under the July 2026 category 2.
- **Automatability:** high. LLM script plus Wikimedia/public-domain art, maps and generated timelines plus TTS.

### 3. Personal finance / money explainers — RANK 3
- **vidIQ:**
  - "personal finance": 3,186,742/mo, comp 56, overall 76 (IN 19%, PK 17%, US 12%).
  - "personal finance tips": 142.5K (-43.5%).
  - "personal finance management": 87.7K (-40.5%).
  - "personal finance 101": 7.7K (+85.9%).
  - "chatgpt for personal finance": 8.7K, comp **29**, overall 64. This overlaps ToolDojo.
- **Outliers:**
  - Money Theory Lab (8.4K, BE): "Zero-Based Budgeting Explained" 13.3K views, **554x**, AI-labeled, 7 min.
  - Mini Majors 101 (1.1K): 13x.
  - InvestingFlix (860): 20x.
  - The Wealth Professor (1.9K): 7.1K views.
  - Success AudioBook (3.1K): 11x. This is book readings, a reused-content risk, so do not copy the format.
- **RPM:** best on paper.
  - Finance & investing $8-20 [1of10]; personal finance CPM $15-25 (= RPM ~$8-14) [Virlo via OutlierKit].
  - AIR's measured Business & Finance median is only $2.01, from 3 channels, so it is directional.
  - Q4 is +60% [AIR].
- **Shorts:** medium-high. Vendor-reported finance Shorts RPM is $0.15-0.45.
- **24/7 live:** good.
  - Markets/macro board: indices, yields, FX, CPI/FOMC calendar, mortgage rates, inflation clock.
  - Use FRED/ECB and delayed quotes. Redistributing real-time exchange data needs licences.
- **Policy:** **high.**
  - YMYL, and the July 2026 category 3 names the AI "podcast host" giving financial tips.
  - Must be framed as how-it-works education with sources and a not-advice line, with no persona.
  - Avoid crypto picks and "get rich" scripts.
- **Automatability:** high for explainers and generated charts. Every script needs a fact-check gate (the existing `gates.fact_sources` pattern).

### 4. Psychology / human-behavior explainers — RANK 4
- **vidIQ:**
  - "psychology facts": 1,038,877/mo, comp 57, overall 71 (PK 27%, IN 18%, US 7%).
  - "human psychology facts": 133K.
  - "psychology facts about human behavior": 70.2K (DE 22%).
  - "psychology facts about people": 24.2K, comp 35, **+145%**.
  - "human behaviour psychology facts": 10.2K, comp **21**.
- **Outliers:**
  - 20 Minute Professor (24.2K): 827.3K views, 40x, 20 min.
  - Rising Audiobook (13.4K): 67x. This is an audiobook format, a reused-content risk.
  - The Psychology (22.9K): 22x, AI-labeled, 49 min.
  - Mind Explained (2.8K): 19x, AI-labeled.
  - Psychology While You Sleep (6.9K): 39.8K views on 3 h.
- **RPM:** personal development $2.50-6 [1of10].
- **Shorts:** high.
- **24/7 live:** weak. The only options are an interactive poll/quiz board or a "bias of the hour" loop, which risks looking repetitive.
- **Policy:** medium. It drifts toward mental-health claims (sensitive), "dark psychology" manipulation content and unsourced pop-science.
- **Automatability:** high, but stock footage is generic. Diagrams and animations are needed for variation.

### 5. Geography / country data comparisons — RANK 5
- **vidIQ:**
  - "country comparison": 158,522/mo, comp **39**, overall 71, but -43%.
  - "country size comparison": 29.6K, **+145.4%**.
  - Outliers and channels were not reached: credits ran out before these calls.
- **Web:** Geography Explained and Hindsight are named as faceless examples, with no verified sub counts.
- **RPM:**
  - Travel $2-4 [1of10].
  - A vendor audit of 18 geopolitics channels claims an average of $10.6 (AutonoLab, unverified).
  - Geopolitics is politics-adjacent and sensitive.
- **Shorts:** very high. Animated data comparisons are the classic 10M-views-in-90-days Shorts format.
- **24/7 live:** good. World population/births/deaths clock, live energy-mix or CO2, country-vs-country boards from World Bank/UN/OWID data.
- **Policy:** medium-high. A comparison video made from one chart template, repeated, is the definition of "templated ... minimal variation". It needs narrative and explanation per video.
- **Automatability:** highest of all. Charts are fully generated, with no stock footage needed.

### 6. True crime — not top 5
- **vidIQ:** the largest volume measured.
  - "true crime": 9,662,031/mo, comp 49, overall **80**.
  - "crime documentary": 2.80M, overall 78.
  - "true crime documentary": 1.89M, overall 76.
  - "true crime cases": 277K, comp 42.
  - Top markets are **NG 22-30%**, VN, PK, so a lower-RPM audience.
- **Outliers:**
  - case unfiled (32 subs): 68x.
  - Cold Case Hour (5.7K): 21x.
  - Crimes Explained (4.3K): 33K views, 12x.
  - Two of the 8 outliers (Cottonstar, Forensic Crime Files) appear to re-upload or mimic TV documentaries, the reused-content pattern.
- **RPM:** no sourced figure. Violence lowers ad suitability (limited ads). My estimate is $2-6. It is not sourced.
- **Live:** poor.
- **Policy:** **high.**
  - The July 2026 category 2 covers "repeatedly using disturbing themes without a cohesive narrative".
  - Real victims raise defamation and privacy risk.
  - Stock footage cannot honestly depict real cases.
- **Verdict:** demand is huge, but it is the worst fit for an unattended LLM pipeline.

### 7. Tech / gadget explainers — not recommended
- It overlaps the existing ToolDojo channel and would split its audience. No vidIQ calls were spent on it.
- **RPM:** tech & software $4-9 [1of10]; Gadgets & Tech median $2.33 [AIR].

### 8. Health / longevity science — rejected
- YMYL, and the July 2026 category 3 names the AI "doctor".
- **RPM:** Health & Sport median $1.23 [AIR]; health & fitness $2.50-6 [1of10].
- A vendor claims senior-health channels reach 100K subs in months (unverified).
- No vidIQ calls were spent on it.

### 9. Ambient / sleep / AI music 24/7 — rejected
- **RPM:** Music $0.50-1.50 [1of10] vs $2.28 median [AIR].
- **Policy:**
  - The reused-content policy bans song collections from other artists.
  - AI-lofi channels were exposed in 2025 and "No AI" playlists became a selling point.
  - Category 1 targets "AI-generated content ... giving the impression of mass production".
- Live 24/7 is common, but it is the most loop-like format there is.

### 10. Crypto live boards, weather/earthquake live, quiz/trivia Shorts, motivational/stoic — rejected as standalone channels
- **Crypto:**
  - High CPM, but YMYL and scam-adjacent: crypto "live" giveaway scams made the format a trust and safety magnet.
  - It also needs licensed real-time data.
- **Earthquake/weather live:**
  - Real channels exist (CaSeismograph, SRC Australia), but the audience is small, the RPM is low, and it carries emergency-information liability.
  - Better as a segment inside the Space/science channel's live board.
- **Quiz/trivia Shorts:**
  - Shorts RPM $0.02-1.48 [AIR] / $0.05-0.10 [1of10].
  - Templated by nature, so the inauthentic-content risk is high.
- **Motivational/stoic:** saturated, and it usually relies on readings of other people's speeches or texts, which the reused-content policy bans.

---

## YPP math for this stack (estimates, not sourced)
- **Long-form route:** 4,000 h ≈ 8,000 views at a 30-min average view duration (sleep docs), or ≈ 48,000 views at 5 min
  (a typical 10-min explainer).
  - This is why the sleep-doc format dominates the outlier lists above.
- **Shorts route:** 10M Shorts views in 90 days. Shorts watch time does NOT count toward the 4,000 h.
- **Live route:** only public archived replays count, and only real viewers add hours.
  - The Radar Live experience in the parent repo shows that a stream can run with nobody watching.
  - Treat live as an accelerator, not the plan.

---

## Sources
- vidIQ MCP, 2026-12-04:
  - `vidiq_keyword_research` (6 calls: personal finance, history documentary, space documentary, true crime documentary, psychology facts, country comparison)
  - `vidiq_outliers` (5 calls: history sleep, space, true crime, personal finance, psychology)
- YouTube monetization policies (Generic or Repetitive / Reused content): https://support.google.com/youtube/answer/1311392?hl=en
- YouTube Partner Program eligibility: https://support.google.com/youtube/answer/72851?hl=en
- Tubefilter, July 2026 inauthentic-content clarification: https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/
- Tubefilter, January 2026 AI-slop channel bans: https://tubefilter.com/2026/01/29/youtube-ai-slop-channel-crackdown-bans/
- The Next Web, faceless creators collateral damage (June 2026): https://thenextweb.com/news/youtube-ai-slop-crackdown-faceless-creators-collateral-damage
- Search Engine Journal, July 2025 update targets mass-produced content: https://searchenginejournal.com/youtube-targets-mass-produced-content-in-monetization-update/550337/
- Social Media Today, YouTube clarifies inauthentic/repeated content: https://www.socialmediatoday.com/news/youtube-clarifies-monetization-update-inauthentic-repeated-content/752892/
- gHacks, July 15 2025 inauthentic content: https://www.ghacks.net/2025/07/15/youtube-wont-allow-inauthentic-videos-to-be-monetized-no-more-ai-trash/
- 1of10, CPM/RPM by niche 2026 rate tables: https://www.1of10.com/blog/youtube-cpm-rpm-by-niche/
- AIR Media-Tech, niche RPM 2026 (300 channels): https://air.io/en/air-data-findings/which-youtube-niche-makes-the-most-money-in-2026-ranked-by-real-rpm-and-cpm
- AIR Media-Tech, Shorts RPM by niche: https://air.io/en/air-data-findings/what-is-youtube-shorts-rpm-in-your-niche-in-2026
- OutlierKit, RPM benchmarks compared: https://outlierkit.com/resources/youtube-rpm-benchmarks/
- Virvid, AI Shorts niches RPM (vendor): https://virvid.ai/blog/most-profitable-ai-youtube-shorts-niches-2026-rpm-data
- Gyre, profitable Shorts niches (vendor): https://gyre.pro/blog/the-most-profitable-youtube-shorts-niches-for-beginners
- Upstream, live watch hours / 24/7 allowed (vendor): https://upstream.so/blog/how-to-get-4000-watch-hours/ , https://upstream.so/blog/is-24-7-live-streaming-allowed-on-youtube/
- LiveReacting, 24/7 streams and AI crackdown (vendor): https://blog.livereacting.com/youtubes-ai-content-crackdown-what-24-7-streamers-need-to-know/
- vidIQ blog, which videos count toward 4,000 h: https://vidiq.com/blog/post/which-youtube-videos-count-4000-hours-watch-time
- OutlierKit, AI music monetization 2026: https://outlierkit.com/resources/ai-generated-music-youtube-monetization-2026/
- Futurism, "No AI" playlists: https://futurism.com/youtube-playlists-no-ai
- Kapwing, faceless channel to 1,000 subs: https://www.kapwing.com/resources/we-grew-a-faceless-youtube-channel-to-1000-subscribers/
- FluxNote history-channel case studies (vendor, unverified): https://fluxnote.io/guides/maya-c-ancient-history-channel-journey , https://fluxnote.io/guides/michael-b-wwii-history-channel-success
- AutonoLab geopolitics / geography / sleep niche audits (vendor): https://blog.autonolab.com/niches/2025-12-14-faceless-youtube-geopolitics/ , https://blog.autonolab.com/niches/2026-01-16-faceless-youtube-geography/ , https://blog.autonolab.com/niches/2026-02-06-faceless-youtube-sleep/
- Raspberry Shake / CaSeismograph 24/7 seismic stream: https://raspberryshake.org/news/southern-california-live-seismic-activity-on-youtube/
- SRC earthquake data live on YouTube: https://www.src.com.au/src-earthquake-data-live-on-youtube/
- Metricool YouTube trends 2026 (long-form views +76%): https://metricool.com/youtube-trends/
- Tubefilter / Little Dot long-form whitepaper 2026: https://tubefilter.com/2026/02/12/little-dot-youtube-video-length-whitepaper-viewer-habits-2026
