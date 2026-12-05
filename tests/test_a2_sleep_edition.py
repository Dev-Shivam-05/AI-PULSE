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


# ---- A2b: second edition (Kokoro voice, two sources, compact credits, guarded upload) ----
_spec_up = importlib.util.spec_from_file_location(
    "sleep_upload", Path(__file__).resolve().parent.parent / "growth" / "sleep_upload.py")
su = importlib.util.module_from_spec(_spec_up)
_spec_up.loader.exec_module(su)


def _a2b_plan(n=9):
    return {"title": "The Silk Road, Slowly", "description_intro": "A calm journey.",
            "disclosure": "Narration: an AI-generated voice.", "hashtags": "#History",
            "chapters": [{"title": f"Chapter {k}", "wiki": f"Article_{k}"} for k in range(n)],
            "dirs": {"script": "script_v2", "audio": "audio_kokoro"},
            "kokoro": {"python": "py.exe", "models": "m", "voice": "af_heart", "speed": 0.85}}


def test_a2b_edition_dirs_fall_back_to_the_stage_name():
    plan = _a2b_plan()
    assert se.sub(plan, Path("w"), "audio") == Path("w") / "audio_kokoro"
    assert se.sub(plan, Path("w"), "video") == Path("w") / "video"


def test_a2b_kokoro_cmd_reads_the_edition_script_and_writes_its_audio():
    cmd = se.kokoro_cmd(_a2b_plan(), Path("w"))
    assert cmd[0] == "py.exe" and cmd[1].endswith("sleep_kokoro.py")
    assert cmd[cmd.index("--script-dir") + 1] == str(Path("w") / "script_v2")
    assert cmd[cmd.index("--out-dir") + 1] == str(Path("w") / "audio_kokoro")
    assert cmd[cmd.index("--voice") + 1] == "af_heart"
    assert cmd[cmd.index("--gap") + 1] == "0.45"          # default when the plan names none


def test_a2b_credits_group_by_author_and_licence_with_commons_ids():
    imgs = [{"credit": "Ann / Wikimedia Commons", "licence": "CC BY-SA 4.0", "page": "p1"},
            {"credit": "Ann / Wikimedia Commons", "licence": "CC BY-SA 4.0", "page": "p2"},
            {"credit": "Unknown authorUnknown author / Wikimedia Commons", "licence": "Public domain", "page": "p3"}]
    lines = se.credit_lines(imgs, {"p1": 12, "p2": 7, "p3": 99})
    assert "Ann (CC BY-SA 4.0): 7, 12" in lines
    assert lines[-1] == "Public domain or CC0: 99"      # no attribution required: ids only


def test_a2b_credit_name_drops_scraped_noise():
    assert se.credit_name("Colegota (talk · contribs) / Wikimedia Commons") == "Colegota"
    assert se.credit_name("This photo was made by Shakko If you use this picture / Wikimedia Commons") == "Shakko"
    assert se.credit_name("Whole_world_-_land.jpg: NASA/Goddard / Wikimedia Commons") == "NASA/Goddard"


def test_a2b_description_carries_disclosure_two_sources_and_fits_youtube():
    plan = _a2b_plan()
    sources = [{"wiki": f"Article_{k}", "second": [{"name": "Britannica", "url": f"https://www.britannica.com/place/x{k}"}]}
               for k in range(9)]
    credits = [f"Author {k} (CC BY-SA 4.0): {1000000 + k}, {2000000 + k}" for k in range(60)]
    desc = se.build_description(plan, [400.0] * 9, sources, credits)
    assert "Narration: an AI-generated voice." in desc
    assert "en.wikipedia.org/wiki/Article_3; Britannica britannica.com/place/x3" in desc
    assert desc.splitlines()[3] == "0:00 Chapter 0"
    assert len(desc.encode("utf-8")) < se.DESC_MAX_BYTES


def test_a2b_upload_is_private_unscheduled_and_declares_synthetic_media():
    body = su.upload_body({"title": "T" * 120, "description": "d", "tags": ["a"]})
    assert body["status"]["privacyStatus"] == "private"
    assert "publishAt" not in body["status"]
    assert body["status"]["containsSyntheticMedia"] is True
    assert body["status"]["selfDeclaredMadeForKids"] is False
    assert len(body["snippet"]["title"]) == 100


def test_a2b_long_video_needs_long_uploads_allowed():
    ch = {"id": "UC1", "status": {"longUploadsStatus": "eligible"}}
    assert "verified by phone" in su.guard(ch, "UC1", 3600)
    assert su.guard(ch, "UC1", 600) is None
    assert su.guard({**ch, "status": {"longUploadsStatus": "allowed"}}, "UC1", 3600) is None
    assert "plan names UC2" in su.guard(ch, "UC2", 600)
