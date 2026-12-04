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


def _raw(extra="", detail="light from hot stars"):
    narration = ("Why does a nebula glow? " + "Hot stars send out strong ultraviolet light into "
                 "the cloud around them every single moment. " * 4 + extra +
                 " Which step makes the gas shine?")
    return {"title": "Why nebulae glow", "narration": narration,
            "steps": [{"label": "Hot stars", "detail": detail, "cue": "hot stars"},
                      {"label": "Gas ionized", "detail": "electrons knocked off"},
                      {"label": "Gas glows", "detail": "light we can see"}]}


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
