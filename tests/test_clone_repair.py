"""Order 1225e: a clone's script is written and corrected from its source. No model, no network."""
from factverse import clone_gate

SOURCE = ("The Rosetta Stone was found in 1799.\nIt carries a decree from 196 BC in three scripts.\n"
          "Champollion announced his reading in 1822.")


def _asker(bad):
    def ask(prompt, **_):
        block = prompt.split("SENTENCES:\n")[1].split("\n\nSOURCE:")[0]
        rows = [line.partition(". ") for line in block.split("\n")]
        return {"results": [{"n": int(n), "verdict": "unsupported" if any(b in s for b in bad)
                             else "supported"} for n, _, s in rows]}
    return ask


def _writer(table):
    def write(prompt, **_):
        rows = []
        for line in prompt.split("SENTENCES:\n")[1].split("\n\nSOURCE:")[0].split("\n"):
            n, _, s = line.partition(". ")
            rows += [{"n": int(n), "text": new} for old, new in table.items() if old in s]
        return {"rewrites": rows}
    return write


def _script():
    return {"title": "Rosetta Stone: 1,400 Years of Silence", "thumb_text": "FOUND 1799",
            "grounding": SOURCE, "description": "d",
            "scenes": [{"scene_num": i + 1, "narration": n, "visual_query": "stone"} for i, n in
                       enumerate(("It was found in 1799. Napoleon wept.", "It broke a silence.",
                                  "It has three scripts.", "Champollion read it in 1822."))]}


def test_repair_rewrites_the_title_and_drops_what_the_source_lacks():
    out, n = clone_gate.repair_script(
        _script(), _writer({"1,400": "TITLE: Rosetta Stone: Found in 1799", "wept": "",
                            "silence": "It carries a decree from 196 BC."}),
        _asker(("1,400", "wept", "silence")))
    assert out["title"] == "Rosetta Stone: Found in 1799" and out["thumb_text"] == "FOUND 1799"
    assert [s["narration"] for s in out["scenes"]][:2] == [
        "It was found in 1799.", "It carries a decree from 196 BC."]
    assert n == {"flagged": 3, "rewritten": 2, "dropped": 1, "left": 0, "open": 0}


def test_repair_never_passes_a_script_itself():
    """A writer that repeats the false claim leaves it in place, and the gate still cuts it."""
    ask = _asker(("wept",))
    out, n = clone_gate.repair_script(_script(), _writer({"wept": "Napoleon wept again."}), ask)
    assert n["left"] == 1 and "wept" in out["scenes"][0]["narration"]
    _, rep = clone_gate.prune_script(out, SOURCE, ask)
    assert rep["removed"] == ["Napoleon wept again."]


def test_repair_failures_leave_the_script_to_the_gates():
    s = _script()
    assert clone_gate.repair_script(s, None, lambda *a, **k: None)[0]["scenes"] == s["scenes"]

    def broken(*_a, **_k):
        raise RuntimeError("down")
    assert clone_gate.repair_script(s, broken, _asker(("wept",)))[0] is s
    assert clone_gate.repair_script(dict(s, grounding=""), broken)[1]["flagged"] == 0
    out, _ = clone_gate.repair_script(s, lambda *a, **k: ["junk"], _asker(("wept",)))
    assert out["scenes"] == s["scenes"]


def test_new_scenes_read_the_part_of_the_article_the_writer_did_not():
    from factverse import ai_pipeline as ap
    text = "Lead paragraph.\n" + "a" * 9000 + "TAIL"
    got = ap._unread_source(text)
    assert got.startswith("Lead paragraph.") and got.endswith("TAIL") and len(got) <= 9000
    assert ap._unread_source("short") == "short"


def test_a_claim_the_fact_gate_refused_is_corrected_even_if_the_sentence_check_passed_it():
    out, n = clone_gate.repair_script(
        _script(), _writer({"Champollion": "Champollion announced it in 1822."}), _asker(()),
        refused=["Champollion read it in 1822"])
    assert out["scenes"][3]["narration"] == "Champollion announced it in 1822."
    assert n["open"] == 0 and n["flagged"] == 1 and out["scenes"][0] == dict(_script()["scenes"][0])


def test_a_refused_claim_that_was_not_changed_or_not_found_stays_refused():
    same = _writer({"Champollion": "Champollion read it in 1822."})
    assert clone_gate.repair_script(_script(), same, _asker(()),
                                    refused=["Champollion read it in 1822"])[1]["open"] == 1
    assert clone_gate.repair_script(_script(), same, _asker(()),
                                    refused=["Ptolemy paid nine golden talents"])[1]["open"] == 1


def test_a_mostly_unsupported_script_is_not_repaired_past_the_40_percent_limit():
    ask, s = _asker(("wept", "silence", "scripts")), _script()          # 3 of 5 sentences
    out, n = clone_gate.repair_script(s, _writer({"wept": "", "silence": "", "scripts": ""}), ask)
    assert out is s and n["flagged"] == 3 and n["rewritten"] == n["dropped"] == 0
    _, rep = clone_gate.prune_script(out, SOURCE, ask)
    assert rep["verified"] is False and "too much" in rep["why"]
