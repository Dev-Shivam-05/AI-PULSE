# Clone channels: what the owner does, and what Claude does

New plan (2026-12-04): **one Gmail per channel**. You only create the Gmails and log in once, on
this PC. Claude does everything else in those logged-in windows: the YouTube channel, logo and
banner, the Google Cloud project, the API keys and the GitHub secrets.
**Never send a password or a key over chat or phone.** You type passwords only into the Chrome
window on this PC.

| Clone | Niche | Name (handle unverified) | Script AI | Images |
|---|---|---|---|---|
| `cl-space` | space and astronomy | **Starward Explained** @starwardexplained | Gemini (key from its own Gmail) | nightly AI desk |
| `cl-history` | history documentaries | **Chronicle Lane** @chroniclelane | Groq free tier (key from its own Gmail) | nightly AI desk |
| `cl-world` | how the world works | **World Mechanisms** @worldmechanisms | Qwen 27B server, OpenRouter free as fallback | nightly AI desk |

## What you do (about 10 minutes per channel)

### Step 1: Make 3 new Gmail accounts
Use a name that matches the channel, for example "Starward Explained". Use your own phone
number for verification. Write the passwords down only in your own password manager.

### Step 2: Log each Gmail into its own Chrome window on this PC
In PowerShell on this PC, run one line per channel:
```powershell
cd E:\House\E\YOUTUBE\AI-PULSE
powershell -ExecutionPolicy Bypass -File scripts\ai_desk\open_channel_profile.ps1 -Channel cl-space
```
A separate Chrome window opens. Log in to the **cl-space** Gmail there. Tick "stay signed in".
Then do the same with `-Channel cl-history` and `-Channel cl-world`. Each channel gets its own
profile folder, so the three accounts never mix with each other or with your own Chrome.

### Step 3: Tell Claude "logins done"
That's all. If Google asks for a phone code or a "Is it you?" tap while Claude is working, Claude
stops and asks you to tap it. Claude never types a password.

### Step 4: Decide the image desk (one word)
ChatGPT itself warned us (debate round 2): OpenAI's Terms of Use (effective 2026-01-01) say you
may not "automatically or programmatically extract data or Output". The nightly desk does exactly
that with your ChatGPT account, so the risk is to **your ChatGPT account** (warning or ban).
Reply with one word:
- **auto**: run the nightly desk as built (script types the prompts, saves each image, deletes
  the chat). Your account, your risk.
- **staged**: the desk only prepares the prompt list each evening; you make the images yourself
  in ChatGPT and drop them into a folder, and everything after that is automatic. (ChatGPT's
  first choice.)
- **local**: Claude benchmarks a free, commercially licensed local image model on this PC,
  only if it does not hurt the 24 h live stream.

## What Claude does after "logins done"
1. **YouTube channel** in each Gmail: create the channel with its name and handle (or the
   alternate if taken), description, links. You do the phone verification at
   youtube.com/verify when Claude asks (it needs your phone).
2. **Branding**: upload the logo and banner from `assets/channels/<id>/brand/`.
3. **Google Cloud project** per Gmail: enable YouTube Data API v3, publish the OAuth consent
   screen ("In production", otherwise tokens die after 7 days), make a Desktop OAuth client,
   save it as `channels/<id>/client_secret.json` (gitignored).
4. **YouTube token**: `FV_CHANNEL=<id>` + `scripts\factverse_engine.py auth` in that same profile.
5. **AI keys** from each channel's own Gmail: Gemini (aistudio.google.com, new project) for
   cl-space; Groq (console.groq.com) for cl-history; OpenRouter (fallback) for cl-world. Keys go
   straight into GitHub secrets or the gitignored `.env`; they are never shown in chat.
6. **GitHub secrets** (names unchanged: `CL_SPACE_YT_TOKEN_B64`, `CL_SPACE_YT_CLIENT_SECRET_B64`,
   `CL_SPACE_GEMINI_API_KEY`, `CL_HISTORY_*`, `CL_WORLD_*`, `AAZIKO_OLLAMA_URL`,
   `AAZIKO_OLLAMA_API_KEY`). This PC has no GitHub login and no `gh` CLI: either you log in to
   GitHub once in one of these windows, or Claude hands you the exact secret names to paste.
7. **Nightly AI desk**: after your Step 4 answer, Claude registers the scheduled task
   (`scripts\ai_desk\register_task.ps1 -Register`, daily 01:30, only on AC power, refuses when
   free RAM < 3 GB or free commit < 4 GB so the live stream is safe).
8. **First supervised run** per channel in Actions (`Clone channels — Auto Publish`, channel =
   `<id>`). Uploads go out PRIVATE and turn public at the channel's slot.

## How the videos will look (spec `docs/spec/v3-CL.3-engaging-visuals.md`)
Not stock photos + voice + captions any more: one illustration style per channel (ChatGPT
images), slow documentary camera moves with dust/haze depth layers, code-drawn animated
timelines (history), scale comparisons (space) and route/flow maps (world), a short key line
every 20-35 s instead of full captions, a hook in the first 30 s, and an original generated
sound bed with cues. Prototype: `C:\Users\A\Videos\AI-PULSE-clone-dryruns\cl-history-v3-proto\`.

## Starward live board (unchanged, after the channel exists)
Stream key into `E:\House\E\YOUTUBE\AI-PULSE\.env` as `CL_SPACE_STREAM_KEY=...` (Claude reads it
from Studio in the cl-space profile, never prints it); test with
`python scripts\clone_live.py cl-space --preflight`; sessions under 12 h, 2 windows a day.
Only one encoder per upload line: ToolDojo's 24 h stream already uses this PC.

## Not built yet (docs/PHASES.md v3-CL rows)
Space and world signature engines, the history atlas, wiring `visual_v3` into the full render,
full-narration fact check, a second source beyond Wikipedia, standalone Shorts, and the
900-character image-credit cut (credits must never be truncated).
