# Topic: which 3 niches for clone channels of an automated faceless YouTube pipeline

Owner's words (translated): make 2-3 CLONES of our automated YouTube pipeline (long video + Shorts +
24/7 live stream) for NEW channels, in niches with a very large audience where a channel can get
monetized as fast as possible (YPP: 1k subs + 4k public watch hours in 12 months, or 1k subs + 10M
Shorts views in 90 days; public live-stream watch time counts). Each clone uses a different free AI API.
Content must survive YouTube's inauthentic-content (formerly repetitious) and reused-content policies:
real value, no reused clips, no template spam.

What our stack can do today (it runs one channel, ToolDojo, unattended on GitHub Actions + a desktop):
- LLM writes a 600-900 word script (16-20 scenes) -> fact-check gate against a fetched source text
  -> TTS (Kokoro / edge-tts) -> word-timed captions -> visuals (Pexels stock video; generated stat
  cards; screen recordings) -> 1080p long-form with chapters -> 1-2 Shorts cut from it -> upload.
- An unattended 24/7 live "board" (Playwright renders an HTML board from live data every few minutes,
  TTS narrates each update, ffmpeg streams RTMP). It runs today for AI tools trending on GitHub.
- Planned for the clones: Wikipedia text as the fact-check source for every script, Wikimedia Commons
  / NASA public-domain images as Ken-Burns visuals when stock does not fit, per-channel voice/palette.
- No human face, no human voice, no gameplay. Owner is in India; audience global English.

Attached: our vidIQ + web research of today (00-research.md). Our current lean: space/astronomy and
history documentaries first, personal finance third.

## Agenda
1. Are space/astronomy, history documentaries and personal-finance explainers the right 3, or should
   one be swapped (psychology, geography/country data, true crime, something not on the list)?
2. Fastest YPP route per niche: long-form only, long + Shorts, or long + Shorts + 24/7 live? Give
   a realistic month-by-month expectation for a new channel posting 1 long + 1-2 Shorts per day.
3. 24/7 live: which live board per niche actually earns watch hours and passes the inauthentic-content
   rule (space: ISS/asteroids/space weather/launches; history: "on this day"; finance: markets/macro)?
   Is a looping or slowly-changing board a monetization risk? Does a >12 h stream archive?
4. "Sleep documentary" long videos (1-3 h): worth it for watch hours, or a policy/retention trap for
   an AI-voiced channel?
5. What makes each niche's videos clearly NOT "mass-produced / templated" in YouTube's eyes, given
   everything is automated? Name concrete per-video variation and value signals we must build.
6. Finance YMYL: can an advice-free "how money works" explainer channel with sources stay monetized?
   What exact rules should our script gate enforce?
7. Which free LLM API per clone (Gemini free tier, Groq, OpenRouter free, Cerebras, a self-hosted
   Qwen 27B) and what breaks first at 1 long + 2 Shorts per day?

Answer each agenda point by number: agree / disagree because ... / need data: ... . End with the
list of points still open.
