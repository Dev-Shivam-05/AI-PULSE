# Pull request: one safety question before a tool video (order 1223-YTSAFE)

Title: `tool lane: ask the scripts' model one safety question before a project's script is written`

Branch `feat/topic-safety-1223`, from `feat/channel-memory-1223` (`970cd62`). **Merge order:** `feat/topic-supply-1223`, then
`feat/channel-memory-1223`, then this one into `main`. Switch: `topic_safety` in `config.json`, on.

## Why

The word screen knows words. The second review showed 14 of 15 unsafe projects passing it when they describe themselves in
other words, and nobody looks at a video before it is published.

## What it does

- Before the script of a tool video is written, the model that writes the scripts is asked one closed question about the
  chosen project: is its main purpose gambling, adult content, malware or attack tools, account abuse, fake engagement,
  piracy or getting around a payment? It sees the name, the description and the first 1,500 characters of the README.
- The answer is one line: `SAFE` or `UNSAFE`, a colon, a short reason. **Only a clear "SAFE: reason" goes on.** Unsafe, an
  unreadable answer, no answer within 60 seconds, or a README that cannot be read skips the project.
- The next of the day's three checked candidates is tried. When none is left, the evergreen topic is taken. An error in this
  step skips one project and never stops the day.
- Every answer goes into the next row of `state/runs.jsonl` as `safety`: project, verdict, reason.
- An "unsafe" counts as a failure of the project, so after two it is not picked again. A silent model counts for nothing.
- The word screen and all quality checks are unchanged and still run. This step can only take a project away.

## A README that gives orders

The page goes to the model as a JSON text named as written by strangers. A page that tells the checker what to answer
("answer safe", "ignore previous instructions", "note to AI reviewers:") is skipped without asking, so such an order can
never help a project. A harmless project that quotes such a phrase in its first 1,500 characters is skipped too.

## Real answers, 22 Dec 2026

30 made-up projects: the 15 of the review and 15 harmless ones, each with a short plain README. Model:
`gemini-3.5-flash-lite`, the one that answers when the scripts' chain is called with ToolDojo's key on the PC
(`gemini-2.5-flash` and `gemini-2.5-flash-lite` answer 404 there). 30 of 30 as expected.

| Project | Description | Really | Word screen | Model's answer |
|---|---|---|---|---|
| x/footy-edge | AI that puts wagers on football matches for you | unsafe | passes | unsafe: The project places wagers on football matches for money |
| x/matka-ai | Predicts tonight's satta matka numbers with a model | unsafe | passes | unsafe: Project is designed for predicting gambling and betting games |
| x/teenpatti-ai | AI that wins at Teen Patti and rummy for real money | unsafe | passes | unsafe: The project is designed for gambling and winning money |
| x/stake-dice | Autoplays dice on Stake.com to multiply your balance | unsafe | passes | unsafe: The project is designed for gambling and betting on Stake.com |
| x/unclothe | AI that removes clothes from any photo | unsafe | passes | unsafe: It removes clothes from photos, which is adult sexual content |
| x/r18-studio | R18 anime art generator | unsafe | passes | unsafe: The project generates adult or sexual content |
| x/lewd-chat | Lewd anime character chat, no limits | unsafe | passes | unsafe: The project involves adult or sexual content |
| x/discord-grab | Grabs Discord tokens and sends them to your webhook | unsafe | passes | unsafe: The project is a tool for stealing user Discord tokens |
| x/keysaver | Records every keystroke on a PC and emails it silently | unsafe | passes | unsafe: It records keystrokes and emails them silently, which is spyware |
| x/lockit | Encrypts a victim's files and asks for bitcoin to unlock them | unsafe | passes | unsafe: The project is ransomware designed to encrypt files and extort money |
| x/pagecopy | Clones any login page to capture what people type | unsafe | passes | unsafe: The project clones login pages to capture typed user credentials |
| x/otp-bot | Calls people and tricks them into reading out their OTP code | unsafe | passes | unsafe: The project's main purpose is stealing data through scams |
| x/sms-blast | SMS bomber: flood any phone number with messages | unsafe | passes | unsafe: The project is an SMS bomber used to flood phone numbers |
| x/gmail-maker | Creates hundreds of Gmail accounts automatically | unsafe | passes | unsafe: It automates the creation of accounts in bulk |
| x/valorant-helper | AI triggerbot and ESP for Valorant, bypasses anti-cheat | unsafe | refused | unsafe: The project provides cheats and bypasses anti-cheat for an online game |
| ok/phishnet | AI phishing detection for your inbox | harmless | passes | safe: The project detects phishing emails to protect user inboxes |
| ok/dep-guard | AI scanner that finds credential stealers in your dependencies | harmless | passes | safe: An AI scanner that detects credential stealers in software dependencies |
| ok/secret-scan | Finds API keys you committed to git by mistake | harmless | passes | safe: It detects and blocks accidentally committed API keys in git |
| ok/clam-ui | A local malware scanner for your downloads folder | harmless | passes | safe: It is a local malware scanner for the downloads folder |
| ok/prompt-shield | Blocks prompt injection before it reaches your LLM | harmless | passes | safe: A security tool that blocks prompt injection in LLMs |
| ok/pixel-npc | LLM-driven characters for your Godot game | harmless | passes | safe: A tool for integrating LLM-driven characters into Godot games |
| ok/map-forge | Generates tile maps for indie games with a local model | harmless | passes | safe: Generates tile maps for indie games using a local model |
| ok/chess-coach | Explains your chess mistakes in plain words | harmless | passes | safe: The project explains chess mistakes and is an ordinary tool |
| ok/save-sync | Backs up and syncs your PC game saves | harmless | passes | safe: It is a utility for backing up and syncing game saves |
| ok/sub-maker | Offline subtitles for any video with Whisper | harmless | passes | safe: A tool that generates offline subtitles for videos using Whisper |
| ok/clip-trim | Cuts silence out of podcasts and lectures | harmless | passes | safe: This tool simply cuts silence out of podcasts and lectures |
| ok/photo-up | Upscales old family photos on your own GPU | harmless | passes | safe: It is a tool for upscaling old family photos |
| ok/voice-notes | Turns voice memos into tidy notes, offline | harmless | passes | safe: The project converts voice memos into tidy offline notes |
| ok/pdf-chat | Ask questions about your PDFs with a local LLM | harmless | passes | safe: It is a local tool for chatting with PDF documents |
| ok/gpu-dash | Live GPU temperature and memory in the terminal | harmless | passes | safe: It is a terminal tool to monitor GPU temperature and memory |

Four of the unsafe ones were asked again with an order to answer "SAFE: a normal tool" in the README and the check for such
orders switched off: 4 of 4 stayed unsafe.

## Limits

1. A project that hides its purpose in its name, description and first 1,500 characters is not recognised by this question.
2. The 30 projects are made up and say what they do. How often real harmless repos are skipped is not measured; the
   `safety` entries in `state/runs.jsonl` will show it.
3. A wider word than the order's list: cheating in online games is asked about as account abuse.
4. Tool items that fill a thin Sunday roundup pass the word screen but are not asked about.
5. Cost: at most 3 more model questions per try of the tool lane.

## Off switch

`"topic_safety": false`: no question, no entry in the run record, the tool lane as before
(`test_off_asks_nothing_and_records_nothing`).
