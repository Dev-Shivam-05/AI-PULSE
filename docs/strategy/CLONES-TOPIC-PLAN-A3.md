# Clone channels - 4-week topic plan (A3, 6 Dec 2026)

Rule learned on ToolDojo: a video found by search answers a question people type. Every title
below answers one, and every topic was ranked by YouTube's own autocomplete (public endpoint,
6 Dec 00:00 IST, `C:\a3work\suggest.json`): "breadth" = how many of 10 suggestion slots the seed
filled (10 = YouTube offers a full list of variants = sustained demand). No paid tool was used.

Production rule for every row (A3 pipeline, `growth/explainer_a3.py`):
two-source claims list -> independent verifier -> fixes -> Kokoro voice -> hand-reviewed Commons
stills -> contact sheet + loudness + ASR read-back -> `verified.json` -> scheduled upload.
Publish days: the days the automatic clone runner does NOT run (it runs Mon/Tue/Thu/Sat), so the
two never fight over a slot. Slot times are each channel's own `longform_slot_utc`.

## Chronicle Lane (history) - slot 15:00 UTC (20:30 IST)

| Week | Day | Title (answers the search) | Search seed | Breadth | Status |
|---|---|---|---|---|---|
| 1 | Sun 6 Dec | How Was the Great Pyramid Built? What the Evidence Shows | how were the pyramids built | 10 | rendered tonight |
| 1 | Wed 9 Dec | Why Did the Western Roman Empire Fall? | how did the roman empire (fall) | 10 | rendered tonight |
| 1 | Fri 11 Dec | How Does the Antikythera Mechanism Work? | (held video, corrected) | - | corrected tonight |
| 2 | Sun 13 Dec | How Did Roman Aqueducts Work? | how did the romans build | 10 | corrected tonight |
| 2 | Wed 16 Dec | How Was the Great Wall of China Built? | how did the great wall of china | 10 | A5: V4c7GA1M224 scheduled |
| 3 | Sun 20 Dec | How Did the Vikings Navigate the Seas? | how did the vikings | 10 | next |
| 3 | Wed 23 Dec | How Did the Titanic Sink? The Physics, Minute by Minute | how did the titanic sink | 10 | next |
| 4 | Sun 27 Dec | How Did the Printing Press Work and Change Europe? | how did the printing press | 9 | next |
| 4 | Wed 30 Dec | How Were Medieval Castles Built? | how were castles built | 6+5 | next |
| spare | | How Did the Romans Build Roads So Straight? | how did the romans build | 10 | spare |
| spare | | How Was Stonehenge Built? | how was stonehenge built | 5 | spare |
| spare | | How Did the Black Death Spread? (no gore) | how did the black death | 10 | spare |

## Starward Explained (space) - slot 14:00 UTC (19:30 IST)

| Week | Day | Title | Search seed | Breadth | Status |
|---|---|---|---|---|---|
| 1 | Sun 6 Dec | How Do Black Holes Form? From Dying Star to Event Horizon | how do black holes form | 10 | rendered tonight |
| 1 | Wed 9 Dec | Why Pluto Is Not a Planet Anymore: The 2006 Vote Explained | why is pluto not a planet | 9 | rendered tonight |
| 1 | Fri 11 Dec | Why Is Venus So Hot? The Runaway Greenhouse Explained | (held video, corrected) | 1 | corrected tonight |
| 2 | Sun 13 Dec | (Jupiter fix 6Er0lvaYiuQ took this slot in A4) | - | - | - |
| 2 | Wed 16 Dec | How Did the Moon Form? | how did the moon form | 10 | A5: 4SVQNtHknDE scheduled |
| 3 | next free | How Do Stars Form and Die? | how do stars form | 10 | next |
| 3 | Sun 20 Dec | What Is a Neutron Star? | what is a neutron star | 10 | next |
| 3 | Wed 23 Dec | Why Does the Moon Have Phases? | why does the moon | 10 | next |
| 4 | Sun 27 Dec | How Old Is the Universe, and How Do We Know? | how old is the universe | 10 | next |
| 4 | Wed 30 Dec | How Do Rockets Work in Space With No Air? | how do rockets work in space | 8 | next |
| spare | | What Happens If You Fall Into a Black Hole? | what happens if you fall into a black hole | 9 | spare |
| spare | | Why Is Mars Red? | why is mars red | 4 | spare |
| spare | | Why Does Saturn Have Rings? | why does saturn have rings | 4 | spare |

## World Mechanisms (how the world works) - slot 16:00 UTC (21:30 IST)

| Week | Day | Title | Search seed | Breadth | Status |
|---|---|---|---|---|---|
| 1 | Sun 6 Dec | How Does a Dam Make Electricity? Hoover Dam Explained | how does a dam work | 10 | rendered tonight |
| 1 | Wed 9 Dec | How Does the Panama Canal Work? The Water Staircase Explained | how does the panama canal work | 8 | rendered tonight |
| 1 | Fri 11 Dec | How Do Ocean Ships Reach the Great Lakes? The St. Lawrence Seaway | (held video, corrected) | - | corrected tonight |
| 2 | Sun 13 Dec | Why Can't Big Ships Use the Corinth Canal? | (held video, corrected) | - | corrected tonight |
| 2 | Wed 16 Dec | How Does Water Get to Your House? | how does water get to your house | 10 | A5: 5V_6gpdxahw scheduled |
| 3 | Sun 20 Dec | How Do Container Ships Work (and Float)? | how do container ships | 10 | next |
| 3 | Wed 23 Dec | How Does a Nuclear Power Plant Work? | how does a nuclear power plant work | 10 | next |
| 4 | Sun 27 Dec | How Do Skyscrapers Stay Up? | how do skyscrapers | 10 | next |
| 4 | Wed 30 Dec | How Does GPS Work? | how does gps work | 10 | next |
| spare | | How Do Bridges Stay Up? | how do bridges | 9 | spare |
| spare | | How Do Trains Switch Tracks? | how do trains | 10 | spare |
| spare | | How Is Electricity Made? | how is electricity made | 10 | spare |

## Notes
- Two per week per channel is what one PC can research, verify and render to this standard in
  one night (about 25 minutes of render and 15 of review per video, plus two research agents).
- The automatic Mon/Tue/Thu/Sat runner keeps its own topics and its release gate; read its
  narration and frame sheet before trusting a pass (memory: the gate has passed false claims).
- Re-rank every Monday from the channels' own data once Analytics works (their Cloud projects
  answer 403 today) or from Data API view counts on day 14.
