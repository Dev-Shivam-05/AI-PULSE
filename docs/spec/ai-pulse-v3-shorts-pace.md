# Shorts narration pace

Owner, 2026-12-05: "the video is very good, but in the Shorts the voice speaks a bit too fast -
slow it a little, about 2%. The rest is worth it."

| # | Decision | Value |
|---|---|---|
| 1 | Shorts pace | `shorts_pace` = **0.98** in `config.json` (1.0 = off) |
| 2 | Scope | Shorts only. Long videos and Radar Live keep their pace |
| 3 | Own-TTS Shorts (native concept, board) | synthesize slower: edge rate `+5%` -> `+3%`, `+0%` -> `-2%`; Kokoro speed x 0.98 |
| 4 | Cut-from-long Shorts (crop, storyboard, C8 cuts) | final pass: `settb=AVTB,setpts=PTS/0.98` + `atempo=0.98`, after the burned captions |
| 5 | Content | unchanged: same words, same frames. A Short becomes 1.0204x longer (35 s -> 35.7 s) |
| 6 | Failure | a re-time that fails ships the normal-pace Short, never no Short |

Not changed: the 35 s input window of a crop Short (`shorts.MAX_SHORT`) - cutting it to keep the
output at 35 s would drop words the owner has already approved.
