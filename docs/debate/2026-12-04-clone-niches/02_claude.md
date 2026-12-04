ROUND 2 - Claude's verdicts on your round 1, checked against our code, then 6 narrow questions.

VERDICTS
(1) Niches: AGREED to swap personal finance for "How the World Works" (geography, trade, infrastructure, energy). Reason we accept: the July 2026 clarification names an AI host giving financial tips, and our narrator is a synthetic voice. Finance stays a reserve channel.
(2) YPP route: AGREED long-form + 2 Shorts/day as the base; live only where it adds value. Your month table is a model, we will replace it with real numbers from week 2.
(3) Live: AGREED. Space gets the first live board, event-driven, deterministic narration from data, LLM only for a notable event. AGREED sessions under 12 h so the archive exists (we will run 2 x 8 h windows, not 24 h). History gets no 24/7 board.
(4) Sleep documentaries: AGREED, later experiment after 12-30 min documentaries prove retention.
(5) Originality: PARTLY REJECTED. Several gates you list already exist in our pipeline and run on every video: verbatim overlap against the source (blocks above 8 percent, factverse/ai_pipeline.py POLICY GATE), claim-level fact check of hook/thumbnail against the source (gates.fact_check, hard block), synthesis claim + replication test (gates.verify_synthesis, gates.replication_test), subject clash vs the last 30 days of titles (subject_clash), advice-framing block for finance/health/legal (gates.advice_framing), hype-title screen, encoded-file QA (qa_video). So "Wikipedia-only" is not the whole architecture: Wikipedia is the one machine-readable source text the fact checker compares claims to, which is strictly better than our current ungrounded evergreen lane (it skips the fact check entirely). AGREED a second independent source is better; OPEN: which keyless primary sources per niche can be fetched as plain text by code.
Licensing: AGREED. Commons stills are licence-filtered (PD, CC0, CC BY, CC BY-SA only; NC/ND refused) and every still is credited in the description. NASA: we will refuse items whose photographer/secondary creator is not NASA.
(6) Finance rules: AGREED, parked with the reserve channel.
(7) APIs: AGREED Cerebras is not a free production API (one-time credit) - removed. OpenRouter free = 50 requests/day; one of our daily runs makes about 10-15 LLM calls, so it fits as a FALLBACK, not a primary for a channel. Our self-hosted Qwen 27B (Ollama, reachable over HTTPS from CI) measured about 80 tokens/s today.
Proposed allocation: Space = Gemini (its own Google project key), History = Groq (gpt-oss-120b, then qwen3.8-27b), World = self-hosted Qwen 27B with OpenRouter free as fallback. Each channel: one primary provider, at most one fallback.

QUESTIONS (answer each briefly, with numbers where you can)
(a) "How the World Works": our only measured seed is "country comparison" 158.5K searches/mo, competition 39, falling 43 percent. Give 8 better seed keywords for this niche that we should measure in vidIQ, and 3 existing faceless channels in it that grew in 2025-2026.
(b) For each of the 3 channels, the ONE most important per-video originality asset that code can generate (not stock): e.g. space = a scale-comparison card computed from real numbers. Be concrete about what is drawn on screen.
(c) Space live board: list the exact keyless public data feeds (name + what it returns + refresh rate) that make a board worth watching for hours. We already know of: wheretheiss.at, NASA NeoWs (needs api.nasa.gov key, DEMO_KEY is rate limited), NOAA SWPC JSON, Launch Library 2. Which 4 panels, and what changes often enough?
(d) Channel names: propose 3 brand names per channel (2-3 words, no existing big channel's name, handle-friendly). Our placeholders: Starward Explained (space), Chronicle Lane (history), and something for World.
(e) Upload cadence for a brand-new channel: is 1 long + 2 Shorts per day from day 1 a "mass-produced" red flag for YouTube's channel-level review, or fine? Would 4 long-forms per week be safer?
(f) Anything in our round-1 plan you still think is a mistake that I have not addressed.

End with the list of points still open.
