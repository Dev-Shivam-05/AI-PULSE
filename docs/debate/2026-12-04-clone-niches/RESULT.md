# Review - clone-channel niches - 2026-12-04 - 2 rounds - prompt: autonomous-income-venture

Inputs: `00-research.md` (vidIQ: 6 keyword + 5 outlier calls before credits ran out; web RPM and
policy sources). ChatGPT in a temporary chat, own tab. Round 2 ended with
"APPROVED FOR PILOT DEVELOPMENT. No fundamental disagreement remains regarding the three selected niches."

| # | Point | Proposed by | Evidence (file:line / round) | Claude's verdict | Status |
|---|---|---|---|---|---|
| 1 | Niches = space/astronomy + history documentaries + "How the World Works" (geography, trade, infrastructure). Personal finance becomes a reserve 4th channel | ChatGPT R1, Claude agreed R2 | 00-research: space "space documentary" 1.05M/mo, outlier 87x; history "history documentary" 5.70M/mo (best overall 79); finance YMYL: July 2026 clarification names an AI host giving financial tips | agreed | built (`channels/cl-space`, `cl-history`, `cl-world`) |
| 2 | Fastest YPP route = long-form + 2 Shorts/day; live only where it adds value; model says 6-7 months base case, 1-3 months only on a breakout | ChatGPT R1 | R1 point 2 (model, not data) | agreed; replace the model with real numbers from week 2 | open (needs data) |
| 3 | Live: space only, event-driven board, deterministic narration from data, LLM only for notable events; 2 x 8 h windows because streams > 12 h may not archive | ChatGPT R1+R2, Claude R2 | R1 point 3 (YouTube archive doc); R2 (c) keyless feeds: wheretheiss.at, NOAA SWPC plasma/mag/Kp/OVATION/alerts, Launch Library 2 (15 req/h unauthenticated), JPL CAD (keyless asteroid approaches) | agreed | board + preflight built (`factverse/live_board.py`); RTMP runner = PHASES row |
| 4 | 1-3 h sleep documentaries: test later, after 12-30 min documentaries show retention | ChatGPT R1 | R1 point 4 (words-per-hour table) | agreed | not built (later experiment) |
| 5 | Originality: Wikipedia alone is not enough; extend existing gates rather than duplicate | ChatGPT R1, corrected by Claude R2 | existing gates: verbatim overlap 8 % (`ai_pipeline.py` POLICY GATE), `gates.fact_check`, `verify_synthesis`, `replication_test`, `subject_clash`, `advice_framing`, `qa_video`; ChatGPT accepted this in R2 | agreed with correction: Wikipedia is the machine-readable fact-check source (the old evergreen lane had NONE); add JPL / Library of Congress / World Bank as second sources later | partly built; second source = open |
| 6 | Licensing: every Commons/NASA asset must carry its obligations | ChatGPT R1 | `sources.OK_LICENCES` (PD/CC0/CC BY/CC BY-SA only, NC/ND refused), `sources.nasa_owned` (non-NASA credit refused), `image_credit_block` | agreed | built + tested |
| 7 | APIs: space = Gemini (own project key), history = Groq, world = self-hosted Qwen 27B with OpenRouter free as fallback. Cerebras dropped (one-time credit, not a free tier). OpenRouter free = 50 req/day, fallback only | ChatGPT R1+R2, Claude R2 | R1 point 7; measured Qwen ~80 tok/s; local Gemini key hit its 500 req/day free quota today (Radar Live narration) | agreed | built (`factverse/llm.py`) |
| 8 | Signature code-generated asset per channel: space scale simulator, history animated atlas, world route/impact simulator | ChatGPT R2 (b) | R2 (b) | agreed in principle | open: PHASES row v3-CL.2 |
| 9 | Cadence: 4 long-forms/week in weeks 1-2, 5 in weeks 3-4, up to 7 from month 2, only if CTR >= 4 %, first-30 s retention >= 65 %, APV >= 35 %; the daily target is a maximum, never an obligation | ChatGPT R2 (e) | R2 (e) | agreed | built as the workflow cron (4 days/week) |
| 10 | Longer scripts: 12-25 min needs 1,560-3,900 words; ours were 620-900 | ChatGPT R2 (f) | `MIN_WORDS`/`MAX_WORDS` in ai_pipeline | agreed partly: clones raised to 1,250-1,800 words (8-12 min, past the 8-min mid-roll line); longer = later | built (per-channel `min_words`/`max_words`) |
| 11 | Fact-check every material claim in the narration, not only hook/thumbnail claims | ChatGPT R2 (f) | `gates.fact_check` (critical = hook/thumb, soft = the rest) | agreed | open (PHASES row) |
| 12 | Standalone Shorts with their own narrative, not crops of the long-form | ChatGPT R2 (f) | ToolDojo's native Short (`native_short.py`) is ToolDojo-specific | agreed | open (PHASES row); clones ship crop Shorts for now |
| 13 | Channel names: Starward Explained (space), Chronicle Lane (history), World Mechanisms (world); alternates Orbit Fathom / Cosmic Bearings, Epoch Ledger / Past Cartography, Atlas Mechanics / World Circuitry. Handles + trademarks unverified | ChatGPT R2 (d) | R2 (d) | agreed | owner checks availability (docs/CLONES-OWNER-TODO.md) |

## Recommended next steps (not started - waiting for your go)
- Measure ChatGPT's 8 World seed keywords in vidIQ once credits refill ("why countries are rich",
  "geography explained", "megaprojects", "engineering documentary", "global economy explained",
  "global supply chain", "energy crisis explained", "shipping documentary").
- Build the three signature visual engines (row 8) and full-narration fact check (row 11).
- After week 2: replace the growth model with each channel's real CTR / retention / subs per 1k views.

## Points still open
2 (real data), 5 (second independent source), 8, 11, 12, 13 (handle availability), live RTMP runner.
