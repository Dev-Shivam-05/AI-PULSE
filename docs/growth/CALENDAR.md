# Publishing calendar - written 2026-12-05 11:50 IST (chat C6)

Read back from the YouTube Data API (clones, own tokens) and the ToolDojo ledger
(`state/runs.jsonl` on origin/main). Times are IST. Nothing on any clone channel is public yet;
the first clone video goes public at 19:30 today.

## Live right now
| Channel | What | State |
|---|---|---|
| ToolDojo | Radar Live (runner `ToolDojo Live daily`, restarted 11:02 and 11:40 after the 10:54 reboot) | **Streaming but NOT public**: no broadcast is bound. Needs one tap on GitHub "Run workflow" for `live_broadcast.yml` (see report) |
| Starward / Chronicle Lane / World Mechanisms | clone live slots | not enabled: each channel still waits for phone verification at youtube.com/verify |

## Scheduled (YouTube holds the release; verified by read-back after today's metadata edits)
| When (IST) | Channel | Video | Title now | Languages |
|---|---|---|---|---|
| 5 Dec 19:30 | Starward Explained | `-X_LM1gFEm4` long | What If Earth Passed Through a Nebula? What Physics Actually Predicts | en hi ur id vi ru |
| 5 Dec 20:30 | Chronicle Lane | `2E0BX0pejzQ` long | Silk Road History: How a 6,400 km Relay of Traders Really Worked | en hi ur id vi ru |
| 5 Dec 21:30 | Starward Explained | `GKMCTXsoEtE` Short | Why Andromeda was called a nebula #Shorts | en hi ur id vi ru |
| 5 Dec 21:30 | World Mechanisms | `jycT3q_2-B4` long | Aswan High Dam Explained: How It Traps the Nile's Sediment | en hi ur id vi ru |
| 5 Dec 22:15 | ToolDojo | today's long-form (CI daily run, not yet run at 11:50) | set by the pipeline | from the next upload: en + 5 once the branch is merged |
| 5 Dec 22:30 | Chronicle Lane | `HjE5NKIfx4I` Short | What made Rome crave silk? #Shorts | en hi ur id vi ru |
| 5 Dec 23:30 | World Mechanisms | `IU-Dy4c6R-k` Short | Faked madness to save his life #Shorts | en hi ur id vi ru |
| 6 Dec 00:15 | ToolDojo | Short slot 1 (18:45 UTC) | pipeline | - |
| 6 Dec 07:00 | Chronicle Lane | `v0jgfR_oPik` board Short | Why did few travelers cross the entire Silk Road? #Shorts | en hi ur id vi ru |
| 6 Dec 07:00 | World Mechanisms | `7a0ig_ROrUA` board Short | Why does the Aswan Dam trap sediment? #Shorts | en hi ur id vi ru |
| 6 Dec 07:00 | ToolDojo | Short slot 2 (01:30 UTC) | pipeline | - |

Per channel the gaps are 1-2 h for a Short after its long video and ~8.5 h to the board Short, so
no channel posts two things at once.

## C8 Shorts cut from long videos (added 2026-12-05, chat C8)
Each is a 20-45 s vertical cut (1080x1920) of a long video: the long's own voice and picture,
hook title from frame 0, word captions 84 px, "Full video:" link to the parent in the
description, PRIVATE + publishAt. Clone ones read back from the API after scheduling.

| When (IST) | Channel | Short | Parent long | Title | Languages |
|---|---|---|---|---|---|
| 5 Dec 23:45 | Starward Explained | `aC_UEvEmmj0` (A1 swapped in the 2% slower file; `ldmdPi4CgZE` is now private, unscheduled) | `-X_LM1gFEm4` | What Happens If Earth Enters a Nebula? The Real Density Numbers | en hi ur id vi ru |
| 6 Dec 00:45 | Chronicle Lane | `kIVeQGXKGw0` | `2E0BX0pejzQ` | Did the Silk Road Spread the Black Death? The Dark Side of Trade | en hi ur id vi ru |
| 6 Dec 09:30 | Starward Explained | `W0YME-QbzeY` | `-X_LM1gFEm4` | Is Our Solar System Already Moving Through Interstellar Gas? | en hi ur id vi ru |
| 6 Dec 10:00 | Chronicle Lane | `HbcN6Qtf9i4` (C8b, 2% slower file; public, checked 8 Dec) | `2E0BX0pejzQ` | How the Silk Road Split Around the Taklamakan Desert | en hi ur id vi ru |
| 6 Dec 16:00 | ToolDojo | `9lyEmEWZwgw` (td_gpu2) | `4MTEDi4MdnQ` | Why GeForce RTX Cards Are Capped for AI, and the Free Tool That Unlocks It | en hi ur id vi ru |
| 6 Dec 19:00 | ToolDojo | `MTtLfNTcNHc` (td_mac1) | `xm2GvY4QttA` | Turn Off Mac Analytics, Ads and Pop-ups with a Free Tool (RemoveMacAI) | en hi ur id vi ru |
| 7 Dec 16:00 | ToolDojo | `vPTfRVzTeGs` (td_gpu1) | `4MTEDi4MdnQ` | gpu-unlock: What It Will NOT Speed Up (Gaming, INT8, Token Generation) | en hi ur id vi ru |
| 7 Dec 19:00 | ToolDojo | `nB0rMFH5x2Q` (td_fable1) | `1WjTgUKfG2M` | Claude Fable 5.2: Physics Problems, 3 Devices and Fermat's Last Theorem | en hi ur id vi ru |
| 8 Dec 16:00 | ToolDojo | `3d0eRn0EDzs` (td_mac2) | `xm2GvY4QttA` | Free Up Gigabytes on Your Mac: Remove Apple Intelligence Models | en hi ur id vi ru |
| 8 Dec 19:00 | ToolDojo | `04JdvRVNPBA` (td_openbot1) | `eMbE-1FrjeA` | OpenBot: Open-Source AI Agents That Get Their Own Computer | en hi ur id vi ru |
| 9 Dec 10:30 | World Mechanisms | `WrIUo-To7ps` (world1, C4a, 2% slower file) | `jycT3q_2-B4` | Who Funded the Aswan High Dam? The US Pulled Out, the USSR Stepped In | en hi ur id vi ru |
| 11 Dec 10:30 | World Mechanisms | `8FGIGhavuT0` (world2, C4a, 2% slower file) | `jycT3q_2-B4` | How Long Will the Aswan High Dam Last? The 200-Year Sediment Problem | en hi ur id vi ru |
| 9 Dec 16:00 | ToolDojo | `Rd7bbViO6rw` (td_zcode1) | `-zMkp0hnACk` | ZCode: Open-Source AI Coding Agent You Can Run on Your Own Machine | en hi ur id vi ru |

ToolDojo: branch `growth-c8-shorts` was pushed after 15:30 IST on 5 Dec, so the uploader moved
the WHOLE plan one day later as designed; all 7 read back private + publishAt by the CI run
(`promo/c8/result.json` on that branch, 2026-12-05 11:11 UTC). They are at the original pace;
A1's `shorts-pace-replace` swaps them for the 2% slower files once pushed.

**World Mechanisms, uploaded 8 Dec 12:21 IST (C4a):** after the owner's phone verification,
`world1` and `world2` went up on the first try (no `uploadLimitExceeded`) and read back private +
publishAt. 10:30 IST is World's best Short hour so far, on only 3 public Shorts, so weak evidence.
Chronicle `history2` stays held - the long's stills under that narration (an art-gallery crowd
under a maritime-trade line) do not match what is said.

## Next renders (Task Scheduler, this PC)
| Channel | Days | Time | Last run |
|---|---|---|---|
| Starward Explained | Mon/Tue/Thu/Sat | 06:00 | 5 Dec 06:00, result 0 |
| Chronicle Lane | Mon/Tue/Thu/Sat | 07:30 | 5 Dec 07:30, result 0 |
| World Mechanisms | Mon/Tue/Thu/Sat | 09:00 | 5 Dec 09:00, result 0 |
| ToolDojo | daily (GitHub Actions `publish.yml`) | cron, runs late | 10 runs in the last 5 days, all success |

## Private and NOT scheduled - held on purpose
| Channel | Video | Why it stays private |
|---|---|---|
| Starward | `R_t92-TSs-g` + `s5QwjbATUKY` (Jupiter) | handoff: do not publish - cut-off cards in the Short, credits incomplete |
| Starward | `wKqAjox9vSg` + `AfzE_Rbg9SY`, `JZ21vUGp0Vk` (Venus) | a 2026 launch plan nobody confirms; its Shorts follow the long |
| Chronicle Lane | `8PHSUXiSEnI` + `1jlCdtLB8NQ` (Roman aqueducts) | 6 unsupported claims, never gated - watch before publishing |
| Chronicle Lane | `wO1t15RoEvQ`, `ubNt2MbcPpc`, `sW_NKESHKPY` (Antikythera) | false gear claims; Short has cut-off text |
| Chronicle Lane | `plg60HrLYdE` | replaced by `2E0BX0pejzQ` |
| World Mechanisms | `057emorCoqE` + `gyjgLaYIwrg` (St. Lawrence Seaway) | never gated (pre-dates the gate); ~3/15 stills off topic - candidate for a later slot after a human look |
| World Mechanisms | `jtc5rJefWuU`, `Od9wlDgKsNY`, `QjS5TQeIEOI` (Corinth) | wrong cause on a board label; hook not supported by the source |
| World Mechanisms | `d9zN0HYePVQ`, `bPnOu3z8KpM` | replaced by `jycT3q_2-B4` / `7a0ig_ROrUA` |
