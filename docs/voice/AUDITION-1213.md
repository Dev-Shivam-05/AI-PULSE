# ToolDojo narrator audition (Gemini speech), 2026-12-13

Made with `scripts/voice_audition.py`, the method of Sitara's audition (SiteBlitz
`bots/sitara/voice-audition.mjs`, `voice-check.py`, `knowledge/voice/AUDITION.md`).

- **Same words for every voice.** The opening ~30 s of the 2026-12-11 evergreen "AI Art vs. Human:
  The Skill Swap" (OHDBy3Zsc4A), rewritten once into spoken words by the narrator's own rewrite
  (`factverse/spoken.py`, answer accepted by the fact gate: `model`). 86 written words became 99
  spoken words.
- **Same style line for every voice:** `relaxed and warm, a little quick, natural uneven pauses, like
  explaining tech to a friend` (16 words; Sitara: long notes make the voice drift).
- **Same chain as production:** `tts_gemini._speak` (gemini-3.8-flash-tts, lite fallback) and
  `tts_gemini.master` (high-pass, gentle compression, one gain to -16 LUFS, limiter).
- **Candidates:** three men and three women from the en-US voice library (`GET /v1beta/voices`),
  picked by their own library descriptions for a relaxed, conversational explainer.
  en-us-assistant-3 is Sitara's en-US winner.

## Results

Score = Sitara's formula: clarity gate, then 40 % listening mark, 20 % pitch spread, 15 % speed
changes, 10 % uneven pauses, 15 % clarity. `human` and `warm` are marks from a second Gemini model
that listened to the take (gemini-3.5-flash-lite). Clarity, rates, pauses and pitch were measured
with Whisper `small` on the GPU. LUFS and the longest silence (silencedetect -40 dB) are the repo's
own checks.

| voice | sex | library description | score | human | warm | clarity | pitch span (st) | speed variation | pauses /10 s | pause unevenness | words/s speaking | words/s overall | LUFS | longest silence (s) | model that answered |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| en-us-assistant-1 | f | 29, mentor, textured, resonant | 81 | 9 | 9 | 0.99 | 11.8 | 0.14 | 1.6 | 0.22 | 2.59 | 2.31 | -15.8 | 0.49 | flash-lite-tts |
| **en-us-techagent-10** | m | 30, tech support agent, relaxed | 80 | 9 | 8 | 0.99 | 9.5 | 0.13 | 1.6 | 0.29 | 3.01 | 2.68 | -15.8 | 0.68 | flash-tts |
| en-us-brio | m | 29, journalist, intimate talk show | 80 | 8 | 7 | 0.99 | 12.7 | 0.14 | 1.8 | 0.42 | 3.05 | 2.58 | -16.0 | 0.99 | flash-tts |
| zubenelgenubi | m | casual, conversational, laid-back | 80 | 9 | 8 | 0.99 | 10.9 | 0.11 | 1.6 | 0.28 | 3.01 | 2.70 | -15.6 | 0.92 | flash-tts |
| callirrhoe | f | easy-going, relaxed, casual | 80 | 9 | 8 | 0.99 | 8.8 | 0.14 | 1.8 | 0.34 | 2.96 | 2.60 | -15.7 | 0.72 | flash-lite-tts |
| en-us-assistant-3 | f | 22, crisp and eager (Sitara en-US) | 77 | 8 | 7 | 0.99 | 13.0 | 0.10 | 1.6 | 0.33 | 2.89 | 2.64 | -15.7 | 0.45 | flash-tts |

The listener's "robot signs": en-us-brio "slightly even tempo"; none for the others.
Two takes (callirrhoe, en-us-assistant-1) were answered by the lite model because the free key
answered 429 on the 5th call in a row. A minute later the full model answered again, so this was a
per-minute limit; `tts_gemini` now waits once (`RATE_WAIT_S`) before it drops to the lite model.

## Choice

- **Narrator: en-us-techagent-10 (male).** Five voices are within 4 points, so the score alone
  does not decide. This one has the top listening mark (9) on the production model, the most
  natural pace of the field (3.0 words/s while speaking, 2.68 overall with pauses), a 0.68 s
  longest pause and -15.8 LUFS. Its library persona is a 30-year-old tech support agent, which is
  the closest match to "explains tech to a friend". The narrator was female before (Kokoro
  af_heart), so this is also a change of narrator the owner may want to reverse (one config key).
  en-us-assistant-1 scored one point higher, but on the lite model and at 2.31 words/s overall,
  the slowest take.
- **Second voice of a two-voice news script: en-us-assistant-1 (female).** It is the best female
  take. Kokoro's news pair was one female and one male voice too, so the two narrators stay easy
  to tell apart.
- **Limits of this audition.** The marks are proxies. Nobody listened with human ears in this
  session: the "listening" column is a second model, as in Sitara's audition. The owner's ear
  decides. To swap the voice, set `gemini_voice_name` (and `gemini_voice_b`) in config.json; no
  code change is needed.

## Full-model retake of the two female voices (for the FEMALE option)

callirrhoe and en-us-assistant-1 were first answered by the lite model, so both were made again on
gemini-3.8-flash-tts only (same spoken text, same style line, same chain); the four full-model takes
above were reused unchanged and everything was measured and judged again.

| voice | score | human | warm | clarity | pitch span (st) | speed variation | words/s speaking | LUFS | longest silence (s) | listener's robot signs |
|---|---|---|---|---|---|---|---|---|---|---|
| callirrhoe | 78 | 8 | 7 | 0.98 | 10.3 | 0.12 | 3.13 | -15.9 | 0.48 | none |
| en-us-assistant-1 | 78 | 8 | 7 | 0.99 | 10.1 | 0.11 | 2.81 | -15.9 | 0.47 | "small glitched emphasis on word 'AI'" |

- **Female narrator, if the owner picks FEMALE: callirrhoe.** Same score; no robot sign, while
  en-us-assistant-1's one glitch is on "AI", the word this channel says most (Whisper heard its
  "an AI" as "in AI"). callirrhoe's 3.13 words/s is also nearest the pace the word budget was
  measured on (techagent-10, 3.01).
- **The listening mark is noisy.** The same unchanged files scored differently in this second
  judging (en-us-techagent-10 80 -> 76, en-us-assistant-3 77 -> 85). Differences of a few points
  between voices mean nothing; the owner's ear decides.
- With callirrhoe as narrator, a two-voice news script pairs it with en-us-assistant-1 (`gemini_voice_b`),
  so both news voices are female. Set `gemini_voice_b` to `en-us-techagent-10` to keep a male/female pair.
