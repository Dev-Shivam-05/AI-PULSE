# Growth diagnosis - 4 channels - 2026-12-05 (chat C6)

## Sources and gaps (read this first)
- **ToolDojo, last 28 days:** the CI Analytics collector (`state/analytics.jsonl` on origin/main,
  collected 2026-12-04 22:13 UTC, days 2026-11-06..2026-12-02, YouTube Analytics API).
- **ToolDojo countries / traffic sources / devices / impressions / CTR / returning viewers:** the
  last Studio read is `docs/debate/2026-11-12-tooldojo-deep-diagnosis/studio_data.md`
  (period 2026-10-15..11-11). **Not refreshed today:** ToolDojo Studio is not logged in on any
  Chrome on this PC (port 9222 redirects to sign-in), the vidIQ connector is signed in as a
  different Google account with 0 channels, and the YouTube OAuth token exists only in Actions
  secrets. The CI collector does not ask for country/traffic-source dimensions.
- **Live:** public watch pages of the last 12 broadcasts (`@tooldojo/streams`, read 10:58 IST).
- **Clones:** YouTube Data API with each channel's own token (read 10:51 IST), keyword demand from
  vidIQ keyword research (5 Dec).

## Headline numbers

| Channel | Lifetime public views | Subs | Public videos | Last 28 d |
|---|---|---|---|---|
| ToolDojo | 26,390 | 25 | 31+ long, Shorts, 30 live VODs | 8,344 views, 65.9 h watch, +8 subs, 58 likes, 21 comments |
| Starward Explained (space) | 0 | 1 | 0 (7 private, 2 scheduled) | channel created 4 Dec |
| Chronicle Lane (history) | 0 | 1 | 0 (9 private, 3 scheduled) | channel created 4 Dec |
| World Mechanisms (world) | 0 | 0 | 0 (10 private, 3 scheduled) | channel created 4 Dec |

KPI command: `python scripts/kpi_views.py` -> `TOTAL_VIEWS 26390` (10:47 IST).

ToolDojo by format, 2026-11-06..12-03 (Analytics `creatorContentType`):

| Format | Views | Watch minutes | Share of views |
|---|---|---|---|
| Long-form | 6,244 | 2,284 | 74.9% |
| Shorts | 1,991 | 169 | 23.9% |
| Live | **118** | 1,511 | **1.4%** |

## ToolDojo audience (Studio, 2026-10-15..11-11 - newest available)
- **Top countries (views):** US 3,587 · Indonesia 534 · India 285 · Russia 179 · Philippines 81.
  Long-form alone: India 285, US 215, Russia 179. About half of all views carry no country.
- **Search demand for the niche** ("new ai tools" ~196,700 searches/month; "ai tools" 5.19M;
  "free ai tools" 1.63M): top markets **India 25-29%, Pakistan 14-23%, US 10-12%** (vidIQ, 5 Dec).
  History/space/geography seeds: "silk road" 686K (IN 25%, US 16%, VN 7%), "solar system" 2.1M
  (IN 15%, PK 13%, US 12%), "aswan high dam" 12.3K (+96.6%, low competition 15).
- **Traffic sources:** Shorts feed 5,233 · YouTube search 3,457 · subscriber surfaces 271 ·
  direct 140 · other YouTube 136 · **suggested 132** · **external 36** · channel page 14.
- **Devices:** mobile 5,689 · desktop 3,125 · tablet 488 · TV 117.
- **Returning viewers:** 18 of 2,267 unique (0.8%).
- **Impressions / CTR (28 d to 11-11):** 18,770 thumbnail impressions, CTR 5.25%; Shorts feed
  6,456 impressions, 16.4% stayed to watch.

## Weak points, ranked (worst first)

1. **The live stream reaches almost nobody.** 118 views in 28 days while it streamed most of every
   day. The 12 newest broadcasts had 0-38 views each (median ~7); the current one had 19 views in
   6 h 20 min. Its title was `ToolDojo Radar LIVE | AI Tools & Models | <date>`: no searched
   phrase, nothing a stranger types. The description opened "An automated live board ... Nobody is
   watching chat". Its narration is often the fallback template: the log says "written narration
   is slow and empty; template for 30 min" at every session start on 5 Dec.
   **It is also off-air more than it looks:** each broadcast ends after 2-6 h (12 broadcasts in
   4 days) and a new one exists only when the Actions keeper runs, which fired 4 times in the last
   24 h (03:42, 22:13, 14:41, 05:52 UTC) although its cron is every 15 min. This PC has no GitHub
   credential, so it cannot trigger the keeper itself. After the 10:54 IST reboot today the
   stream restarted at 11:02 but has no broadcast to land on.
2. **Views are falling.** 5,108 views in the first 14 days of the window, 3,236 in the last 13.
   Shorts collapsed earlier: 5,805 Shorts views in the 28 d to 11-11, 1,991 in the 28 d to 12-03.
3. **One video carries the channel.** "gpu-unlock" (`4MTEDi4MdnQ`) has 6,289 of the 19,034
   lifetime views of the 175 ledger videos (33%). Median ledger video: 16 views.
4. **Nobody stays or returns.** Daily average view percentage 5-43% (most days 11-18%);
   0.8% returning viewers; +8 subscribers in 28 days (about 1 per 1,000 views).
5. **Discovery is search + Shorts feed only.** Suggested (132) and external (36) are near zero,
   so YouTube is not recommending the videos next to others, and nothing outside YouTube links in.
6. **No localisation for the markets that search.** India/Pakistan/Indonesia/Vietnam generate a
   large part of the niche's search demand; every title/description is English-only, and no
   upload sets `localizations`.
7. **Clone channels: no public footprint yet, and broken identity data.** 0 public videos, 0
   views. `channels/cl-*.json` lists handles that belong to OTHER channels
   (`@starwardexplained` = a stranger's channel, `@worldmechanisms` = a stranger's channel,
   `@chroniclelane` = 404); real handles are `@starward.explained`, `@chroniclelanehistory`,
   `@world.mechanisms`. World's display name is still `worldmechanisms`. No channel keywords or
   default language on any clone. 10 private uploads are held by the release gate for real
   reasons (false claims, cut-off text, a hook the source does not support) - see CALENDAR.md.

## Does a 24x7 empty live hurt the channel? (the decision asked for)
- **No measurable harm found:** non-live views rose while it ran (519 and 534 views on 1-2 Dec vs
  146-258 a day on 27-30 Nov), and YouTube judges each video on its own audience.
- **But it produces nothing:** 1.4% of views, and the format cannot be split into scheduled
  windows on this PC yet - a window that starts after a broadcast ended goes into the ingest with
  no broadcast until the Actions keeper happens to run (measured: 4 runs/24 h).
- **Decision:** keep it running (owner's standing rule: at least 12 h public live a day), fix
  what a stranger sees (title/description/tags/category, done in code), make the runner survive
  reboots and renew itself daily (done), and move to 2 prime-time windows - 05:30-11:30 IST
  (US evening) and 18:00-24:00 IST (India/Pakistan evening) - **only once broadcasts can be
  created on demand**, i.e. after the owner signs into GitHub once on this PC (radar_live then
  dispatches the keeper itself before each window) or a local ToolDojo OAuth token exists.

## Fixes made today (details in docs/director-report-C6.md)
- Live title -> `New AI Tools Today: Free & Open-Source Picks Trending on GitHub + Hugging Face | Dec 5`
  (searched phrase first), description with links + hashtags, 12 tags, category 28; the keeper
  also replaces the old title on an already-running broadcast. Needs a merge to main to act.
- Live runner: one standing task `ToolDojo Live daily` (05:56 daily hot handover + at logon).
