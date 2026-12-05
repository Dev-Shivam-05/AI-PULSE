# Growth KPI - total public views, all 4 channels

Command (from `E:/House/E/YOUTUBE/AI-PULSE`):

```
python scripts/kpi_views.py
```

Prints one line; the last field is the total. Exit code 1 if any channel page could not be read
(the line then says `incomplete`).

## Baseline

| When (IST) | ToolDojo | Starward (space) | Chronicle Lane (history) | World Mechanisms | TOTAL |
|---|---|---|---|---|---|
| 2026-12-05 10:47 | 26,390 | 0 | 0 | 0 | **26,390** |

Raw line: `2026-12-05 10:47 tooldojo=26390 space=0 history=0 world=0 TOTAL_VIEWS 26390`

## How it counts
- Public lifetime channel views from each channel's About panel (`viewCountText`), read by
  channel ID. No OAuth.
- The three clone channels show 0 because none has a public video yet (their videos tabs list
  0 items; first scheduled publishes are 5 Dec 19:30-23:30 IST).
- Trap found while writing it: the handles in `AI-PULSE-clones/channels/cl-*.json`
  (`starwardexplained`, `chroniclelane`, `worldmechanisms`) are NOT ours. `@starwardexplained`
  and `@worldmechanisms` are other people's channels (1,927 and 435 views); `@chroniclelane`
  is 404. Real handles: `@starward.explained`, `@chroniclelanehistory`, `@world.mechanisms`.
