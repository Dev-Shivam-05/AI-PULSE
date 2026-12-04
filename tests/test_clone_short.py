"""v3-CL.6 rows 19-22: the board Short's truth rules. No model, no browser, no ffmpeg."""
from factverse import clone_short

SOURCE = "Hot stars emit ultraviolet light. The light ionizes gas. The gas then glows."


def _verifier(bad=()):
    def ask(prompt, **_):
        block = prompt.split("SENTENCES:\n")[1].split("\n\nSOURCE:")[0]
        out = []
        for line in block.split("\n"):
            n, _, s = line.partition(". ")
            out.append({"n": int(n), "verdict": "unsupported" if any(b in s for b in bad)
                        else "supported"})
        return {"results": out}
    return ask


def _raw(extra="", detail="light from hot stars", glow="Then the gas glows with light we can see."):
    narration = ("Why does a nebula glow? " + "Hot stars send out strong ultraviolet light into "
                 "the cloud around them every single moment. " * 4 +
                 "The light knocks electrons off the gas. " + glow + " " + extra +
                 " Which step makes the gas glow?")
    return {"title": "Why nebulae glow", "narration": narration,
            "steps": [{"label": "Hot stars", "detail": detail, "cue": "hot stars"},
                      {"label": "Gas ionized", "detail": "electrons knocked off",
                       "cue": "knocks electrons"},
                      {"label": "Gas glows", "detail": "light we can see", "cue": "gas glows"}]}


def test_cl6_a_supported_board_passes():
    board, narration, report = clone_short.check(_raw(), SOURCE, _verifier())
    assert board and report["verified"] and board["kind"] == "steps"
    assert narration.startswith("Why does a nebula glow?")


def test_cl6_an_unsupported_sentence_is_cut_from_the_narration():
    board, narration, report = clone_short.check(_raw(extra="Dragons live there."), SOURCE,
                                                 _verifier(("Dragons",)))
    assert board and "Dragons" not in narration and report["removed"] == ["Dragons live there."]


def test_cl6_an_unsupported_board_label_refuses_the_board():
    board, _, report = clone_short.check(_raw(detail="built by dragons"), SOURCE,
                                         _verifier(("dragons",)))
    assert board is None and "label" in report["why"]


def test_cl6_an_unspoken_number_refuses_the_board():
    board, _, report = clone_short.check(_raw(detail="about 9000 kelvin"), SOURCE, _verifier())
    assert board is None and "number" in report["why"]


def test_cl6_no_verifier_or_junk_refuses_the_board():
    assert clone_short.check(_raw(), SOURCE, lambda *a, **k: None)[0] is None
    for junk in (None, [], {"title": "x"}, {"narration": 5, "steps": "a;b;c", "title": "t"}):
        assert clone_short.check(junk, SOURCE, _verifier())[0] is None


def test_cl6_make_never_raises_and_needs_a_source(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(clone_short.llm, "generate_json", boom)
    assert clone_short.make({"title": "t", "grounding": SOURCE}) is None
    assert clone_short.make({"title": "t"}) is None


def test_cl6_mux_keeps_the_board_length_and_burns_captions():
    args = clone_short.mux_args("b.mp4", "v.mp3", "learn.ass", 38.2, "o.mp4")
    assert "[0:v]ass=learn.ass[v];[1:a]apad,atrim=0:38.200[a]" in args
    assert args[args.index("-t") + 1] == "38.200" and args[-1] == "o.mp4"


def test_cl6_a_step_whose_cue_was_cut_refuses_the_board():
    """bPnOu3z8KpM (5 Dec): step 4's cue sat in a sentence the check cut, so the fourth box
    was revealed on the fallback slot - the board's last second."""
    board, _, report = clone_short.check(_raw(glow="Dragons say the gas glows now."), SOURCE,
                                         _verifier(("Dragons",)))
    assert board is None and "cue" in report["why"]


def test_cl6_cues_must_be_spoken_in_order_and_not_only_in_the_closing_question():
    board = {"steps": [{"cue": "hot stars"}, {"cue": "knocks electrons"}, {"cue": "gas glows"}]}
    ok = "Hot stars shine. The light knocks electrons off. The gas glows. Which step?"
    assert clone_short.cues_in_order(board, ok)
    swapped = "The light knocks electrons off. Hot stars shine. The gas glows. Which step?"
    assert not clone_short.cues_in_order(board, swapped)
    only_q = "Hot stars shine. The light knocks electrons off. Why does the gas glows?"
    assert not clone_short.cues_in_order(board, only_q)
    assert not clone_short.cues_in_order({"steps": [{"cue": ""}]}, ok)
