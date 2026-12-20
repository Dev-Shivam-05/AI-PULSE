"""The pre-render pilot lint gets two writer fix passes, not one (docs/STATUS-1220.md)."""
from factverse import ai_pipeline as ap


def _run(monkeypatch, outcomes):
    """outcomes: lint results in order; the first is the initial lint, then one per fix pass."""
    seq = list(outcomes)
    monkeypatch.setattr(ap.opening, "lint", lambda script, arm: list(seq.pop(0)))
    fixes = []
    monkeypatch.setattr(ap, "_pilot_fix", lambda sc, issues, arm: fixes.append(issues) or dict(sc, fixed=len(fixes)))
    script, hard = ap._pilot_lint({"scenes": []}, "proof")
    return script, hard, fixes


def test_second_fix_pass_clears_what_the_first_missed(monkeypatch):
    _, hard, fixes = _run(monkeypatch, [["limitation_missing"], ["limitation_missing"], []])
    assert hard == [] and len(fixes) == 2          # with one pass this left ['limitation_missing']


def test_still_failing_after_two_passes_blocks(monkeypatch):
    _, hard, fixes = _run(monkeypatch, [["scene_count"], ["scene_count"], ["scene_count"]])
    assert hard == ["scene_count"] and len(fixes) == ap.LINT_FIX_PASSES == 2


def test_clean_script_spends_no_fix_pass(monkeypatch):
    _, hard, fixes = _run(monkeypatch, [[]])
    assert hard == [] and fixes == []


def test_failed_fix_stops_the_loop(monkeypatch):
    monkeypatch.setattr(ap.opening, "lint", lambda s, a: ["limitation_missing"])
    monkeypatch.setattr(ap, "_pilot_fix", lambda s, i, a: None)
    assert ap._pilot_lint({"scenes": []}, "proof")[1] == ["limitation_missing"]
