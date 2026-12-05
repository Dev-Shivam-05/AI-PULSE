"""A2: pure rules of growth/sleep_edition.py (no LLM, no ffmpeg, no network)."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "sleep_edition", Path(__file__).resolve().parent.parent / "growth" / "sleep_edition.py")
se = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(se)

_A2_GROUND = "The city had about 1,000,000 people. Merchants came from Sogdia. It was founded in 202 BC."


def test_number_must_be_in_the_source():
    assert se.numbers_supported("Around 1,000,000 people lived there.", _A2_GROUND)
    assert se.numbers_supported("It was founded in 202 BC.", _A2_GROUND)
    assert not se.numbers_supported("It had 2,000,000 people.", _A2_GROUND)
    assert se.numbers_supported("Merchants arrive quietly.", _A2_GROUND)


def test_screen_drops_flagged_and_unsupported_numbers():
    text = ("The gates open at dawn. Merchants came from Sogdia.\n\n"
            "The walls were 30 metres high. Camels rest in the shade.")
    clean, dropped = se.screen_chapter(text, _A2_GROUND, ["Camels rest in the shade."])
    assert "30 metres" not in clean and "Camels rest" not in clean
    assert "The gates open at dawn. Merchants came from Sogdia." in clean
    assert len(dropped) == 2


def test_screen_keeps_paragraph_breaks():
    clean, _ = se.screen_chapter("One here.\n\nTwo here.", _A2_GROUND, [])
    assert clean == "One here.\n\nTwo here."


def test_chapter_marks_start_at_zero_and_add_up():
    out = se.chapter_marks([400.0, 3300.0, 10.0], ["A", "B", "C"]).splitlines()
    assert out[0] == "0:00 A"
    assert out[1] == "6:40 B"
    assert out[2] == "1:01:40 C"


def test_still_cmd_uses_nvenc_and_fades():
    cmd = se.still_cmd(Path("a.jpg"), 42.0, Path("o.mp4"), 1)
    assert "h264_nvenc" in cmd
    vf = cmd[cmd.index("-vf") + 1]
    assert "fade=t=out:st=39.50" in vf and "(1-t/42.0)" in vf


def test_facts_need_a_verbatim_quote():
    ground = "Dunhuang was a\nmajor stop on the Silk Road, and the Mogao Caves hold Buddhist art."
    raw = [
        {"fact": "Dunhuang was a Silk Road stop", "quote": "Dunhuang was a major stop on the Silk Road"},
        {"fact": "Melons grew there", "quote": "melon trees gave the region its name for ever"},
        {"fact": "too short", "quote": "Mogao Caves"},
        "not a dict",
    ]
    got = se.verified_facts(raw, ground)
    assert [f["fact"] for f in got] == ["Dunhuang was a Silk Road stop"]


def test_quote_match_ignores_curly_quotes_and_dashes():
    ground = "The city’s walls were rebuilt – slowly – by the Tang court."
    raw = [{"fact": "walls rebuilt", "quote": "The city's walls were rebuilt - slowly - by the Tang court."}]
    assert len(se.verified_facts(raw, ground)) == 1
