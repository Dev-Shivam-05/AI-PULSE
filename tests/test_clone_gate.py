"""v3-CL.6: sentence check, frame QA verdicts and the picture screen. No model, no ffmpeg."""
from factverse import clone_gate, sources, vision

SOURCE = "The battle was fought in 31 BC.\nOctavian's fleet was led by Agrippa."


def _asker(bad=()):
    """A verifier that calls the sentences containing any of `bad` unsupported."""
    def ask(prompt, **_):
        block = prompt.split("SENTENCES:\n")[1].split("\n\nSOURCE:")[0]
        out = []
        for line in block.split("\n"):
            n, _, s = line.partition(". ")
            out.append({"n": int(n), "verdict": "unsupported" if any(b in s for b in bad)
                        else "supported"})
        return {"results": out}
    return ask


def _script(*narrations):
    return {"title": "Actium", "thumb_text": "WHY HE LOST", "description": "A story.\n\nSource: x",
            "grounding": SOURCE,
            "scenes": [{"scene_num": i + 1, "narration": n, "visual_query": "ship"}
                       for i, n in enumerate(narrations)]}


def test_cl6_sentences_keep_abbreviations_together():
    got = clone_gate.sentences("He sailed past St. Paul c. 31 BC. Then he fled! Why?")
    assert got == ["He sailed past St. Paul c. 31 BC.", "Then he fled!", "Why?"]


def test_cl6_unsupported_sentences_are_cut_and_empty_scenes_dropped():
    script = _script("Agrippa led the fleet. He had nine thousand elephants.",
                     "It was 31 BC.", "A dragon appeared.", "What came next?",
                     "Octavian won the day.")
    out, rep = clone_gate.prune_script(script, SOURCE, _asker(("elephants", "dragon")))
    assert rep["verified"] is True
    assert len(rep["removed"]) == 2
    assert [sc["narration"] for sc in out["scenes"]] == [
        "Agrippa led the fleet.", "It was 31 BC.", "What came next?", "Octavian won the day."]
    assert [sc["scene_num"] for sc in out["scenes"]] == [1, 2, 3, 4]


def test_cl6_no_answer_is_not_a_pass():
    script = _script("One.", "Two.", "Three.")
    out, rep = clone_gate.prune_script(script, SOURCE, lambda *a, **k: None)
    assert rep["verified"] is False and out is script
    out, rep = clone_gate.prune_script(script, "", _asker())
    assert rep["verified"] is False


def test_cl6_a_sentence_the_verifier_skipped_is_removed():
    def half(prompt, **_):
        return {"results": [{"n": n, "verdict": "supported"} for n in (1, 2, 3, 4)]}
    script = _script("Aa one.", "Bb two.", "Cc three.", "Dd four.", "Ee five.")
    out, rep = clone_gate.prune_script(script, SOURCE, half)
    assert rep["removed"] == ["Ee five."] and len(out["scenes"]) == 4


def test_cl6_a_script_that_is_mostly_unsupported_stays_unverified():
    script = _script("Dragon one.", "Dragon two.", "Dragon three.", "Real four.", "Real five.")
    out, rep = clone_gate.prune_script(script, SOURCE, _asker(("Dragon",)))
    assert rep["verified"] is False and rep["share_removed"] == 0.6 and out is script


def test_cl6_packaging_reports_an_unsupported_title_and_cleans_the_description():
    script = _script("One.")
    script["title"] = "The Dragon Battle"
    script["description"] = "A dragon fought here. It was 31 BC.\n\nSource: x"
    bad = clone_gate.check_packaging(script, SOURCE, _asker(("Dragon", "dragon")))
    assert bad == ["The Dragon Battle"]
    assert script["description"] == "It was 31 BC.\n\nSource: x"


def test_cl6_prepare_grows_a_short_script_and_checks_the_new_scenes():
    script = _script("Aa one two.", "Bb three four.", "Cc five six.", "Dd seven.", "Ee eight.")

    def grow(s, _):
        more = s["scenes"] + [{"scene_num": 6, "narration": "A dragon flew. Agrippa waited.",
                               "visual_query": "sea"}]
        return dict(s, scenes=more)

    out, rep = clone_gate.prepare_script(script, 100, grow, _asker(("dragon",)))
    assert out["scenes"][-1]["narration"] == "Agrippa waited."
    assert rep["verified"] and "A dragon flew." in rep["removed"]
    assert rep["unsupported_packaging"] == []


def test_cl6_prepare_never_raises():
    def boom(*a, **k):
        raise RuntimeError("down")
    script = _script("One.", "Two.", "Three.")
    out, rep = clone_gate.prepare_script(script, 10, boom, boom)
    assert out is script and rep["verified"] is False


def test_cl6_excerpts_reach_a_fact_far_down_the_article():
    paras = ["Intro paragraph."] + ["filler words here " * 40] * 40 + ["The Zanzibar treaty, 1890."]
    got = clone_gate.excerpts("\n".join(paras), "Zanzibar treaty of 1890", budget=3000)
    assert got.startswith("Intro paragraph.") and "Zanzibar treaty" in got and len(got) <= 3000


def _qa(frames=24, judged=24, off=0, cut=0):
    return {"frames": frames, "judged": judged, "off_topic": [{}] * off, "cut_text": [{}] * cut}


def test_cl6_frame_thresholds():
    assert clone_gate.qa_reasons(_qa(off=4), "long") == []
    assert clone_gate.qa_reasons(_qa(off=5), "long")
    assert clone_gate.qa_reasons(_qa(frames=8, judged=8, off=1), "short") == []
    assert clone_gate.qa_reasons(_qa(frames=8, judged=8, off=2), "short")
    assert clone_gate.qa_reasons(_qa(cut=1), "long")
    assert clone_gate.qa_reasons(_qa(judged=23), "long")
    assert clone_gate.qa_reasons(None, "long")
    assert clone_gate.qa_reasons(_qa(frames=0, judged=0), "long")


def test_cl6_judges_need_real_booleans():
    assert vision.judge_frame("x", "s", asker=lambda *a, **k: {"on_topic": "yes"}) is None
    assert vision.judge_still("x", "s", asker=lambda *a, **k: {"relevant": "true"}) is None
    got = vision.judge_frame("x", "s", asker=lambda *a, **k: {"on_topic": True, "cut_text": False})
    assert got["on_topic"] is True and got["card"] is False


def test_cl6_still_screen():
    say = lambda rel, txt: (lambda *a, **k: {"relevant": rel, "text_heavy": txt, "shows": "x"})
    assert sources.screen_still("p", "s", judge=say(True, False)) is True
    assert sources.screen_still("p", "s", judge=say(False, False)) is False
    assert sources.screen_still("p", "s", judge=say(True, True)) is False
    assert sources.screen_still("p", "s", judge=lambda *a, **k: None) is True


def test_cl6_record_write_never_raises(tmp_path):
    assert clone_gate.write_record({"long": {"id": "abcdefghijk"}}, tmp_path).exists()
    assert clone_gate.write_record({}, tmp_path) is None
