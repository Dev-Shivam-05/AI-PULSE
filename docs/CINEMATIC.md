# Cinematic look (opt-in per clone channel)

On for **`cl-history` only**, through `"cinematic": {...}` in `channels/cl-history.json`. It is read
by the pipeline the scheduled clone task runs (`factverse/ai_pipeline._render_longform`,
`factverse/shorts.py`, `factverse/clone_short.py`). ToolDojo, `cl-space` and `cl-world` build the
same ffmpeg commands as before (pinned by `tests/test_cinematic.py`).

Ideas from `Moh4696/cinematic-skill` (MIT, exploraX), ported as ffmpeg filters; no code copied.

## What changes
| Piece | Plain | Cinematic |
|---|---|---|
| Still motion | linear zoom, 8 s clip looped or cut | eased shot grammar rendered to the slot's exact share: `establish`, `push`, `drift`, `reveal`; first opens wide, last pushes in, no move twice in a row |
| Scene dissolve | 0.5 s | 0.9 s (cuts inside a scene, and the two boundaries the plain build keeps hard, stay hard) |
| Finish | none | `warm_film` grade, vignette, grain 6 |
| Frame | 16:9 | 2.39:1 letterbox |
| Captions | 50 / margin 70 (720p layout) | 31 / margin 23, thinner outline: inside the bottom bar |
| Explainer board | full frame | shrunk into the letterboxed picture so the bars cut no text |
| Opening | picture from frame 0 | 3.2 s title card (tagline, title, channel name) dissolving into the picture; the narration runs under it, no timing moves |
| Shorts (cut and board) | none | grade, vignette, grain only; never a letterbox or title card |

The finish and card go on in the caption-burn pass, AFTER the Shorts are cut, so a Short is never
cut from a letterboxed picture.

## Not ported
- `parallax` (two-layer) shot: it ghosted text (doubled map labels) in review.
- J-cut: this render path has no chapter cards.
- L-cut and true depth parallax.

## Settings (`channels/<id>.json` -> `"cinematic"`)
`letterbox`, `ratio` (2.39), `grade` (`warm_film` | `cold_steel` | `none`), `grain` (0-20),
`vignette`, `xfade_s` (0.3-1.5), `shots`, `title_card_s` (0-6, 0 = off), `title_font`.
An out-of-range value turns the look off for that run (printed), never fails the render.
Remove the key to turn it off.

## Fail soft
A shot that cannot be rendered keeps the old clip; a title that cannot be fitted gets no card; a
failed cinematic caption pass falls back to the plain burn.

## Known risk
The release gate holds a video with any frame showing cut-off text. The letterbox removes 138 px at
the top and bottom of every still, so a map or document with labels near an edge can be held private.
