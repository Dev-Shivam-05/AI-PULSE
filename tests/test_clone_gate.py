"""v3-CL.6: sentence check, frame QA verdicts and the picture screen. No model, no ffmpeg."""
import datetime as dt
from pathlib import Path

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


def test_cl6_judges_need_real_booleans_and_match_by_number():
    def say(*rows):
        return lambda *a, **k: {"frames": list(rows)}
    assert vision.judge_frames(["x"], "s", asker=say({"n": 1, "on_topic": "yes"})) == [None]
    assert vision.judge_stills([("x", "")], "s", asker=say({"n": 1, "relevant": "true"})) == [None]
    got = vision.judge_frames(["a", "b"], "s", asker=say(
        {"n": 2, "on_topic": True, "cut_text": False}, {"n": 9, "on_topic": True, "cut_text": False}))
    assert got[0] is None and got[1]["on_topic"] is True and got[1]["card"] is False
    assert vision.judge_frames([], "s", asker=say()) == []
    assert vision.judge_frames(["a"] * 13, "s", asker=lambda *a, **k: None) == [None] * 13


def test_cl6_still_check_drops_wrong_pictures_and_keeps_two(tmp_path):
    clips = []
    for name in ("good", "wrong", "diagram", "unanswered", "extra"):
        (tmp_path / f"{name}.jpg").write_bytes(b"x")
        clips.append(str(tmp_path / f"{name}.mp4"))

    def judge(items, subject):
        say = {"good": (True, False), "wrong": (False, False), "diagram": (True, True),
               "extra": (True, False)}
        return [None if Path(p).stem not in say else
                {"relevant": say[Path(p).stem][0], "text_heavy": say[Path(p).stem][1], "shows": "x"}
                for p, _ in items]

    out = sources.screen_clips([clips, []], ["n", "m"], "s", judge=judge)
    assert [Path(c).stem for c in out[0]] == ["good", "unanswered"] and out[1] == []


def test_cl6_record_write_never_raises(tmp_path):
    assert clone_gate.write_record({"long": {"id": "abcdefghijk"}}, tmp_path).exists()
    assert clone_gate.write_record({}, tmp_path) is None


def test_cl6_a_dated_plan_is_cut_even_when_the_source_says_it():
    today = dt.date(2026, 12, 5)
    for s in ("The Venus Life Finder is scheduled for 2026.", "A probe is on its way to Venus.",
              "It will launch soon.", "As of 2025 nothing has landed.", "By 2031 it ends."):
        assert clone_gate.dated(s, today), s
    for s in ("Venera 7 landed in 1970.", "The Sun will become a red giant in 5 billion years.",
              "Its year lasts 225 days.", "Magellan mapped it from 1990 to 1994.",
              "It reaches 2000 kelvin."):
        assert not clone_gate.dated(s, today), s
    got, answered = clone_gate.check_sentences(["It is scheduled for launch.", "It is hot."], "s",
                                               _asker())
    assert answered and got == {"It is scheduled for launch.": "dated", "It is hot.": "supported"}


def test_cl6_a_typed_role_label_is_never_spoken():
    assert clone_gate.sentences("Filter: It is not a single road. Hook: Why so far?") == [
        "It is not a single road.", "Why so far?"]
    assert clone_gate.sentences("The filter: a sieve.") == ["The filter: a sieve."]



ASWAN_MONEY = [
    "The financial burden on Egypt was surprisingly light. Soviet credits covered nearly all "
    "foreign exchange needs, including imported power equipment. With favorable repayment terms, "
    "the debt service was modest. Meanwhile, export earnings from crops grown on newly reclaimed "
    "land largely offset these payments, preventing the project from severely straining the "
    "national economy.",
    "The economic outcome defied expectations. Despite massive construction costs, the project "
    "did not strain Egypt's balance of payments. Export revenues from newly reclaimed farmland "
    "largely covered debt service. This financial resilience ensured the dam remained a net "
    "economic asset rather than a burden on the state budget.",
    "The financial impact was surprisingly manageable for Egypt. Soviet credits covered most "
    "foreign exchange costs, including imported power equipment. Repayment terms were favorable, "
    "with low interest rates over twelve years. Export earnings from newly reclaimed farmland "
    "largely offset these debt payments. This balance prevented the project from severely "
    "burdening the national economy.",
]


def test_cl6_a_paragraph_the_top_up_wrote_three_times_is_spoken_once():
    """d9zN0HYePVQ (5 Dec): the money paragraph, three times, as the top-up wrote it."""
    scenes = [{"scene_num": 1, "narration": "By the end, you will understand the Aswan High Dam."},
              {"scene_num": 2, "narration": "The cotton crop was a major driver of the economy, "
               "and consistent irrigation gave better control over growth and harvest times."}]
    scenes += [{"scene_num": 3 + i, "narration": t, "visual_query": "q"}
               for i, t in enumerate(ASWAN_MONEY)]
    scenes.append({"scene_num": 6, "narration": "The grout curtain stops water from leaking."})
    out, dropped = clone_gate.clean_scenes({"title": "t", "scenes": scenes})
    assert dropped == [4, 5]
    said = [sc["narration"] for sc in out["scenes"]]
    assert said[2] == ASWAN_MONEY[0] and len(said) == 4
    assert [sc["scene_num"] for sc in out["scenes"]] == [1, 2, 3, 4]
    assert out["scenes"][2]["visual_query"] == "q"


def test_cl6_a_role_label_is_stripped_from_the_spoken_scene_even_unverified():
    """plg60HrLYdE (5 Dec) said "Filter:" - the label strip lived only in the verified path."""
    sc = {"scene_num": 1, "narration": "Filter: It is not a single road. It was a network. "
          "Hook: Why so far? The filter: a sieve."}
    out, dropped = clone_gate.clean_scenes({"scenes": [sc]})
    text = out["scenes"][0]["narration"]
    assert not dropped and text == ("It is not a single road. It was a network. Why so far? "
                                    "The filter: a sieve.")
    assert clone_gate.strip_labels("narrator : Hello.") == "Hello."


def test_cl6_real_scenes_that_share_a_subject_are_not_duplicates():
    a = ("The Parthian Empire provided a vital bridge, connecting the eastern networks of the "
         "Silk Road to the Mediterranean world, while Rome rose in the west.")
    b = ("Plague spread along the Silk Road, possibly contributing to the Black Death; the "
         "connectivity that made the network an economic engine also made it a vector.")
    assert not clone_gate.repeats(a, b)
    assert clone_gate.clean_scenes({"scenes": "junk"}) == ({"scenes": "junk"}, [])


def test_cl6_the_still_screen_refuses_present_day_photos_for_a_past_narration(tmp_path):
    """Silk Road re-render (5 Dec): St Peter's at night and a festival crowd passed the screen."""
    seen = {}

    def asker(prompt, images):
        seen["prompt"] = prompt
        return {"frames": [{"n": 1, "shows": "St Peter's at night", "relevant": False,
                            "text_heavy": False}]}
    got = vision.judge_stills([(str(tmp_path / "a.jpg"), "the Golden Road from Rome")],
                              "Silk Road", asker)
    assert vision.STILL_ERA_RULE in seen["prompt"] and "present-day" in vision.STILL_ERA_RULE
    assert got == [{"relevant": False, "text_heavy": False, "shows": "St Peter's at night"}]
