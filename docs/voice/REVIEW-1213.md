# Smaller problems in the latest normal uploads (2026-12-13)

Watched: 6SKLfKVJr_M (12-10 evergreen), OHDBy3Zsc4A (12-11 evergreen), K7pKq7RZDbw (12-12 news,
two voices). The 12-13 roundup (yrETyOYq3I8) was still private, so the 12-10 video replaced it.
How: 1080p downloads of the public videos, ebur128 and silencedetect, Whisper `small` on the GPU,
frames at word starts and every 20 s. Evidence files are in `E:\House\E\Temp\voice1213\` (not committed).

## Fixed on this branch

| # | Problem | Evidence (before) | Fix | Proof (after) |
|---|---|---|---|---|
| 1 | Markdown and symbols read aloud and burned into the captions | OHDBy3Zsc4A 3:52 "AI *asterisk* with *asterisk* human"; 2:00 "A/B testing" spoken and captioned "a slash B" | `ai_pipeline.speakable` cleans every scene's narration in `_validate_script`, before any engine or caption sees it. Names with underscores, paths, C# and numbers stay as they are | `'The future is likely AI with human.'`, `'allowing for quick A-B testing.'`; `tests/test_video_fixes_1213.py` |
| 2 | Subscribe line mid-video, then 114 s more, and no ending | K7pKq7RZDbw: "Subscribe to Tool Dojo..." at 4:20 of 6:23; the video stops mid-list at 6:16 | The expand pass is told that new scenes go before the final scene. `closing_last` then moves the subscribe scene back to the end if the model appends after it anyway | On the K7 text split into 10 scenes: subscribe went from scene 7 to scene 10, with the log line `closing scene moved back to the end`; tests |
| 3 | Voice too quiet (-22 LUFS), so the logo sting comes in 7-9 LU above it | old render: voice I = -22.1 LUFS, sting peak momentary -13.1 = **+9.0 LU**. Published: -22.1 / -22.2 / -23.0 LUFS | Both the Gemini narrator and the Kokoro fallback are mastered to -16 LUFS, the level `l2.py` uses for the insight clip in the same video | new.mp4: I = **-16.1 LUFS**, sting **+3.0 LU** over the voice |

## Found, not fixed

| Problem | Where | Why not now |
|---|---|---|
| Second Kokoro voice (am_michael) about 2 dB quieter than af_heart, so the level dips at every turn | K7 every turn (female -22.0, male -24.1 dBFS median) | Gemini two-speaker mode speaks both voices in one take. The Kokoro fallback still has the dip; a per-turn gain in `tts_kokoro.synth_multi` is the fix |
| Product names split in captions: "GPT 6 3", "Claude Fable 5" / "2" across chunks, "open AI's" | K7 0:06, 0:25, 2:08 | `captions.correct_words` aligns only equal-length blocks; it needs a number-joining rule |
| Off-topic stock: trading floor and candlestick charts in an AI news video, a "diet" slogan, a clothing store | K7 0:06, 1:30, 2:48, 3:53; 6SKL 0:19 | A visual-query issue (Pexels), not voice; needs a stock blocklist |
| Logo sting after the hook: about 3 s with no speech and a 0.5 s black flash | all three, ~0:16-0:19 | Loudness is fixed above (+3 LU now). The gap itself is the cold-open design (`branding.add_intro_outro`) |
| 1.3 s of black before the end card; end card only 4.7-5 s | all three | Branding asset timing |
| Captions run across sentences with no punctuation ("digital brain cool You'll") | 6SKL throughout | Caption chunking ignores sentence ends |
| Globe and map shots repeated in the last 45 s | 6SKL 3:38-4:23 | Stock variety |

Caption timing was checked at 24 word starts and was within about 0.1 s every time: not a problem.
No silence over 1.0 s was found in any of the three (silencedetect -40 dB, 0.8 s).
