# cl-world (World Mechanisms): from "Gmail made" to first upload

**Status 2026-12-04: set up** (channel `@world.mechanisms`, Cloud project, token, fallback key;
details and open items in `docs/CLONES-SETUP-LOG.md`). Still open: the channel name (retry after
2026-12-05 22:45 IST) and phone verification. The steps below are only needed to redo a part.

All commands run in PowerShell on the desktop, in `E:\House\E\YOUTUBE\AI-PULSE-clones`.
Never send the password to anyone; type it only into the Chrome window.

## Owner (about 10 minutes)

1. Make a new Gmail for the channel.
2. Open its Chrome window and log in ("stay signed in"):
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\world_setup.ps1
   ```
3. Tell Claude "world login done" and give the Gmail address (not the password).
4. When asked: phone verification at `youtube.com/verify` in that window (needs your phone;
   Google allows two channels per number per year).

## Claude

| Step | Command / action | Done when |
|---|---|---|
| 1 | `powershell -ExecutionPolicy Bypass -File scripts\world_setup.ps1 -Email <gmail>` (channel, description, branding, Cloud project, consent + Desktop client, token). Re-run a failed step with `-From <step> -Ucid UC...` | `channels\cl-world\youtube_token.pickle` exists |
| 2 | The legal pages (`site/legal/`) cover a third channel as "coming soon": put its name and handle in, redeploy to the Cloudflare Pages project `starward-chronicle-legal` | the live page names the channel |
| 3 | In that window: Google Auth Platform, Branding: set home `https://starward-chronicle-legal.pages.dev/`, privacy `/privacy`, terms `/terms`, authorised domain `starward-chronicle-legal.pages.dev`; Audience: Publish app | audience says **In production** |
| 4 | Re-run `-From token -Ucid UC...` (a Testing-mode token dies after 7 days) | new token file |
| 5 | Optional fallback writer: openrouter.ai/keys, save `OPENROUTER_API_KEY=...` into `channels\cl-world\.env` | `.env` has the key |
| 6 | `py -3 scripts\clone_run.py cl-world --check` | exit 0 |
| 7 | `py -3 scripts\clone_run.py cl-world --shorts 1` (private) | two private video ids |

The scheduled task `AI-PULSE Clone cl-world` is already created by `clone_schedule.ps1`; until
the token exists it exits 3 without doing anything.

## Writer

cl-world writes with the shared Ollama server (`qwen3.8:27b`), checked reachable on
2026-12-04 21:5x IST. The keys are read from `%USERPROFILE%\.claude-os\secrets\aaziko-ollama.env`.
The server may go offline any day; the OpenRouter key is the only fallback.
