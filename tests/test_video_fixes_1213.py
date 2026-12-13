"""Three viewer-facing fixes found by watching the latest uploads (2026-12-13):
symbols read aloud, the closing scene stranded mid-video, and the quiet Kokoro voice.
No network, no ffmpeg."""
from pathlib import Path

import pytest

from factverse import ai_pipeline as ap
from factverse import config as fv


# ------------------------------------------------ 1. symbols read aloud ----
@pytest.mark.parametrize("raw, said", [
    ("The future is likely AI *with* human art.", "The future is likely AI with human art."),
    ("This is **huge** and _fast_.", "This is huge and fast."),
    ("Run quick A/B testing.", "Run quick A-B testing."),
    ("Bound by I/O.", "Bound by I-O."),
    ("Type `npx skills add` now.", "Type npx skills add now."),
])
def test_fix1213_markdown_and_letter_slashes_are_not_read_aloud(raw, said):
    assert ap.speakable(raw) == said


@pytest.mark.parametrize("keep", [
    "Install faster_whisper and llama_cpp first.",
    "It is on github.com/zai-org/ZCode today.",
    "Written in C# and F#.",
    "Version 3.5 beats 2.0 by 40%.",
    # review 12-13: N/A is a word, and a URL or path keeps its slashes
    "Pricing is N/A for now.",
    "Clone github.com/A/B to start.",
    "Open https://x.io/A/B in a browser.",
    "Call the /v1/X/Y endpoint.",
])
def test_fix1213_names_paths_and_numbers_are_left_alone(keep):
    assert ap.speakable(keep) == keep


def test_fix1213_validate_script_cleans_every_scene():
    raw = {"title": "T", "scenes": [{"narration": f"Scene {i} is *really* A/B tested.", "visual_query": "x"}
                                    for i in range(5)]}
    out = ap._validate_script(raw, "T", "")
    assert all(sc["narration"].endswith("is really A-B tested.") for sc in out["scenes"])


# ------------------------------------- 2. the closing scene stays last ----
def _fix1213_scenes(*texts):
    return {"scenes": [{"scene_num": i + 1, "narration": t} for i, t in enumerate(texts)]}


def test_fix1213_subscribe_scene_is_moved_back_to_the_end():
    s = ap.closing_last(_fix1213_scenes("Hook.", "Body.", "So what? Subscribe to ToolDojo.", "Extra one.", "Extra two."))
    assert [sc["narration"] for sc in s["scenes"]][-1] == "So what? Subscribe to ToolDojo."
    assert [sc["scene_num"] for sc in s["scenes"]] == [1, 2, 3, 4, 5]


def test_fix1213_a_script_that_already_ends_well_is_untouched():
    s = _fix1213_scenes("Hook.", "Body.", "Subscribe.")
    assert ap.closing_last(s) == _fix1213_scenes("Hook.", "Body.", "Subscribe.")
    assert ap.closing_last(_fix1213_scenes("A.", "B.")) == _fix1213_scenes("A.", "B.")


def test_fix1213_expand_pass_keeps_the_ending_last(monkeypatch):
    short = {"title": "T", "thumb_text": "", "description": "d", "tags": [],
             "scenes": [{"scene_num": i + 1, "narration": n, "visual_query": "q"} for i, n in
                        enumerate(["Hook here.", "One.", "Two.", "Three.", "Ask us. Subscribe to ToolDojo."])]}
    prompts = []

    def bigger(prompt, **kw):
        prompts.append(prompt)
        return {"title": "T", "description": "d", "scenes": short["scenes"] + [
            {"narration": "A brand new deeper scene with many more words in it.", "visual_query": "q2"}]}

    monkeypatch.setattr(ap.llm, "generate_json", bigger)
    out = ap.enforce_length(dict(short), 999)
    assert "stays last" in prompts[0]
    assert out["scenes"][-1]["narration"] == "Ask us. Subscribe to ToolDojo."


# --------------------------------------- 3. Kokoro mastered to the target ----
def test_fix1213_kokoro_voice_is_mastered_like_the_gemini_voice(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_VOICE", "0")
    monkeypatch.setattr(fv, "TEMP", tmp_path)
    monkeypatch.setattr(fv, "LOGS", tmp_path)
    monkeypatch.setattr(ap.tts_kokoro, "available", lambda: True)
    monkeypatch.setattr(ap.tts_eleven, "available", lambda: False)
    monkeypatch.setattr(ap.voice, "available", lambda: False)
    monkeypatch.setattr(ap.tts_kokoro, "synth", lambda text, out, **k: Path(out).write_bytes(b"w") and out)
    monkeypatch.setattr(ap.tts_kokoro, "synth_multi", lambda segs, out, **k: Path(out).write_bytes(b"w") and out)
    mastered = []
    monkeypatch.setattr(ap.tts_gemini, "master", lambda wav: mastered.append(wav) or True)
    audio, _ = ap.synthesize_voice("Hello there.", {"scenes": []})
    two = {"scenes": [{"speaker": "a", "narration": "Hi."}, {"speaker": "b", "narration": "Hello."}]}
    ap.synthesize_voice("Hi. . . . Hello.", two)
    assert mastered == [audio, audio]


def test_fix1213_a_mid_scene_about_a_paid_plan_is_not_the_ending():
    """Review 12-13: "subscribe to the Pro plan" in scene 2 is about pricing, not the sign-off."""
    s = _fix1213_scenes("Hook.", "To keep history, subscribe to the Pro plan for $20.", "Body.", "Wrap up.")
    assert ap.closing_last(s) == _fix1213_scenes("Hook.", "To keep history, subscribe to the Pro plan for $20.",
                                                 "Body.", "Wrap up.")


def test_fix1213_only_the_real_closing_scene_moves():
    s = ap.closing_last(_fix1213_scenes("Hook.", "You can subscribe to a team tier.",
                                        "So what? Subscribe to ToolDojo.", "Extra one."))
    assert [sc["narration"] for sc in s["scenes"]] == [
        "Hook.", "You can subscribe to a team tier.", "Extra one.", "So what? Subscribe to ToolDojo."]
