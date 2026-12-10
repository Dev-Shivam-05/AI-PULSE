"""The Gemini narrator (flag `gemini_voice`): spoken rewrite, fallback, cache. No network, no ffmpeg."""
import json
from pathlib import Path

import pytest

from factverse import ai_pipeline as ap
from factverse import captions, spoken
from factverse import config as fv
from factverse import tts_gemini as tg

SECOND = b"\x01\x00" * tg.RATE_HZ


@pytest.fixture
def gem(monkeypatch, tmp_path):
    """Flag on, one fake key, temp and logs in tmp_path, no rewrite model, 10 s of audio per call."""
    monkeypatch.setenv("GEMINI_VOICE", "1")
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    monkeypatch.setattr(fv, "GEMINI_KEY", "k-test")
    monkeypatch.setattr(fv, "TEMP", tmp_path)
    monkeypatch.setattr(fv, "LOGS", tmp_path)
    monkeypatch.setattr(tg, "_exhausted", set())
    monkeypatch.setattr(tg, "_ask", lambda prompt: None)
    calls = []

    def post(parts, voice, model, key):
        calls.append((model, voice, parts))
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
    ("", "empty"),
])
def test_gemini_doubtful_rewrite_falls_back_to_plain_code(answer, why):
    assert why in spoken.rewrite_problem(answer, SRC)
    say, how = spoken.spoken(SRC, "en", lambda p: answer)
    assert how.startswith("code") and "737 K" in say and "didn't" not in say[:5]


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
    # an answer still in Latin letters is not a conversion
    assert spoken.spoken(roman, "hi", lambda p: roman)[1].startswith("code (not in the language")


def test_gemini_roman_gujarati_asks_for_gujarati_script():
    roman = "Tame AI ne roj vaapro chho."
    seen = []
    say, how = spoken.spoken(roman, "gu", lambda p: seen.append(p) or "તમે AI ને રોજ વાપરો છો.")
    assert how == "model" and "Gujarati letters" in seen[0]


def test_gemini_chunks_split_only_between_sentences():
    text = "It costs 1,258.50 dollars today. " * 20
    parts = spoken.chunks(text, 120)
    assert len(parts) > 1 and all(len(p) <= 120 and p.rstrip().endswith("today.") for p in parts)


# --------------------------------------------------------------- request ----
def test_gemini_style_travels_in_metadata_not_in_the_words():
    body = tg.request_body([("Hello there.", "warm")], "Leda")
    assert body["contents"][0]["parts"] == [{"text": "Hello there.", "speech_metadata": {"style": "warm"}}]
    assert body["generationConfig"]["speechConfig"]["voiceConfig"] == {"voice": "Leda"}


def test_gemini_voice_per_channel_and_language(monkeypatch):
    assert tg.profile("en")[0] == "en-us-assistant-3"
    monkeypatch.setattr(fv, "CHANNEL_ID", "cl-history", raising=False)
    assert tg.profile("en")[0] == "en-gb-storyteller-4"
    assert tg.profile("hi")[0] == "Leda"
    assert tg.profile("gu")[0] == "gu-in-techagent-1"
    monkeypatch.setenv("GEMINI_VOICE_NAME", "Kore")
    assert tg.profile("en")[0] == "Kore"


def test_gemini_flag_is_off_in_the_committed_config():
    cfg = json.loads((Path(__file__).resolve().parent.parent / "config.json").read_text(encoding="utf-8"))
    assert cfg["gemini_voice"] is False


# --------------------------------------------------------------- fallback ----
def test_gemini_429_on_one_model_moves_to_the_next(gem, monkeypatch, tmp_path):
    monkeypatch.setattr(tg, "_post", lambda parts, voice, model, key:
                        (429, None) if model == tg.MODELS[0] else (200, SECOND * 5))
    assert tg.synth("One short line to say.", str(tmp_path / "v.wav"))
    assert tg.last()["model"] == tg.MODELS[1] and tg.last()["calls"] == 2


def test_gemini_429_everywhere_returns_none_and_stops_asking(gem, monkeypatch, tmp_path):
    hits = []
    monkeypatch.setattr(tg, "_post", lambda *a: hits.append(a) or (429, None))
    assert tg.synth("One line.", str(tmp_path / "v.wav")) is None
    assert "429" in tg.last()["reason"] and tg.last()["engine"] == "fallback"
    assert tg.synth("Another line.", str(tmp_path / "v.wav")) is None
    assert len(hits) == len(tg.MODELS)


def test_gemini_cut_off_audio_is_refused(gem, monkeypatch, tmp_path):
    monkeypatch.setattr(tg, "_post", lambda *a: (200, SECOND))
    assert tg.synth("word " * 100, str(tmp_path / "v.wav")) is None


def test_gemini_one_failed_chunk_fails_the_whole_video(gem, monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_CHUNK_CHARS", "30")
    monkeypatch.setattr(tg, "_post", lambda parts, *a:
                        (500, None) if "second" in parts[0][0] else (200, SECOND * 5))
    assert tg.synth("The first sentence here. The second sentence here.", str(tmp_path / "v.wav")) is None
    assert not (tmp_path / "v.wav").exists()


def test_gemini_cache_by_text_hash_spends_no_second_call(gem, tmp_path):
    for _ in range(2):
        assert tg.synth("Same words both times.", str(tmp_path / "v.wav"))
    assert len(gem) == 1 and tg.last()["cached"] == 1 and tg.last()["calls"] == 0
    assert tg.synth("Different words this time.", str(tmp_path / "v.wav")) and len(gem) == 2


def test_gemini_post_error_prints_no_request_detail(gem, monkeypatch, tmp_path, capsys):
    def boom(*a):
        raise ConnectionError("url with k-test inside")

    monkeypatch.setattr(tg, "_post", boom)
    assert tg.synth("One line.", str(tmp_path / "v.wav")) is None
    assert "k-test" not in capsys.readouterr().out


# --------------------------------------------------------------- pipeline ----
def _edge_only(monkeypatch, tmp_path):
    monkeypatch.setattr(ap.tts_kokoro, "available", lambda: False)
    monkeypatch.setattr(ap.tts_eleven, "available", lambda: False)
    monkeypatch.setattr(ap.voice, "available", lambda: False)

    def edge(text, voice_name, rate, out):
        Path(out).write_bytes(b"mp3")
        return [(0.0, 0.4, "edge")]

    monkeypatch.setattr(captions, "synth_with_words", edge)


def test_gemini_speaks_the_video_and_is_logged(gem, monkeypatch, tmp_path):
    monkeypatch.setattr(captions, "transcribe_words", lambda a: [(0.0, 0.4, "hello")])
    audio, words = ap.synthesize_voice("Hello there friend.", {"scenes": []})
    assert audio.endswith("voice.wav") and words == [(0.0, 0.4, "hello")] and len(gem) == 1
    assert _log(tmp_path)[-1]["engine"] == "gemini"


def test_gemini_429_falls_back_to_the_current_engine(gem, monkeypatch, tmp_path):
    _edge_only(monkeypatch, tmp_path)
    monkeypatch.setattr(tg, "_post", lambda *a: (429, None))
    audio, words = ap.synthesize_voice("Hello there friend.", {"scenes": []})
    assert audio.endswith("voice.mp3") and words == [(0.0, 0.4, "edge")]
    assert _log(tmp_path)[-1]["engine"] == "edge"


def test_gemini_untimeable_audio_falls_back_to_the_current_engine(gem, monkeypatch, tmp_path):
    _edge_only(monkeypatch, tmp_path)
    monkeypatch.setattr(captions, "transcribe_words", lambda a: [])
    monkeypatch.setattr(tg, "_decode", lambda wav: None)
    audio, words = ap.synthesize_voice("Hello there friend.", {"scenes": []})
    assert audio.endswith("voice.mp3") and tg.last()["spoke"] is False


def test_gemini_word_timings_retry_on_decoded_samples(gem, monkeypatch):
    samples = object()
    monkeypatch.setattr(tg, "_decode", lambda wav: samples)
    monkeypatch.setattr(captions, "transcribe_words",
                        lambda a: [(0.0, 1.0, "ok")] if a is samples else [])
    assert tg.word_timings("v.wav") == [(0.0, 1.0, "ok")]


def test_gemini_hindi_is_not_burned_with_captions_it_cannot_time(gem, monkeypatch, tmp_path):
    monkeypatch.setenv("VOICE_LANGUAGE", "hi")
    monkeypatch.setattr(captions, "transcribe_words", lambda a: [(0.0, 1.0, "AI")])
    assert tg.synth("आप सुन रहे हैं।", str(tmp_path / "v.wav"))
    assert tg.word_timings(str(tmp_path / "v.wav")) == []


def test_gemini_flag_off_never_reaches_gemini(gem, monkeypatch, tmp_path):
    _edge_only(monkeypatch, tmp_path)
    monkeypatch.setenv("GEMINI_VOICE", "0")
    ap.synthesize_voice("Hello there friend.", {"scenes": []})
    assert gem == []


def test_gemini_two_speaker_script_stays_on_the_current_engine(gem, monkeypatch, tmp_path):
    _edge_only(monkeypatch, tmp_path)
    script = {"scenes": [{"speaker": "a", "narration": "Hi."}, {"speaker": "b", "narration": "Hello."}]}
    ap.synthesize_voice("Hi. Hello.", script)
    assert gem == []


# ------------------------------------------------------------- v3 delivery ----
def test_gemini_each_paragraph_gets_its_own_delivery():
    say = "Guess what.\n\nIt is just talk here.\n\nIt used 400 million gallons.\n\nAnd that is it."
    styles = [s for _, s in tg.directed(say, "natural", True, True)]
    assert [s.startswith(tg.MOODS[m]) for s, m in zip(styles, ("hook", "chat", "key", "wrap"))] == [True] * 4
    # a middle chunk of a long video neither hooks nor wraps up
    middle = [s for _, s in tg.directed("One thing.\n\nAnother thing.\n\nA third.", "", False, False)]
    assert middle == [tg.MOODS["chat"]] * 3


def test_gemini_master_is_a_pure_ffmpeg_command():
    cmd = tg.master_args("in.wav", "out.wav")
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "highpass=f=70" in graph and "acompressor" in graph and "anoisesrc" in cmd[cmd.index("lavfi") + 2]
    assert "normalize=0" in graph and "atempo" not in graph and cmd[-1] == "out.wav"
    assert "atempo=1.100" in " ".join(tg.master_args("in.wav", "out.wav", 1.1))
    assert "volume=8.20dB,alimiter" in " ".join(tg.level_args("a.wav", "b.wav", 8.2))
    assert tg.loudness("  I:   -30.0 LUFS\n...\nSummary:\n    I:         -22.2 LUFS\n") == -22.2


def test_gemini_failed_mastering_keeps_the_raw_take(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise OSError("no ffmpeg")

    monkeypatch.setattr(tg.subprocess, "run", boom)
    wav = tmp_path / "v.wav"
    wav.write_bytes(b"raw")
    assert tg.master(str(wav)) is False and wav.read_bytes() == b"raw"


def test_gemini_rewrite_asks_for_talk_not_reading():
    p = spoken.rewrite_prompt("A line.", "en")
    assert "ONE friend" in p and 'Talk to "you"' in p and "15 to 30 words" in p


def test_gemini_latin_hindi_answer_is_asked_once_more():
    answers = ["Aap dekhiye.", "आप देखिए।"]
    asked = []
    say, how = spoken.spoken("Aap dekhiye.", "hi", lambda p: asked.append(p) or answers[len(asked) - 1])
    assert (say, how, len(asked)) == ("आप देखिए।", "model", 2) and "own script" in asked[1]


def test_gemini_a_beat_is_added_between_thoughts_only():
    words = [p for p, _ in tg.directed("First thought.\n\nSecond thought.", "", True, True)]
    assert words == ["First thought. <short pause>", "Second thought."]


def test_gemini_failed_hindi_rewrite_is_not_cached(gem, monkeypatch, tmp_path):
    for _ in range(2):
        assert tg.synth("Aap dekhiye yeh video.", str(tmp_path / "v.wav"), lang="hi")
    assert len(gem) == 2 and tg.last()["cached"] == 0


def test_gemini_rewrite_tries_a_second_model(monkeypatch):
    seen = []
    monkeypatch.setattr(tg.llm, "generate_exact", lambda prompt, model, **kw:
                        seen.append(model) or (None if len(seen) == 1 else "ok"))
    assert tg._ask("p") == "ok" and seen == list(tg.REWRITE_MODELS)
