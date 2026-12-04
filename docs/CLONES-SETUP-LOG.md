# Clone channels: setup log

What was set up for each clone channel, and what still needs the owner. No secrets here:
keys, client secrets and tokens live only in gitignored files under `channels/<id>/`.

Done on 2026-12-04 between 15:40 and 17:00 IST, by driving each channel's own signed-in
Chrome profile over CDP (`channels/_setup/clone_setup.py`, see the end of this file).

## cl-space: Starward Explained

| Step | Status | Detail |
|---|---|---|
| YouTube channel | done | `UCj3pMK8M2gXRshETkmWAgmg`, created on starward.explained@gmail.com (main account, not a Brand Account) |
| Handle | done, changed | `@starward.explained`. `@starwardexplained` was already taken |
| Description | done | Built only from the fields in `channels/cl-space.json` (tagline, niche, themes, banner promise). Text below |
| Banner | done | `assets/channels/cl-space/brand/banner_2560x1440.jpg`. The API shows a custom `bannerExternalUrl` |
| Profile picture | done | `assets/channels/cl-space/brand/logo_800.png`. The API shows a custom avatar |
| Video watermark | none | It was set to the logo by mistake and then removed in the same session |
| Gemini API key | done | A new key in AI Studio's own new project for this account (not ToolDojo's). Saved to `channels/cl-space/.env` as `GEMINI_API_KEY`. Live test: HTTP 200 |
| Cloud project | done | `cl-space-yt`, with YouTube Data API v3 enabled |
| OAuth consent | Testing | External, app name "Starward Explained". **Publish app is greyed out** (see Blocked) |
| Test user | done | starward.explained@gmail.com |
| Desktop OAuth client | done | `channels/cl-space/client_secret.json` (gitignored) |
| YouTube token | done | `channels/cl-space/youtube_token.pickle` (gitignored). `channels.list(mine)` returns Starward Explained. Refresh token present, 4 scopes |

## cl-history: Chronicle Lane

| Step | Status | Detail |
|---|---|---|
| YouTube channel | done | `UCMiT1MkgcrsA0dPSnZFbIaA`, created on chroniclelane.history@gmail.com (main account) |
| Handle | done, changed | `@chroniclelanehistory`. `@chroniclelane`, `@chronicle.lane` and `@chronicle_lane` were taken |
| Description | done | Built from `channels/cl-history.json` fields. Text below |
| Profile picture | done | `assets/channels/cl-history/brand/logo_800.png`. The API shows a custom avatar |
| Banner | done | `assets/channels/cl-history/brand/banner_2560x1440.jpg`. The API showed a custom `bannerExternalUrl` about 3 minutes after publishing |
| Groq API key | done | Created through "Continue with Google". Saved to `channels/cl-history/.env` as `GROQ_API_KEY`. Live test: `openai/gpt-oss-120b` and `qwen/qwen3.8-27b` both return HTTP 200 |
| Cloud project | done | `cl-history-yt`, with YouTube Data API v3 enabled |
| OAuth consent | Testing | External, app name "Chronicle Lane". **Publish app is greyed out** (see Blocked) |
| Test user | done | chroniclelane.history@gmail.com |
| Desktop OAuth client | done | `channels/cl-history/client_secret.json` (gitignored) |
| YouTube token | done | `channels/cl-history/youtube_token.pickle`. `channels.list(mine)` returns Chronicle Lane |

### Descriptions (exact text)
```
The universe, explained.

Documentary explainers on space and astronomy: black holes, the Moon, Mars, exoplanets, the Sun, galaxies, space missions, the Big Bang.

New documentaries every week.
```
```
History, told straight.

Documentary explainers on history: ancient Rome, ancient Egypt, the Middle Ages, empires, famous battles, lost cities, inventions that changed history.

New documentaries every week.
```

## Update 2026-12-04 17:00 IST: both apps are In production

The legal pages from `site/legal/` are live on Cloudflare Pages, project
`starward-chronicle-legal`:
- Home: https://starward-chronicle-legal.pages.dev/
- Privacy: https://starward-chronicle-legal.pages.dev/privacy
- Terms: https://starward-chronicle-legal.pages.dev/terms

I set all three links on both Branding pages, with `starward-chronicle-legal.pages.dev` as the
authorised domain. Then I published both projects. Nothing was submitted for verification.
The audience page now says **In production** for each project.

The refresh tokens were issued again under production consent. The old Testing-mode tokens
are kept as the gitignored `youtube_token.testing-old.pickle`. The consent screen now shows
"Google hasn't verified this app" and you continue through Advanced. That is expected for an
unverified app used only by its owner. Item 1 below is resolved. Item 2 still applies, and it
needs the NEW token files.

## Blocked: needs the owner

1. **(Resolved 17:00, see above) Publish app (both projects).** The Google Auth Platform greys out "Publish app" with the
   message "To publish your app, you must complete your configuration on the Branding page".
   App name, support email and developer contact are all filled in. What the page still lacks is
   an Application home page and a privacy policy link. No privacy-policy URL exists for these
   channels, and inventing one is not allowed, so I left both projects in **Testing** with the
   channel Gmail as a test user.
   - Effect: the tokens work today, but a Testing app's refresh token **expires after 7 days**
     (about 2026-12-11).
   - Owner decision needed: which URL to use as home page and privacy policy (for example a
     page on the repo's GitHub Pages site). Then: Branding, fill both links, Save; Audience,
     Publish app; and re-run the `token` step.
2. **GitHub secrets** (`gh` is not installed on this machine, so the owner sets them in the UI):
   `CL_SPACE_GEMINI_API_KEY`, `CL_SPACE_YT_TOKEN_B64`, `CL_SPACE_YT_CLIENT_SECRET_B64`,
   `CL_HISTORY_GROQ_API_KEY`, `CL_HISTORY_YT_TOKEN_B64`, `CL_HISTORY_YT_CLIENT_SECRET_B64`.
   The values come from the files above (base64 of the pickle and of the JSON, as in
   `docs/CLONES-OWNER-TODO.md` Step 3).
3. Phone verification (`youtube.com/verify`) and Starward's Go Live request were not in this
   round. They are still open, as in the owner TODO Step 1.3 and 1.4.

## Findings

- **A Gemini key made after 2026-10 gets HTTP 404 on `gemini-2.5-flash` and `-flash-lite`**
  ("no longer available to new users"). That is cl-space's `writer_model`. `factverse/llm.py`
  already falls back to `gemini-3.5-flash-lite` / `gemini-3.5-flash` on that 404, and both
  return HTTP 200 with the new key, so the code needs no change.
- **Local runs do not read `channels/<id>/.env`.** `factverse/config.py` loads only
  `<repo>/.env`, which holds ToolDojo's `GEMINI_API_KEY`. Putting a clone's key there would
  overwrite ToolDojo's, so the keys sit in the per-channel files. CI is unaffected, because
  `clones.yml` writes `.env` from the secrets. A local clone run needs either a per-channel
  `.env` loader in config.py (another chat owns factverse/) or the variable set in the shell.
- AI Studio shows keys in a new `AQ.` format, which my first redaction filter did not mask.
  One auto-created default key appeared in my local session output. I deleted that key in
  AI Studio and created and saved a fresh one that was never printed.
- `temp/cl-history` is a junction into the session temp folder, and its target was missing, so
  `config.py` failed with `FileExistsError` on import. I created the empty target folder.
  `temp/cl-space`'s target was also missing by 16:20.
- Studio pitfalls (handled in the script): a Studio tab that is re-attached after a CDP
  disconnect can hang the whole browser connection. Closing a tab with unsaved changes raises
  Chrome's own "Leave site?" dialog, which blocks CDP until someone accepts it. The
  customisation page has three image slots (banner, picture, video watermark), so check the
  crop dialog's title.

## cl-world (World Mechanisms): prepared, not run

Port 9243, profile `C:\Users\A\.claude-os\yt-profiles\cl-world`. AI: the self-hosted Qwen
(`AAZIKO_OLLAMA_URL`/`_API_KEY`, already on this machine) plus an OpenRouter free key as
fallback (`CL_WORLD_OPENROUTER_API_KEY`, from openrouter.ai/keys, "Continue with Google").
Brand files are ready in `assets/channels/cl-world/brand/`.

```powershell
cd E:\House\E\YOUTUBE\AI-PULSE-clones
$a = "--channel","cl-world","--port","9243","--email","<world gmail>"
py -3 channels\_setup\clone_setup.py @a channel        # prints the UC... id and the handle used
py -3 channels\_setup\clone_setup.py @a --ucid UC... description
py -3 channels\_setup\clone_setup.py @a --ucid UC... branding
py -3 channels\_setup\clone_setup.py @a cloud          # project cl-world-yt + YouTube Data API v3
py -3 channels\_setup\clone_setup.py @a consent        # consent + Desktop client + test user
py -3 channels\_setup\clone_setup.py @a --python "C:\Users\A\AppData\Local\Programs\Python\Python312\python.exe" token
```
Afterwards, check each step in Studio and through the API (`channels.list(mine)` with the new
token). Then create the OpenRouter key by hand and save it to `channels/cl-world/.env` as
`OPENROUTER_API_KEY`.
