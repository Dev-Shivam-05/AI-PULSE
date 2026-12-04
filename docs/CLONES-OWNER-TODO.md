# Clone channels: what the owner must create and give

Three clone channels run on the same code as ToolDojo. Each one has a file `channels/<id>.json`
and runs in the workflow `.github/workflows/clones.yml`. Until you set a channel's
`*_YT_TOKEN_B64` secret, the workflow skips that channel. Nothing can publish by accident.

| Clone | Niche | Name (pick one, check the handle) | AI it runs on |
|---|---|---|---|
| `cl-space` | Space and astronomy explainers, plus a live board | **Starward Explained** @starwardexplained · alt: Orbit Fathom, Cosmic Bearings | Gemini, using a NEW Google project key |
| `cl-history` | History documentaries | **Chronicle Lane** @chroniclelane · alt: Epoch Ledger, Past Cartography | Groq (free tier) |
| `cl-world` | How the World Works: geography, trade, infrastructure | **World Mechanisms** @worldmechanisms · alt: Atlas Mechanics, World Circuitry | Self-hosted Qwen 27B (the Ollama server), with OpenRouter free as fallback |

If you pick another name, change `channel_name` and `channel_handle` in
`scripts/make_clone_channels.py`, then run `python scripts/make_clone_channels.py` and commit.

## Step 1: Create the 3 channels (about 5 minutes, no new Gmail needed)
1. Go to youtube.com, open your avatar, then Settings, then **Add or manage your channel(s)**, then
   **Create a channel**. Type the name. This creates a *Brand Account* under your current login.
2. Repeat for all 3 channels.
3. On each channel, open **youtube.com/verify** and verify by phone. You need this for custom
   thumbnails, and for live streaming on Starward.
4. Starward only: open **Studio, then Go Live** once to request live streaming. YouTube takes
   **24 hours** to enable it.
5. Upload a banner. Ready-made ones are at `assets/channels/<id>/banner_youtube.png`.

## Step 2: One Google Cloud project per channel (about 3 minutes each)
Each channel needs its own project. YouTube's Data API quota is per project, 10,000 units a day,
and one upload costs about 1,600. ToolDojo already uses its project's quota.
1. Go to console.cloud.google.com, then **New project** (for example `starward-yt`).
2. Open APIs & Services, then Library, and enable **YouTube Data API v3**.
3. Open the OAuth consent screen and choose External. Fill in the app name and your email.
   Then click **Publish app** ("In production").
   If you skip this, the app stays in "Testing" and its tokens die after 7 days.
4. Open Credentials, then **Create credentials, then OAuth client ID, then Desktop app**.
   Download the JSON file.
5. Save the file as `channels/<id>/client_secret.json` in the repo folder on this PC. It is gitignored.

## Step 3: Make each channel's YouTube token (1 minute each, on this PC)
```powershell
cd E:\House\E\YOUTUBE\AI-PULSE
$env:FV_CHANNEL = "cl-space"     # then cl-history, then cl-world
& "C:\Users\A\AppData\Local\Programs\Python\Python312\python.exe" scripts\factverse_engine.py auth
```
A browser opens. Pick the **matching brand channel**, not ToolDojo, and allow access.
This writes `channels/<id>/youtube_token.pickle`. Then make the secret text:
```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("channels\cl-space\youtube_token.pickle")) | Set-Clipboard
```
Paste it as the secret `CL_SPACE_YT_TOKEN_B64` (Step 5). Do the same for the client JSON:
`CL_SPACE_YT_CLIENT_SECRET_B64`.

## Step 4: AI keys (about 2 minutes each, all free)
| Secret name | Where to get it |
|---|---|
| `CL_SPACE_GEMINI_API_KEY` | aistudio.google.com/apikey, then **Create API key in a NEW project**. Not ToolDojo's project: today that key hit its 500-requests/day limit because of the live narration |
| `CL_HISTORY_GROQ_API_KEY` | console.groq.com/keys, then Create API Key |
| `CL_WORLD_OPENROUTER_API_KEY` | openrouter.ai/keys, then Create Key (the fallback only; free models allow 50 requests/day) |
| `AAZIKO_OLLAMA_URL` and `AAZIKO_OLLAMA_API_KEY` | Copy both lines from `C:\Users\A\.claude-os\secrets\aaziko-ollama.env` (the Qwen server for cl-world) |
| `PEXELS_API_KEY` | Already set for ToolDojo. The clones use NASA and Wikimedia images and do not need it |

## Step 5: Put the secrets on GitHub (about 3 minutes)
GitHub repo, then **Settings, then Secrets and variables, then Actions, then New repository secret**.
Add these per channel:

| cl-space | cl-history | cl-world |
|---|---|---|
| `CL_SPACE_YT_TOKEN_B64` | `CL_HISTORY_YT_TOKEN_B64` | `CL_WORLD_YT_TOKEN_B64` |
| `CL_SPACE_YT_CLIENT_SECRET_B64` | `CL_HISTORY_YT_CLIENT_SECRET_B64` | `CL_WORLD_YT_CLIENT_SECRET_B64` |
| `CL_SPACE_GEMINI_API_KEY` | `CL_HISTORY_GROQ_API_KEY` | `CL_WORLD_OPENROUTER_API_KEY` |
| | | `AAZIKO_OLLAMA_URL`, `AAZIKO_OLLAMA_API_KEY` |

Then open Actions, then **Clone channels — Auto Publish**, then **Run workflow** with
`channel = cl-space`. This is one supervised first run. The video uploads PRIVATE and goes
public at the channel's slot: cl-space 14:00 UTC, cl-history 15:00 UTC, cl-world 16:00 UTC.

## Step 6: Starward live board (on this desktop, after Step 1.4 is done)
1. In Studio, open Go Live, then Stream, then copy the **stream key**. Add it to
   `E:\House\E\YOUTUBE\AI-PULSE\.env` as `CL_SPACE_STREAM_KEY=...`. Never paste it in a chat.
2. Run the test first. It does not connect to YouTube:
   `python scripts\clone_live.py cl-space --preflight`
3. Then start a session: `python scripts\clone_live.py cl-space --stream --hours 8`.
   Sessions are capped under 12 h, because YouTube may not archive a longer stream.
   Run 2 windows a day.
4. Only one live encoder can run per upload line. ToolDojo's 24 h stream already uses this PC.
   Check upload speed before running both.

## What is not built yet (docs/PHASES.md rows v3-CL.2 to v3-CL.4)
- The signature visual engine for each channel: a space scale simulator, a history atlas, a world route map.
- A fact check of EVERY narration claim. Today it covers the hook and thumbnail as hard checks
  and the rest as soft checks.
- Standalone Shorts. Today Shorts are cut from the long-form.
- Spoken narration on the live board. Today it has data and a generated ambient bed only.
