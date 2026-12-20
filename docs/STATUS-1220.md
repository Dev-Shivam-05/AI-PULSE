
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
