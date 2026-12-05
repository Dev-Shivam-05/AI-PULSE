"""growth C6: upload localizations (factverse/localize.py). No network: llm is stubbed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factverse import localize  # noqa: E402

DESC = "Why the dam traps silt.\n\nSources: https://example.org\nImage: CC BY-SA 4.0, Someone"


def test_c6_languages_off_by_default_in_tests_and_parsed_from_env(monkeypatch):
    assert localize.languages() == []                     # conftest pins it off
    monkeypatch.setenv("UPLOAD_LANGUAGES", "hi, xx,id,hi")
    assert localize.languages() == ["hi", "id"]          # unknown and duplicate codes dropped


def test_c6_assemble_translates_only_the_first_paragraph_and_keeps_credits():
    ans = {"hi": {"title": "<b>बांध</b> गाद", "intro": "बांध गाद क्यों रोकता है।"},
           "id": {"title": "", "intro": "x"}, "ru": "garbage"}
    out = localize.assemble("Dam <x> silt", DESC, ans, ["hi", "id", "ru"])
    assert set(out) == {"en", "hi"}
    assert out["hi"]["title"] == "bबांध/b गाद"            # < and > stripped (YouTube rejects them)
    assert out["hi"]["description"].endswith("Image: CC BY-SA 4.0, Someone")
    assert out["hi"]["description"].startswith("बांध गाद क्यों रोकता है।\n\nSources:")
    assert out["en"]["title"] == "Dam x silt"


def test_c6_assemble_caps_title_and_description_bytes():
    long = {"hi": {"title": "t" * 300, "intro": "अ" * 4000}}
    out = localize.assemble("T", DESC, long, ["hi"])
    assert len(out["hi"]["title"]) == 100
    assert len(out["hi"]["description"].encode("utf-8")) <= 4900


def test_c6_localizations_fail_soft(monkeypatch):
    monkeypatch.setenv("UPLOAD_LANGUAGES", "hi")

    def boom(*a, **k):
        raise RuntimeError("network")
    monkeypatch.setattr(localize.fv, "setting", lambda name, default=None: ["hi"])
    import factverse.llm as llm
    monkeypatch.setattr(llm, "generate_json", boom)
    assert localize.localizations("Title", DESC) is None
    monkeypatch.setattr(llm, "generate_json", lambda *a, **k: None)
    assert localize.localizations("Title", DESC) is None
    monkeypatch.setattr(llm, "generate_json",
                        lambda *a, **k: {"hi": {"title": "शीर्षक", "intro": "परिचय"}})
    out = localize.localizations("Title", DESC)
    assert out["hi"]["title"] == "शीर्षक" and out["en"]["title"] == "Title"
