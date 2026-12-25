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
                                  "It has three scripts.", "Champollion read it in 1822.",
                                  "The stone is a decree."))]}


def test_repair_rewrites_the_title_and_drops_what_the_source_lacks():
    out, n = clone_gate.repair_script(
        _script(), _writer({"1,400": "TITLE: Rosetta Stone: Found in 1799", "wept": "",
                            "silence": "It carries a decree from 196 BC."}),
        _asker(("1,400", "wept", "silence")))
    assert out["title"] == "Rosetta Stone: Found in 1799" and out["thumb_text"] == "FOUND 1799"
    assert [s["narration"] for s in out["scenes"]][:2] == [
        "It was found in 1799.", "It carries a decree from 196 BC."]
    assert n == {"flagged": 3, "rewritten": 2, "dropped": 1, "left": 0}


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


def test_the_writer_is_never_shown_text_the_fact_gate_cannot_read(monkeypatch):
    from factverse import ai_pipeline as ap, gates
    text = "Lead.\n" + "a" * (gates.FACTCHECK_SOURCE_CHARS - 6) + "PASTLIMIT" + "b" * 2000
    assert "PASTLIMIT" not in ap._unread_source(text) and ap._unread_source(text).endswith("a")
    seen = {}
    monkeypatch.setattr(gates, "extract_claims", lambda s, h: [{"text": "c", "critical": True}])
    monkeypatch.setattr(gates.llm, "generate_json", lambda p, **k: seen.update(p=p))
    gates.fact_check({"scenes": []}, [], text)
    assert "a" * 100 in seen["p"] and "PASTLIMIT" not in seen["p"]
    shown = []
    clone_gate.repair_script(dict(_script(), grounding=text), lambda p, **k: shown.append(p),
                             lambda p, **k: (shown.append(p), _asker(("wept",))(p))[1])
    assert len(shown) == 2 and not any("PASTLIMIT" in p for p in shown)


def test_a_mostly_unsupported_script_is_not_repaired_past_the_40_percent_limit():
    ask, s = _asker(("wept", "silence", "scripts")), _script()          # 3 of 6 sentences
    out, n = clone_gate.repair_script(s, _writer({"wept": "", "silence": "", "scripts": ""}), ask)
    assert out is s and n["flagged"] == 3 and n["rewritten"] == n["dropped"] == 0
    _, rep = clone_gate.prune_script(out, SOURCE, ask)
    assert rep["verified"] is False and "too much" in rep["why"]


def test_a_rewritten_title_is_cleaned_capped_and_leaves_no_unchecked_alternate():
    s = dict(_script(), titles=["Rosetta Stone: 1,400 Years of Silence", "Another unchecked title"])
    out, _ = clone_gate.repair_script(s, _writer({"1,400": "Rosetta *Stone*: Found <1799>"}),
                                      _asker(("1,400",)))
    assert out["title"] == "Rosetta Stone: Found 1799" and out["titles"] == [out["title"]]
    out, _ = clone_gate.repair_script(s, _writer({"1,400": "x" * 71}), _asker(("1,400",)))
    assert out["title"] == s["title"]


def test_a_sentence_said_many_times_counts_each_time_towards_the_40_percent():
    s = _script()
    s["scenes"] = [dict(sc, narration=n) for sc, n in zip(s["scenes"], (
        "Napoleon wept.", "Napoleon wept.", "Napoleon wept.", "It has three scripts.", "It is old."))]
    out, n = clone_gate.repair_script(s, _writer({"wept": ""}), _asker(("wept",)))
    assert out is s and n["dropped"] == 0


# ------------------------------------------------------------------ through run()
class _Rendered(BaseException):
    """Raised by the first render step (not an Exception: run() must not swallow it)."""


def _run(monkeypatch, tmp_path, *, bad=(), writer=None, fact=None, words=40, scenes=8, grow=None):
    """run() of a clone up to the render step with the REAL repair, sentence check and length floor.
    Returns (rendered, ledger rows, scripts the fact gate was asked about, prompts to the writer)."""
    from factverse import ai_pipeline as ap, vision
    rows, asked, prompts, box = [], [], [], {}
    # distinct words per scene, or the duplicate check drops scenes
    body = [" ".join(f"{chr(97 + i)}{chr(97 + j // 26)}{chr(97 + j % 26)}word" for j in range(words - 3))
            for i in range(scenes)]
    script = {"title": "Rosetta Stone", "titles": ["Rosetta Stone"], "thumb_text": "FOUND 1799",
              "description": "d", "tags": ["a"], "format": "evergreen", "grounding": SOURCE * 4,
              "source_url": "https://en.wikipedia.org/wiki/Rosetta_Stone",
              "scenes": [{"scene_num": i + 1, "narration": f"Scene fact{i} {b} end.",
                          "visual_query": "stone"} for i, b in enumerate(body)]}

    def write(prompt, **kw):
        if "SENTENCES:" not in prompt:
            return grow(prompt) if grow and "additions" in prompt else None
        prompts.append(prompt)
        return writer(prompt, **kw) if writer else None

    def fact_check(s, hooks, src):
        asked.append(" ".join(sc["narration"] for sc in s["scenes"]))
        return fact(s) if fact else {"passed": True, "checked": 3, "critical_failures": [],
                                     "soft_failures": []}

    def render(s, *_a, **_k):
        box["script"] = s
        raise _Rendered
    monkeypatch.setenv("SOURCE_REPAIR", "1")
    monkeypatch.setattr(ap, "CLONE_LANE", "explainer")
    monkeypatch.setattr(ap, "MIN_WORDS", {"evergreen": 320})
    monkeypatch.setattr(ap.fv, "TEMP", tmp_path)
    monkeypatch.setattr(ap.llm, "generate_json", write)
    monkeypatch.setattr(vision, "ask", _asker(bad))
    monkeypatch.setattr(ap, "decide_format", lambda f, r: ("evergreen", None))
    monkeypatch.setattr(ap, "build_script", lambda f, r, v: script)
    monkeypatch.setattr(ap, "critique_pass", lambda s: s)
    monkeypatch.setattr(ap, "mark_failed", lambda *_a: None)
    monkeypatch.setattr(ap.gates, "advice_framing", lambda t: {"advice": False})
    monkeypatch.setattr(ap.gates, "fact_check", fact_check)
    monkeypatch.setattr(ap, "record_run", lambda **k: rows.append(k))
    monkeypatch.setattr(ap, "_render_longform", render)
    try:
        assert ap.run(publish=False, force_format="evergreen") is None
    except _Rendered:
        pass
    return box.get("script"), rows, asked, prompts


def test_run_repairs_before_the_fact_gate_and_renders_the_corrected_script(monkeypatch, tmp_path):
    made, rows, asked, _ = _run(
        monkeypatch, tmp_path, bad=("fact2 ",),
        writer=_writer({"fact2 ": "Scene corrected " + "good " * 36 + "end."}))
    assert made and "corrected" in made["scenes"][2]["narration"] and rows == []
    assert len(asked) == 1 and "corrected" in asked[0] and "fact2 " not in asked[0]


def test_run_a_fact_gate_refusal_is_final_and_never_reaches_the_render(monkeypatch, tmp_path):
    """RVUPLOADS M1-M3: the gate is asked ONCE. The stub passes any second ask, so a second chance
    of any kind renders here and fails this test."""
    calls = []

    def fact(s):
        calls.append(1)
        claim = {"text": "fact2", "critical": True, "verdict": "unsupported"}
        first = len(calls) == 1
        return {"passed": not first, "checked": 1, "soft_failures": [],
                "critical_failures": [claim] if first else []}
    for bad in ((), ("fact2 ",)):              # nothing to repair / repaired and still refused
        calls.clear()
        made, rows, asked, prompts = _run(
            monkeypatch, tmp_path, bad=bad, fact=fact,
            writer=_writer({"fact2 ": "Scene corrected " + "good " * 36 + "end."}))
        assert made is None and len(asked) == 1
        assert [r["status"] for r in rows] == ["FACTCHECK_BLOCKED"]
        assert rows[0]["factcheck"]["critical_failures"][0]["text"] == "fact2"
        assert len(prompts) == (1 if bad else 0)       # no writer call after the refusal


def test_run_stops_when_the_repair_leaves_too_little(monkeypatch, tmp_path):
    drop = _writer({f"fact{i} ": "" for i in (0, 1, 2)})
    made, rows, asked, _ = _run(monkeypatch, tmp_path, bad=("fact0 ", "fact1 ", "fact2 "), writer=drop)
    assert made is None and asked == []                 # 5 scenes, 200 of 320 words: under 85%
    assert rows[0]["status"] == "NO_SCRIPT" and "5 scenes, 200 words" in rows[0]["reason"]


def test_run_stops_when_the_sentence_check_leaves_too_little(monkeypatch, tmp_path):
    """The repair's writer is down, so the sentence check itself cuts 3 of 8 scenes."""
    made, rows, asked, _ = _run(monkeypatch, tmp_path, bad=("fact0 ", "fact1 ", "fact2 "))
    assert made is None and len(asked) == 1
    assert [r["status"] for r in rows] == ["NO_SCRIPT"]


def test_run_grows_a_script_the_repair_shortened_from_the_source(monkeypatch, tmp_path):
    new = [{"after_scene": 2, "visual_query": "stone", "narration":
            "Added " + " ".join(f"{x}{chr(97 + j // 26)}{chr(97 + j % 26)}extra" for j in range(39))}
           for x in "xyz"]
    made, rows, asked, _ = _run(
        monkeypatch, tmp_path, bad=("fact0 ", "fact1 ", "fact2 "),
        writer=_writer({f"fact{i} ": "" for i in (0, 1, 2)}),
        grow=lambda p: {"additions": new} if SOURCE in p else None)
    assert made and rows == [] and len(made["scenes"]) == 8 and "Added" in asked[0]


def test_the_length_floor_uses_the_pipelines_own_numbers():
    from factverse import ai_pipeline as ap
    s = {"scenes": [{"narration": "w " * 20}] * 5}
    assert ap.clone_too_short(s, 117) == "" and ap.clone_too_short(s, 118)      # 85% = 99.45 / 100.3
    assert ap.clone_too_short({"scenes": s["scenes"][:4]}, 10)
