# Tool Dojo + clone channels - status 20 Dec 2026 (order 1220h-PULSE)

Sab numbers 20 Dec 2026 ko pade gaye. Source har row me. Analytics sirf read-only, koi login nahi, koi upload nahi.

## 1. Channels (public data)

| Channel | Subs | Lifetime views | Videos (live VOD + Shorts + long) | Last upload (UTC) | Uploads 30 din |
|---|---|---|---|---|---|
| ToolDojo (AI Pulse) | 35 | 34,954 | 449 | 20 Dec 01:30 (Short) | 20 long (ledger) + 39 Shorts (ledger `shorts_published`) |
| Starward Explained (space) | 5 | 3,761 | 25 | 20 Dec 01:00 (live VOD) | 25 (channel 4 Dec ko bana, total = 30 din) |
| Chronicle Lane (history) | 2 | 5,208 | 17 | 17 Dec 04:30 (Short) | 17 |
| World Mechanisms (world) | 2 | 3,909 | 16 | 17 Dec 05:00 (Short) | 16 |
| **Total** | | **47,832** | | | |

Source: `scripts/kpi_views.py` (About page, 17:43 IST), subs/videos = About page `subscriberCountText`/`videoCountText`, last upload = YouTube RSS feed (`feeds/videos.xml`, 15 entries max). ToolDojo upload count = `state/runs.jsonl` (origin/main) PUBLISHED rows 20 Nov 21:00 UTC se aaj tak: 20 (10 evergreen, 5 news, 3 roundup, 2 tool). 5 Dec ka baseline total 26,390 -> ab 47,832 (+21,442 in 15 din; zyada hissa clone Shorts ka).

ToolDojo last 28 din (22 Nov-19 Dec, YouTube Analytics API via CI `state/analytics.jsonl`, collected 20 Dec 08:43 UTC): 10,805 views = long VOD 5,901 + live 2,269 (5,927 min watched) + Shorts 2,635. Channel days 22 Nov-17 Dec: 10,782 views, +96 subs / -29 lost.

Clone Shorts ke views (RSS 20 Dec): world 699, 518, 314; space 645; history 123, 120. Clone longs: 0-31 views. Yaani Shorts chal rahe hain, longs lagbhag nahi.

ToolDojo AI Pulse longs (RSS): 2, 4(Short), 6 views - evergreen/news longs 2-6 views per video. Sabse bada video `4MTEDi4MdnQ` (gpu-unlock tool video) 7,554 views lifetime (ledger_videos).

## 2. Publishing pipeline

- GitHub Actions `publish.yml`, last 60 runs (29 Nov-20 Dec, GitHub public API): 55 success, 5 failure. Last success 20 Dec 08:24 UTC. Local `last_run.json` (14 Jun) purana hai - ignore, publish Actions me hota hai.
- Roz 1 long publish (1-20 Dec: har din PUBLISHED row, `runs.jsonl`). Last failures: 16 Dec 05:59 UTC (ADVICE_BLOCKED, usi din dobara publish hua), 6 Dec (do runs, FACTCHECK/ADVICE gate). Har block ke baad fallback ne publish kiya.
- Asli problem code nahi, **tool lane band hai**: 20 Nov-20 Dec me sirf 2 tool videos (30 Nov, 15 Dec); 1-20 Dec me 3 OPENING_BLOCKED + VISUALS_BLOCKED (Nov end). 12 din evergreen ne slot bhara - un videos ke 2-6 views hain. Tool videos hi traffic laate hain (gpu-unlock: 7,554).
- Clone tasks (PC scheduler): `cl-space`, `cl-world` Disabled (last 5 Dec), `cl-history` weekly (last 14 Dec, next 21 Dec 07:30). `live cl-history` aur `live cl-world` ka last result 1 (fail) - cause maine nahi dekha (unknown, out of scope).

## 3. Site traffic (docs/ pages, github.io)

- Live site: 14 URLs sitemap me (`/AI-PULSE/sitemap.xml`, HTTP 200). Sab tool pages hain; naye pages sirf tool videos par bante hain (latest lastmod 30 Nov aur 15 Dec = wahi 2 tool videos), isliye tool lane band to site bhi frozen.
- **Traffic numbers: unknown.** Disk par koi Search Console export ya site analytics nahi hai; GitHub Pages khud analytics nahi deta. Search Console me site ka token config me hai (`google_site_verification`) lekin data owner ke login ke baad hi milega.
- `robots.txt` 404 - project-path site par crawler use hi nahi karte (sirf host root), isliye fix nahi kiya.
- YouTube search: ToolDojo ke 28 din me YT_SEARCH sabse bada organic source (`search28` in analytics).

## 4. Maine kya fix kiya

- Branch `organic-1220` (origin/main se), commit `6e57404`: `scripts/indexnow.py` + key file `docs/a5d2073b060ad901d0e084aeb0c6f291.txt` + `tests/test_indexnow.py` (4 tests pass). Dry run: 14 urls, keyLocation sahi. **Submit abhi nahi hua**: key file live Pages par tabhi milegi jab branch main me merge ho (verify nahi hua); merge ke baad `py -3 scripts/indexnow.py --submit`.
- Cadence/config fix: nahi kiya - pipeline code se toota nahi hai (upar section 2).

## 5. Top 5 next actions (effect = estimate)

1. Tool lane chalu karo: OPENING_BLOCKED / VISUALS_BLOCKED ke reasons ko 1 week ke real candidates par naap kar gate dheela karo (CLAUDE.md rule: sirf truth/rights/usable render block kare). Estimate: har tool video ~500-7,000 views vs evergreen 2-6.
2. Evergreen long band ya kam karo, uski jagah Shorts + tool; evergreen 20 din me 10 baar, ~5 views each (RSS).
3. Clone Shorts badhao (world/space/history) - Shorts 120-700 views each vs longs 0-31. Estimate: 2-3 Shorts/din per channel ~ +300-1,000 views/din total.
4. Search Console me sitemap submit + IndexNow submit (neeche owner steps). Estimate: tool pages ki indexing 1-2 hafte me; chhota effect (site pe abhi traffic unknown).
5. `live cl-history` / `live cl-world` ke fail (result 1) dekho aur ToolDojo live ka title/description search wale phrase me rakho (diagnosis 5 Dec: live 1.4% views).

## 6. Owner steps (ek line each)

- GitHub UI me branch `organic-1220` ka PR merge karo (push guard mere liye band hai; ek line: `git -C E:\House\E\YOUTUBE\AI-PULSE-1220 push origin organic-1220`).
- Merge ke baad: `py -3 scripts/indexnow.py --submit` (PC par) - ya mujhe bolo, main chala dunga.
- search.google.com/search-console me `https://dev-shivam-05.github.io/AI-PULSE/sitemap.xml` submit karo aur 28-din ka Performance export `docs/growth/` me rakho - tab site traffic ke numbers ban sakte hain.

## 7. Schedule change (follow-up, 20 Dec)

- **Config me schedule pehle se tool-heavy hai** (`lane_mix_v2` + `tool_format` ON, `config.json`): Mon/Tue/Thu/Fri tool, Wed debate ya tool, Sat evergreen, Sun roundup = 4-5 tool din, 1 evergreen. Isliye share badhane ke liye config ka kuch nahi badla - nakli change hota.
- **Asli gap supply me hai**: ledger 30 Nov-20 Dec ke 20 PUBLISHED me sirf 2 tool (Mon/Tue ko bhi evergreen/news bana), debate 0. Tool signal gate/opening block hone par fallback evergreen/news ban jata hai (`runs.jsonl`: 3 OPENING_BLOCKED, VISUALS_BLOCKED).
- Maine `tests/test_lane_share_1220.py` add kiya: tool signal ho to hafte me tool >= 4, evergreen <= 1 (pass, 32 tests b5 ke saath).
- **Next edit (owner approval chahiye, maine nahi kiya)**: tool gates (`gates.tool_unsuitable`, opening gate) ko 1 hafte ke real candidates par naap kar dheela karna - CLAUDE.md rule: pehle pass-rate likho. Expected effect (estimate): 2 -> 4-5 tool videos / 20 din, jo evergreen (2-6 views) ki jagah ~500-7,000 views/video le sakte hain.
- **Clone Shorts over longs**: clone scheduler tasks (`AI-PULSE Clone cl-*`) is repo branch me nahi, `AI-PULSE-clones` worktree + Windows Task Scheduler me hain; `cl-space`/`cl-world` Disabled (5 Dec se), `cl-history` weekly. Is branch par badalna possible nahi. Owner edit: clone worktree me `cl-*` config ke long-form cadence ko weekly rakho aur Shorts slots (`shorts_per_day`) 2 se 3 karo, phir `cl-space`/`cl-world` tasks Enable karo. Effect (estimate): Shorts 120-700 views each vs longs 0-31.

## 8. Tool-day pass rate, 20 Nov-20 Dec (sources: `state/runs.jsonl`, `state/shadow_queue.jsonl` on origin/main)

CI logs hain nahi (Actions logs login chahiye), isliye "candidates seen" per din exact nahi - sirf ledger aur shadow screen ka data hai.

| Gate | Seen | Passed | Failed + reason |
|---|---|---|---|
| Tool signal screen (shadow queue, 20 Nov-20 Dec) | 44 checks / 10 unique repos | 44 | 0 (0 unsuitable, 0 no-grounding). Isliye ye gate blocker NAHI hai |
| Tool lane run, cohort rule (22-29 Nov) | 9 runs | 0 | 8 VISUALS_BLOCKED + 1 FACTCHECK_BLOCKED - cohort ab off (`recovery_cohort: false`), 30 Nov ke baad dobara nahi aaya |
| Tool lane run, 30 Nov-20 Dec | 6 runs | 2 PUBLISHED (30 Nov, 15 Dec) | 3 OPENING_BLOCKED (2 Dec, 3 Dec = ek repo; 14 Dec) - sab stage `script`: `limitation_missing` x2, `scene_count` x1. 1 aur: kuch nahi |
| Tool days jahan tool signal hi nahi mila (shadow `candidates: 0`) | n/a | - | evergreen/news fallback (e.g. 19 Dec) |

Unsafe / off-topic: logs me koi nahi - 3 blocked videos pure script-structure (Pilot A lint) failures the, `gates.tool_unsuitable` ka ek bhi hit nahi.

**Change (one notch):** `LINT_FIX_PASSES` 1 -> 2 in `factverse/ai_pipeline.py` (`_pilot_lint`): lint-fail script ko writer do baar fix karne ki koshish karta hai. Baki sab gate (encoded opening gate, fact check, advice, overlap, `tool_unsuitable`) bilkul wahi. Test `tests/test_tool_gate_1220.py`: purane value (1) par 2 fail, naye (2) par 4 pass; `tests/test_p2_opening.py` bhi pass (48 total).
Expected effect (**estimate**, n=3 blocks, replay possible nahi): 3 me se 1-2 blocked tool days nikal sakte hain (writer ne limitation/scene count 2nd try me theek karna). Cost: sirf fail hone par 1 extra LLM call.
Note: asli supply gap bada hai - tool din par kai baar candidate hi nahi aata; wo gate se nahi, feed se hai.

## 9. Clone tasks `cl-space` / `cl-world` - kept OFF (reason still true)

- **Kab/kyun band hue:** 6 Dec 10:47 IST, A1-1206b chat ne `Disable-ScheduledTask` kiya. Source: `docs/director-report-A1-1206b.md` line 25 aur `docs/strategy/MONETIZATION-1206.md` line 336 (A1b worktree). Ye technical fault nahi tha, **strategy decision** tha (monetization debate `docs/debate/2026-12-05-monetization-a2/`): "Chronicle Lane only; space and world paused", kyunki (1) accuracy history/space me binding constraint hai - Chronicle ke 5 videos release gate ne false claims par private rakhe, (2) PC time ToolDojo ko, jiske paas demand hai, (3) 12 render runs/week -> 1.
- **Aaj bhi sach hai:** space/world ke longs 0-31 views (RSS, 20 Dec); GPU/commit memory live stream se shared hai (CLAUDE.md "Radar Live dies when the machine is out of commit"). Isliye maine enable nahi kiya, koi dry run nahi chalaya, kuch upload nahi hua.
- Task state (schtasks, 20 Dec): `AI-PULSE Clone cl-space` aur `cl-world` = **Disabled**.
- **Owner step (agar Shorts-only chahiye):** sirf tum bol do "space world Shorts-only on" - tab ek chat clones worktree me per-channel long-form switch band karke Shorts slots chalu karega, ek dry run dikhayega, phir `Enable-ScheduledTask -TaskName "AI-PULSE Clone cl-space"` (aur `cl-world`). XML backup: `E:\House\E\YOUTUBE\a1b-task-backup`. Tab tak Shorts world/space ke jo pehle se schedule hain wahi chalte hain.
