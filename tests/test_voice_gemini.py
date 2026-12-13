"""The Gemini narrator (flag `gemini_voice`, OFF in the committed config until the owner picks
the voice; the switch is its own one-line commit): Sitara's method (spoken
rewrite + one short style line + auditioned voice), Kokoro fallback, word budget, cache.
No network, no ffmpeg."""
import json
from pathlib import Path

import pytest

from factverse import ai_pipeline as ap
from factverse import captions, spoken
from factverse import config as fv
from factverse import tts_gemini as tg

SECOND = b"\x01\x00" * tg.RATE_HZ


def _heard(text):
    """Whisper's answer for a take that said every word of `text`."""
    return [(i * 0.3, i * 0.3 + 0.25, w) for i, w in enumerate(text.split())]


@pytest.fixture
def gem(monkeypatch, tmp_path):
    """Flag on, one fake key, temp and logs in tmp_path, no rewrite model, 10 s of audio per call."""
    monkeypatch.setenv("GEMINI_VOICE", "1")
    # the voice switch branches set gemini_voice_name in config.json: tests use the code defaults
    monkeypatch.setenv("GEMINI_VOICE_NAME", "")
    monkeypatch.setenv("GEMINI_VOICE_B", "")
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    monkeypatch.setattr(fv, "GEMINI_KEY", "k-test")
    monkeypatch.setattr(fv, "TEMP", tmp_path)
    monkeypatch.setattr(fv, "LOGS", tmp_path)
    monkeypatch.setattr(tg, "_exhausted", set())
    monkeypatch.setattr(tg, "_last", {})
    monkeypatch.setattr(tg.time, "sleep", lambda s: None)
    monkeypatch.setattr(tg, "_ask", lambda prompt: None)
    calls = []

    def post(parts, voice, model, key, voices=None):
        calls.append((model, voice, parts, voices))
        return 200, SECOND * 10

    monkeypatch.setattr(tg, "_post", post)
    monkeypatch.setattr(tg, "master", lambda wav: True)      # tests never run ffmpeg
    return calls


def _log(tmp_path):
    return [json.loads(x) for x in (tmp_path / "voice_engine.jsonl").read_text(encoding="utf-8").splitlines()]


# --------------------------------------------------------------- numbers ----
@pytest.mark.parametrize("n, lang, want", [
    (0, "en", "zero"), (42, "en", "forty-two"), (1258, "en", "one thousand two hundred and fifty-eight"),
    (7999, "hi", "सात हज़ार नौ सौ निन्यानवे"), (250000, "hi", "दो लाख पचास हज़ार"),
])
def test_gemini_number_words(n, lang, want):
    assert spoken.number_words(n, lang) == want


@pytest.mark.parametrize("text, want", [
    ("It raised $1.5 billion.", "It raised one point five billion dollars."),
    ("Up 40% this year", "Up forty percent this year"),
    ("1,258 stars", "one thousand two hundred and fifty-eight stars"),
    ("₹500 only", "five hundred rupees only"),
    ("12,103.6 km wide", "twelve thousand one hundred and three point six km wide"),
])
def test_gemini_figures_are_spoken_in_words(text, want):
    assert spoken.say_numbers(text) == want


def test_gemini_years_versions_and_model_names_keep_their_digits():
    text = "In 2026, GPT-5.6 on an RTX 4090 ran Python 3.12 for 7 hours at 737 K."
    assert spoken.say_numbers(text) == text


def test_gemini_clean_drops_what_is_never_said():
    out = spoken.clean("Try **this** (free) tool 🚀 https://x.io/a #AI . . . Next scene.")
    assert out == "Try this, free, tool\n\nNext scene."


# --------------------------------------------------------------- rewrite ----
SRC = "Venus reached 737 K because the gas on Venus traps heat. Its sister Earth did not."


def test_gemini_good_rewrite_is_used_and_asked_to_keep_figures():
    seen = []

    def ask(prompt):
        seen.append(prompt)
        return "So Venus reached 737 K. The gas on Venus traps heat. <breath> Its sister Earth didn't."

    say, how = spoken.spoken(SRC, "en", ask)
    assert how == "model" and "<breath>" in say and "737 K" in say
    assert "exactly as written" in seen[0] and SRC in seen[0]


@pytest.mark.parametrize("answer, why", [
    ("Venus reached 740 K because the gas on Venus traps heat. Its sister Earth did not.", "figures"),
    ("Venus got very hot because the gas on Venus traps heat. Its sister Earth did not.", "figures"),
    ("Venus reached 737 K because the gas traps heat over a thousand years. Its sister Earth did not.",
     "new number"),
    ("It reached 737 K because the gas up there traps all the heat. Its sister planet did not.", "names"),
    ("Venus 737 K.", "length"),
    ("Venus reached 737 K because the gas on Venus traps heat.\n\nIts sister Earth did not.", "paragraphs"),
    ("", "empty"),
])
def test_gemini_doubtful_rewrite_falls_back_to_plain_code(answer, why):
    assert why in spoken.rewrite_problem(answer, SRC)
    say, how = spoken.spoken(SRC, "en", lambda p: answer)
    assert how.startswith("code") and "737 K" in say and "didn't" not in say[:5]


def test_gemini_rewrite_keeps_one_paragraph_per_scene():
    src = "First scene says 3 things. . . . Second scene ends it."
    p = spoken.rewrite_prompt(spoken.clean(src), "en")
    assert "Keep exactly 2 paragraphs" in p
    say, how = spoken.spoken(src, "en", lambda _: "So the first scene says 3 things.\n\nAnd the second scene ends it.")
    assert how == "model" and say.count("\n\n") == 1


def test_gemini_rewrite_keeps_the_speaker_labels():
    src = "A: Did you see GPT-6.3?\n\nB: It reads video now."
    assert "keeps its speaker label" in spoken.rewrite_prompt(src, "en")
    assert spoken.rewrite_problem("B: So did you see GPT-6.3?\n\nA: Yeah, it reads video now.", src) == \
        "speaker labels changed"
    say, how = spoken.spoken(src, "en", lambda _: "A: So, did you see GPT-6.3?\n\nB: Yeah. It reads video now.")
    assert how == "model" and say.startswith("A: ") and "\n\nB: " in say


def test_gemini_rewrite_is_sitaras_prompt_with_a_short_tag_budget():
    p = spoken.rewrite_prompt("A line.", "en")
    assert "Talk, do not write" in p and "one friend" in p and "No other tags" in p
    assert "Add no new fact" in p and "Drop nothing that matters" in p
    # the 12-10 branch's forced asides and 15-30 word sentences are gone (Sitara wins)
    assert "15 to 30 words" not in p and "Wild, right?" not in p
    assert spoken.ALLOWED_TAGS == ("<short pause>", "<breath>")


def test_gemini_rewrite_model_error_never_raises():
    def boom(prompt):
        raise TimeoutError()

    say, how = spoken.spoken("It is not free.", "en", boom)
    assert (say, how) == ("It's not free.", "code (TimeoutError)")


def test_gemini_roman_hindi_is_spoken_from_devanagari():
    roman = "Aap is video mein samjhenge ki AI ko kitna paani chahiye."
    deva = "आप इस video में समझेंगे कि AI को कितना पानी चाहिए।"
    seen = []
    say, how = spoken.spoken(roman, "hi", lambda p: seen.append(p) or deva)
    assert (say, how) == (deva, "model") and "Devanagari" in seen[0]
    assert spoken.spoken(roman, "hi", lambda p: roman)[1].startswith("code (not in the language")


def test_gemini_latin_hindi_answer_is_asked_once_more():
    answers = ["Aap dekhiye.", "आप देखिए।"]
    asked = []
    say, how = spoken.spoken("Aap dekhiye.", "hi", lambda p: asked.append(p) or answers[len(asked) - 1])
    assert (say, how, len(asked)) == ("आप देखिए।", "model", 2) and "own script" in asked[1]


def test_gemini_chunks_split_only_between_sentences():
    text = "It costs 1,258.50 dollars today. " * 20
    parts = spoken.chunks(text, 120)
    assert len(parts) > 1 and all(len(p) <= 120 and p.rstrip().endswith("today.") for p in parts)


def test_gemini_strip_tags_leaves_only_the_words():
    assert spoken.strip_tags("So <short pause> it works. <breath> Yes.") == "So it works. Yes."


# --------------------------------------------------------------- request ----
def test_gemini_one_short_style_travels_in_metadata_not_in_the_words():
    parts = tg.paragraphs_to_parts("Hello there.\n\nSecond thought.", tg.STYLE)
    body = tg.request_body(parts, "en-us-techagent-10")
    assert body["contents"][0]["parts"] == [{"text": "Hello there. <short pause>\n\nSecond thought.",
                                             "speech_metadata": {"style": tg.STYLE}}]
    assert body["generationConfig"]["speechConfig"]["voiceConfig"] == {"voice": "en-us-techagent-10"}
    # Sitara: a SHORT style line (long notes make the voice drift)
    assert len(tg.STYLE.split()) <= 15 and "friend" in tg.STYLE


def test_gemini_two_speaker_request_names_each_turn():
    parts = tg.turns_to_parts("A: Did you see it?\n\nB: I did.", tg.STYLE)
    body = tg.request_body(parts, "", {"A": "va", "B": "vb"})
    assert [p["speech_metadata"]["speaker"] for p in body["contents"][0]["parts"]] == ["A", "B"]
    assert body["contents"][0]["parts"][1]["text"] == "I did."          # no "B:" read aloud
    assert body["generationConfig"]["speechConfig"] == {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
        {"speaker": "A", "voiceConfig": {"voice": "va"}}, {"speaker": "B", "voiceConfig": {"voice": "vb"}}]}}


def test_gemini_models_are_sitaras_order():
    assert tg.MODELS == ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
    assert tg.REWRITE_MODELS == ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite")


def test_gemini_voice_and_overrides(monkeypatch):
    monkeypatch.setenv("GEMINI_VOICE_NAME", "")
    assert tg.profile("en") == (tg.VOICE_A, tg.STYLE)
    assert tg.profile("hi")[0] == "Leda"
    monkeypatch.setenv("GEMINI_VOICE_NAME", "Kore")
    assert tg.profile("en")[0] == "Kore"


def test_gemini_flag_is_a_plain_switch_and_off_by_default():
    root = Path(__file__).resolve().parent.parent
    cfg = json.loads((root / "config.json").read_text(encoding="utf-8"))
    example = json.loads((root / "config.example.json").read_text(encoding="utf-8"))
    # merging the branch changes nothing; switching on is one line in config.json
    assert isinstance(cfg["gemini_voice"], bool) and cfg["tts_provider"] == "kokoro"   # kokoro = the fallback
    assert example["gemini_voice"] is False


def test_gemini_keys_take_the_comma_list_first(monkeypatch):
    monkeypatch.setattr(fv, "GEMINI_KEY", "single")
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    assert tg.keys() == ["single"]
    monkeypatch.setenv("GEMINI_API_KEYS", "k1, k2")
    assert tg.keys() == ["k1", "k2"]


# --------------------------------------------------------------- fallback ----
def test_gemini_429_on_one_model_moves_to_the_next(gem, monkeypatch, tmp_path):
    monkeypatch.setattr(tg, "_post", lambda parts, voice, model, key, voices=None:
                        (429, None) if model == tg.MODELS[0] else (200, SECOND * 5))
    assert tg.synth("One short line to say.", str(tmp_path / "v.wav"))
    # one wait and a second try on the full model (a per-minute limit), then the lite model
    assert tg.last()["model"] == tg.MODELS[1] and tg.last()["calls"] == 3


def test_gemini_a_per_minute_429_waits_and_keeps_the_full_model(gem, monkeypatch, tmp_path):
    answers = [(429, None), (200, SECOND * 5)]
    waited = []
    monkeypatch.setattr(tg.time, "sleep", waited.append)
    monkeypatch.setattr(tg, "_post", lambda *a, **k: answers.pop(0))
    assert tg.synth("One short line to say.", str(tmp_path / "v.wav"))
    assert tg.last()["model"] == tg.MODELS[0] and waited == [tg.RATE_WAIT_S]


def test_gemini_429_everywhere_returns_none_and_stops_asking(gem, monkeypatch, tmp_path):
    hits = []
    monkeypatch.setattr(tg, "_post", lambda *a: hits.append(a) or (429, None))
    assert tg.synth("One line.", str(tmp_path / "v.wav")) is None
    assert "429" in tg.last()["reason"] and tg.last()["engine"] == "fallback"
    assert tg.synth("Another line.", str(tmp_path / "v.wav")) is None
    assert len(hits) == 2 * len(tg.MODELS)       # one retry each, then never again


def test_gemini_no_key_returns_none(gem, monkeypatch, tmp_path):
    monkeypatch.setattr(fv, "GEMINI_KEY", "")
    assert tg.synth("One line.", str(tmp_path / "v.wav")) is None and gem == []
    assert tg.last()["reason"] == "no Gemini key"


def test_gemini_cut_off_audio_is_refused(gem, monkeypatch, tmp_path):
    monkeypatch.setattr(tg, "_post", lambda *a, **k: (200, SECOND))
    assert tg.synth("word " * 100, str(tmp_path / "v.wav")) is None


def test_gemini_one_failed_chunk_fails_the_whole_video(gem, monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_CHUNK_CHARS", "30")
    monkeypatch.setattr(tg, "_post", lambda parts, *a, **k:
                        (500, None) if "second" in parts[0][0] else (200, SECOND * 5))
    assert tg.synth("The first sentence here. The second sentence here.", str(tmp_path / "v.wav")) is None
    assert not (tmp_path / "v.wav").exists()


def test_gemini_cache_by_text_hash_spends_no_second_call(gem, tmp_path):
    for _ in range(2):
        assert tg.synth("Same words both times.", str(tmp_path / "v.wav"))
    assert len(gem) == 1 and tg.last()["cached"] == 1 and tg.last()["calls"] == 0
    assert tg.last()["scenes"] == ["Same words both times."]
    assert tg.synth("Different words this time.", str(tmp_path / "v.wav")) and len(gem) == 2


def test_gemini_post_error_prints_no_request_detail(gem, monkeypatch, tmp_path, capsys):
    def boom(*a, **k):
        raise ConnectionError("url with k-test inside")

    monkeypatch.setattr(tg, "_post", boom)
    assert tg.synth("One line.", str(tmp_path / "v.wav")) is None
    assert "k-test" not in capsys.readouterr().out


def test_gemini_failed_mastering_keeps_the_raw_take(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise OSError("no ffmpeg")

    monkeypatch.setattr(tg.subprocess, "run", boom)
    wav = tmp_path / "v.wav"
    wav.write_bytes(b"raw")
    assert tg.master(str(wav)) is False and wav.read_bytes() == b"raw"


def test_gemini_master_is_a_pure_ffmpeg_command_to_the_repo_target():
    cmd = tg.master_args("in.wav", "out.wav")
    graph = cmd[cmd.index("-af") + 1]
    assert "highpass=f=70" in graph and "acompressor" in graph and cmd[-1] == "out.wav"
    # Sitara speeds nothing up and adds no room tone
    assert "atempo" not in graph and "anoisesrc" not in " ".join(cmd)
    assert "volume=8.20dB,alimiter" in " ".join(tg.level_args("a.wav", "b.wav", 8.2))
    assert tg.loudness("  I:   -30.0 LUFS\n...\nSummary:\n    I:         -22.2 LUFS\n") == -22.2
    assert tg.TARGET_LUFS == -16.0       # the level l2.py loudnorms the spliced insight clip to


# --------------------------------------------------------------- pipeline ----
def _kokoro_only(monkeypatch, tmp_path):
    """Kokoro answers (the production fallback); edge and the paid voice are off."""
    monkeypatch.setattr(ap.tts_kokoro, "available", lambda: True)
    monkeypatch.setattr(ap.tts_eleven, "available", lambda: False)
    monkeypatch.setattr(ap.voice, "available", lambda: False)
    spoken_by = []

    def kokoro_multi(segs, out, speed=None):
        spoken_by.append(segs)
        Path(out).write_bytes(b"wav")
        return out

    monkeypatch.setattr(ap.tts_kokoro, "synth_multi", kokoro_multi)
    monkeypatch.setattr(ap.tts_kokoro, "synth", lambda text, out, **k: kokoro_multi([("af_heart", text)], out))
    return spoken_by


def test_gemini_speaks_the_video_and_is_logged(gem, monkeypatch, tmp_path):
    monkeypatch.setattr(captions, "transcribe_words", lambda a: _heard("Hello there friend."))
    audio, words = ap.synthesize_voice("Hello there friend.", {"scenes": []})
    assert audio.endswith("voice.wav") and words == _heard("Hello there friend.") and len(gem) == 1
    row = _log(tmp_path)[-1]
    assert row["engine"] == "gemini" and row["voice"] == tg.VOICE_A and row["model"] == tg.MODELS[0]


def test_gemini_429_falls_back_to_kokoro_and_logs_why(gem, monkeypatch, tmp_path):
    kokoro = _kokoro_only(monkeypatch, tmp_path)
    monkeypatch.setattr(tg, "_post", lambda *a, **k: (429, None))
    audio, words = ap.synthesize_voice("Hello there friend.", {"scenes": []})
    assert audio.endswith("voice.wav") and words is None and kokoro == [[("af_heart", "Hello there friend.")]]
    rows = _log(tmp_path)
    assert rows[-2]["engine"] == "gemini-failed" and "429" in rows[-2]["reason"]


def test_gemini_untimeable_audio_falls_back_to_kokoro(gem, monkeypatch, tmp_path):
    kokoro = _kokoro_only(monkeypatch, tmp_path)
    monkeypatch.setattr(captions, "transcribe_words", lambda a: [])
    monkeypatch.setattr(tg, "_decode", lambda wav: None)
    audio, _ = ap.synthesize_voice("Hello there friend.", {"scenes": []})
    assert audio.endswith("voice.wav") and kokoro and tg.last()["spoke"] is False
    assert _log(tmp_path)[-2]["reason"] == "no word timings"


def test_gemini_flag_off_never_reaches_gemini(gem, monkeypatch, tmp_path):
    _kokoro_only(monkeypatch, tmp_path)
    monkeypatch.setenv("GEMINI_VOICE", "0")
    ap.synthesize_voice("Hello there friend.", {"scenes": []})
    assert gem == []


def test_gemini_two_voice_script_uses_two_speaker_mode(gem, monkeypatch, tmp_path):
    monkeypatch.setattr(captions, "transcribe_words", lambda a: _heard("Hi there. Hello. Bye."))
    script = {"scenes": [{"speaker": "a", "narration": "Hi there."}, {"speaker": "b", "narration": "Hello."},
                         {"speaker": "a", "narration": "Bye."}]}
    audio, words = ap.synthesize_voice("Hi there. . . . Hello. . . . Bye.", script)
    assert audio and len(gem) == 1
    _, _, parts, voices = gem[0]
    assert voices == {"A": tg.VOICE_A, "B": tg.VOICE_B} and [p[2] for p in parts] == ["A", "B", "A"]
    assert tg.last()["scenes"] == ["Hi there.", "Hello.", "Bye."]


def test_gemini_two_voice_failure_falls_back_to_kokoros_two_voices(gem, monkeypatch, tmp_path):
    kokoro = _kokoro_only(monkeypatch, tmp_path)
    monkeypatch.setattr(tg, "_post", lambda *a, **k: (503, None))
    script = {"scenes": [{"speaker": "a", "narration": "Hi."}, {"speaker": "b", "narration": "Hello."}]}
    ap.synthesize_voice("Hi. . . . Hello.", script)
    assert len(kokoro[0]) == 2          # synth_multi with both Kokoro voices


def test_gemini_spoken_scenes_feed_scene_timing_only_when_they_match(gem, tmp_path):
    script = {"scenes": [{"narration": "One."}, {"narration": "Two."}]}
    assert tg.synth("One. . . . Two.", str(tmp_path / "v.wav"))
    assert ap.spoken_scenes(script) == ["One.", "Two."]
    assert ap.spoken_scenes({"scenes": [{"narration": "Only one."}]}) is None


def test_gemini_hindi_is_not_burned_with_captions_it_cannot_time(gem, monkeypatch, tmp_path):
    monkeypatch.setenv("VOICE_LANGUAGE", "hi")
    monkeypatch.setattr(captions, "transcribe_words", lambda a: [(0.0, 1.0, "AI")])
    assert tg.synth("आप सुन रहे हैं।", str(tmp_path / "v.wav"))
    assert tg.word_timings(str(tmp_path / "v.wav")) == []


def test_gemini_word_timings_retry_on_decoded_samples(gem, monkeypatch):
    samples = object()
    monkeypatch.setattr(tg, "_decode", lambda wav: samples)
    monkeypatch.setattr(captions, "transcribe_words",
                        lambda a: [(0.0, 1.0, "ok")] if a is samples else [])
    assert tg.word_timings("v.wav") == [(0.0, 1.0, "ok")]


def test_gemini_rewrite_tries_a_second_model(monkeypatch):
    seen = []
    monkeypatch.setattr(tg.llm, "generate_exact", lambda prompt, model, **kw:
                        seen.append(model) or (None if len(seen) == 1 else "ok"))
    assert tg._ask("p") == "ok" and seen == list(tg.REWRITE_MODELS)


# ------------------------------------------------------------- word budget ----
def test_word_budget_is_unchanged_for_kokoro(monkeypatch):
    monkeypatch.setenv("GEMINI_VOICE", "0")
    assert ap.word_budget("news") == (620, 900) and ap.word_budget("tool") == (600, 900)


def test_word_budget_scales_only_the_floor_with_the_gemini_voice_speed(gem):
    lo, hi = ap.word_budget("evergreen")
    scale = tg.WORDS_PER_S / tg.KOKORO_WORDS_PER_S
    assert (lo, hi) == (round(620 * scale), 900) == (699, 900)
    # Gemini never runs under the old 4:08 floor
    assert lo / tg.WORDS_PER_S >= 620 / 2.5 - 1


@pytest.mark.parametrize("fmt", ["news", "evergreen", "roundup", "tool", "debate"])
def test_word_budget_kokoro_fallback_never_runs_past_six_minutes(gem, fmt):
    """Review 12-13: the budget is set before any audio exists. On a rate-limited day Gemini
    fails AFTER the script was written to Gemini's budget and Kokoro reads it at 2.5 words/s:
    the longest script the budget allows must still fit the old 4:08-6:00 band."""
    lo, hi = ap.word_budget(fmt)
    assert hi / tg.KOKORO_WORDS_PER_S <= 6 * 60          # 900 words = 6:00 exactly
    assert lo / tg.KOKORO_WORDS_PER_S >= 600 / 2.5       # and never under the Kokoro floor
    assert lo <= hi


def test_word_budget_falls_back_to_kokoro_when_there_is_no_key(gem, monkeypatch):
    monkeypatch.setattr(fv, "GEMINI_KEY", "")
    assert ap.word_budget("news") == (620, 900)


# --------------------------------------------------- review 12-13 fixes ----
TWENTY = " ".join(f"word{i}" for i in range(20)) + "."


@pytest.mark.parametrize("heard, engine", [(12, "gemini-failed"), (17, "gemini")])
def test_gemini_cut_off_take_is_caught_by_the_words_heard(gem, monkeypatch, tmp_path, heard, engine):
    """A 200/STOP answer that stopped at 60 % passes _speak's 0.2 s/word floor; Whisper hears
    12 of 20 words and Kokoro speaks. 85 % (17 of 20, a few words merged by Whisper) is kept."""
    kokoro = _kokoro_only(monkeypatch, tmp_path)
    monkeypatch.setattr(captions, "transcribe_words", lambda a: _heard(TWENTY)[:heard])
    audio, words = ap.synthesize_voice(TWENTY, {"scenes": []})
    row = [r for r in _log(tmp_path) if r["engine"].startswith("gemini")][-1]
    assert row["engine"] == engine
    if engine == "gemini":
        assert len(words) == 17 and not kokoro
    else:
        assert words is None and kokoro and row["reason"] == "cut-off take: heard 12 of 20 words"


def test_gemini_heard_share_is_eighty_percent():
    assert tg.HEARD_SHARE == 0.8


def test_gemini_a_later_chunk_failing_redoes_the_whole_video_on_one_model(gem, monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_CHUNK_CHARS", "30")
    asked = []

    def post(parts, voice, model, key, voices=None):
        asked.append((model, parts[0][0]))
        if model == tg.MODELS[0] and "second" in parts[0][0]:
            return 503, None
        return 200, SECOND * 5

    monkeypatch.setattr(tg, "_post", post)
    assert tg.synth("The first sentence here. The second sentence here.", str(tmp_path / "v.wav"))
    g = tg.last()
    # chunk 1 was made on the full model, chunk 2 failed there: BOTH were made again on lite
    assert g["model"] == tg.MODELS[1] and g["models"] == [tg.MODELS[1]] * 2 and g["redo"] == [tg.MODELS[0]]
    assert [m for m, _ in asked] == [tg.MODELS[0], tg.MODELS[0], tg.MODELS[1], tg.MODELS[1]]


def test_gemini_cache_is_per_model(gem, monkeypatch, tmp_path):
    assert tg.synth("Same words both times.", str(tmp_path / "v.wav"))
    flash = tg.cache_path("Same words both times.", "en", tg.VOICE_A, tg.STYLE, "1v|" + tg.MODELS[0])
    lite = tg.cache_path("Same words both times.", "en", tg.VOICE_A, tg.STYLE, "1v|" + tg.MODELS[1])
    assert flash.exists() and not lite.exists()


@pytest.mark.parametrize("mime", ["audio/L16;codec=pcm;rate=24000", "audio/pcm"])
def test_gemini_bare_pcm_needs_an_l16_type_and_whole_samples(mime):
    assert tg.pcm_from(b"\x01\x00\x02\x00", mime) == b"\x01\x00\x02\x00"
    with pytest.raises(ValueError):
        tg.pcm_from(b"\x01\x00\x02", mime)                      # torn sample


@pytest.mark.parametrize("mime", ["audio/mpeg", "application/json", ""])
def test_gemini_other_audio_types_are_refused(mime):
    with pytest.raises(ValueError):
        tg.pcm_from(b"ID3\x04\x00\x00", mime)


def test_gemini_wav_answer_is_read_whatever_the_type(tmp_path):
    wav = tmp_path / "a.wav"
    tg._write_wav(str(wav), SECOND)
    assert tg.pcm_from(wav.read_bytes(), "audio/wav") == SECOND


def test_gemini_post_hands_the_mime_type_to_pcm_from(monkeypatch):
    import base64
    import requests

    body = json.dumps({"candidates": [{"finishReason": "STOP", "content": {"parts": [
        {"inlineData": {"mimeType": "audio/mpeg", "data": base64.b64encode(b"ID3xx").decode()}}]}}]}).encode()

    class Resp:
        status_code = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def iter_content(self, n):
            yield body

    monkeypatch.setattr(requests, "post", lambda *a, **k: Resp())
    with pytest.raises(ValueError):
        tg._post([("Hi.", tg.STYLE, "")], tg.VOICE_A, tg.MODELS[0], "k")


@pytest.mark.parametrize("lufs, gain", [(-70.0, 20.0), (-36.4, 20.0), (-22.4, 6.8), (-15.6, 0.0), (10.0, -20.0)])
def test_gemini_mastering_gain_is_clamped(lufs, gain):
    assert tg.gain_to_target(lufs) == pytest.approx(gain)
