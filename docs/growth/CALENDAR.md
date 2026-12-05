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
