"""growth C4: ToolDojo changes. The switches are pinned to the OLD behaviour in conftest."""
import datetime as dt
import json
from pathlib import Path

import pytest

import test_p2_opening as p2
from factverse import ai_pipeline as ap

ROOT = Path(__file__).resolve().parent.parent


def _c4_normal_render_stubs(monkeypatch, tmp_path, extra=None):
    """_p2_run fails the test if a pilot render calls the normal tool lane's helpers. A
    released video IS a normal tool video, so they are stubbed and counted instead."""
    def patch(calls):
        calls.update(builds=0, code_card=0, evidence_clip=0)
        monkeypatch.setattr(ap.screencap, "inject_code_card",
                            lambda *a, **k: calls.__setitem__("code_card", calls["code_card"] + 1))
        monkeypatch.setattr(ap.receipts, "install_scene_idx", lambda s: None)
        monkeypatch.setattr(ap.receipts, "inject_receipt_clip", lambda *a, **k: None)
        monkeypatch.setattr(ap.evidence, "place_clip",
                            lambda *a, **k: calls.__setitem__("evidence_clip", 1) or "e.mp4")
        monkeypatch.setattr(ap.eng, "step5_build",
                            lambda s, clips, *a, **k: calls.__setitem__("builds", calls["builds"] + 1)
                            or str(tmp_path / "v.mp4"))
        if extra:
            extra()
    return patch


def test_c4_pilot_lint_failure_ships_the_normal_tool_video(monkeypatch, tmp_path):
    p2._p2_on(monkeypatch)
    monkeypatch.setenv("PILOT_A_BLOCKS", "0")
    patch = _c4_normal_render_stubs(
        monkeypatch, tmp_path,
        extra=lambda: monkeypatch.setattr(ap, "_pilot_lint", lambda s, arm: (s, ["limitation_missing"])))
    rows, calls = p2._p2_run(monkeypatch, tmp_path, p2._p2_script(tmp_path), [], patch=patch)
    row = rows[-1]
    assert row["status"] == "RENDER_ONLY" and row["format"] == "tool"
    assert [r["status"] for r in rows] == ["RENDER_ONLY"]          # nothing blocked, no fallback
    assert calls["render"] == 0 and calls["builds"] == 1 and calls["code_card"] == 1
    assert "experiment" not in row and "arm" not in row           # not a pilot member
    assert row["opening"] == {"passed": False, "failures": ["limitation_missing"], "stage": "script"}


def test_c4_encoded_gate_failure_rerenders_once_as_a_normal_video(monkeypatch, tmp_path):
    p2._p2_on(monkeypatch)
    monkeypatch.setenv("PILOT_A_BLOCKS", "0")
    fail = {"passed": False, "failures": ["step_late"]}
    rows, calls = p2._p2_run(monkeypatch, tmp_path, p2._p2_script(tmp_path), [fail, dict(fail)],
                             patch=_c4_normal_render_stubs(monkeypatch, tmp_path))
    assert [r["status"] for r in rows] == ["RENDER_ONLY"]
    assert calls["render"] == 2 and calls["builds"] == 3 and calls["code_card"] == 1
    assert "experiment" not in rows[-1] and rows[-1]["duration_s"] is None
    assert rows[-1]["opening"]["stage"] == "render"


def test_c4_a_refused_repair_ships_the_script_that_passed_the_gates(monkeypatch, tmp_path):
    p2._p2_on(monkeypatch)
    monkeypatch.setenv("PILOT_A_BLOCKS", "0")
    script = p2._p2_script(tmp_path)
    seen = []

    def extra():
        monkeypatch.setattr(ap, "_pilot_fix", lambda s, f, arm: dict(s, scenes=[]))
        monkeypatch.setattr(ap, "_recheck_fixed", lambda s: "factcheck")
        monkeypatch.setattr(ap.eng, "step3_download",
                            lambda s: seen.append(len(s["scenes"])) or [["stock.mp4"] for _ in s["scenes"]])
    rows, _ = p2._p2_run(monkeypatch, tmp_path, script,
                         [{"passed": False, "failures": ["step_late"]}],
                         patch=_c4_normal_render_stubs(monkeypatch, tmp_path, extra=extra))
    assert [r["status"] for r in rows] == ["RENDER_ONLY"]
    assert seen[-1] == seen[0] > 0                                 # the refused rewrite is not used


def test_c4_pilot_a_blocks_on_keeps_the_old_block(monkeypatch, tmp_path):
    p2._p2_on(monkeypatch)
    fail = {"passed": False, "failures": ["step_late"]}
    rows, _ = p2._p2_run(monkeypatch, tmp_path, p2._p2_script(tmp_path), [fail, dict(fail)])
    assert [r["status"] for r in rows[-2:]] == ["OPENING_BLOCKED", "FELL_BACK"]


@pytest.mark.parametrize("name", ["config.json", "config.example.json"])
def test_c4_config_turns_the_pilot_block_off(name):
    cfg = json.loads((ROOT / name).read_text(encoding="utf-8"))
    assert cfg["pilot_a"] is True and cfg["pilot_a_blocks"] is False


# =============================================================== tool is the default lane
def _c4_lane(monkeypatch, default="1", viral=None, news_done=True):
    monkeypatch.setenv("TOOL_DEFAULT_LANE", default)
    monkeypatch.setenv("TOOL_FORMAT", "1")
    monkeypatch.setenv("LANE_MIX_V2", "1")
    monkeypatch.setenv("DEBATE_FORMAT", "1")
    monkeypatch.setattr(ap, "viral_pick", lambda r: viral)
    monkeypatch.setattr(ap, "news_published_this_week", lambda day, rows=None: news_done)
    monkeypatch.setattr(ap.debate, "panel", lambda: [1] * 5)


_C4_WEEK = [dt.date(2026, 12, 7) + dt.timedelta(days=i) for i in range(7)]   # Mon..Sun


def _c4_sig(kind):
    return {"kind": kind, "title": f"{kind} thing", "url": "https://github.com/a/b"}


def test_c4_every_day_is_a_tutorial_day(monkeypatch):
    _c4_lane(monkeypatch)
    sigs = [_c4_sig("tool"), _c4_sig("news")]
    assert [ap.decide_format(None, sigs, today=d)[0] for d in _C4_WEEK] == ["tool"] * 7


def test_c4_switch_off_is_the_old_week(monkeypatch):
    _c4_lane(monkeypatch, default="0")
    sigs = [_c4_sig("tool"), _c4_sig("news")]
    assert [ap.decide_format(None, sigs, today=d)[0] for d in _C4_WEEK] == [
        "tool", "tool", "debate", "tool", "tool", "evergreen", "roundup"]


def test_c4_hot_story_once_a_week_and_evergreen_only_without_a_tool(monkeypatch):
    hot = (_c4_sig("news"), ap.VIRAL_THRESHOLD)
    _c4_lane(monkeypatch, viral=hot, news_done=False)
    assert ap.decide_format(None, [_c4_sig("tool")], today=_C4_WEEK[6]) == ("news", hot)
    _c4_lane(monkeypatch)
    assert ap.decide_format(None, [_c4_sig("news")], today=_C4_WEEK[0])[0] == "evergreen"
    for forced in ("news", "evergreen", "roundup", "debate"):        # a dispatch is unchanged
        assert ap.decide_format(forced, [_c4_sig("tool")], today=_C4_WEEK[0])[0] == forced


def test_c4_a_blocked_tutorial_tries_a_tutorial_before_evergreen():
    first = ap._fallback_format("tool", None, False, True, tool_first=True)
    second = ap._fallback_format("tool", first, True, True, tool_first=True)
    assert (first, second) == ("tool", "evergreen")
    assert ap._fallback_format("tool", None, False, True) == "evergreen"          # switch off
    assert ap._fallback_format("tool", "tool", False, True, tool_first=True) is None   # forced run
    assert ap._fallback_format("news", None, False, True, tool_first=True) == "tool"
    assert ap._fallback_format("evergreen", None, False, True, tool_first=True) is None


@pytest.mark.parametrize("name", ["config.json", "config.example.json"])
def test_c4_config_makes_tool_the_default_lane(name):
    cfg = json.loads((ROOT / name).read_text(encoding="utf-8"))
    assert cfg["tool_default_lane"] is True and cfg["tool_format"] is True


# =============================================================== documentation route
def _c4_tool_writer(monkeypatch, docs_route):
    p2._p2_on(monkeypatch, pilot_a=False, query=False)
    monkeypatch.setenv("EVIDENCE_DOCS_ROUTE", docs_route)
    monkeypatch.setattr(ap, "_ledger_rows", lambda: [])
    monkeypatch.setattr(ap.evidence, "gather", lambda item, probe_result=None: ap.evidence.empty("none"))
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "README pip install demo-tool " * 80)
    monkeypatch.setattr(ap, "_verified_facts", lambda u: {})
    monkeypatch.setattr(ap, "_top_issues", lambda u: [])
    seen = {}

    def fake(prompt, **k):
        seen["p"] = prompt
        return {"title": "t", "description": "d", "scenes": p2._p2_scenes(),
                "deliverable": {"kind": "command", "text": "pip install demo-tool", "url": p2._P2_GH}}
    monkeypatch.setattr(ap.llm, "generate_json", fake)
    return ap.script_tool({"title": "acme/demo-tool", "source": "github", "url": p2._P2_GH}), seen


def test_c4_no_demo_evidence_uses_the_labelled_documentation_route(monkeypatch):
    s, seen = _c4_tool_writer(monkeypatch, "1")
    assert s["evidence"]["source"] == "docs" and "documentation only" in seen["p"]
    assert ap.cohort_label_chip(s, [0.0, 9.0]) == [(0.0, 7.0, ap.evidence.LABELS["docs"])]
    s["scenes"][0]["narration"] = "We tested it and it is fast."          # still a truth failure
    assert ap.evidence.overclaims(s)


def test_c4_docs_route_off_still_skips(monkeypatch):
    s, seen = _c4_tool_writer(monkeypatch, "0")
    assert s is None and "p" not in seen
    assert ap.cohort_label_chip({"evidence": ap.evidence.docs_record(None)}, [0.0, 9.0]) == []


def test_c4_docs_route_keeps_the_candidate_without_a_probe(monkeypatch):
    p2._p2_on(monkeypatch, pilot_a=False, query=False)
    monkeypatch.setenv("EVIDENCE_DOCS_ROUTE", "1")
    monkeypatch.setattr(ap.evidence, "probe", lambda c: pytest.fail("probe gate must be off"))
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    tried = []
    monkeypatch.setattr(ap, "script_tool", lambda c: tried.append(c["title"]) or {"scenes": []})
    ap.build_script("tool", [{"kind": "tool", "title": "acme/demo-tool", "url": p2._P2_GH}])
    assert tried == ["acme/demo-tool"]


@pytest.mark.parametrize("name", ["config.json", "config.example.json"])
def test_c4_config_turns_the_docs_route_on(name):
    cfg = json.loads((ROOT / name).read_text(encoding="utf-8"))
    assert cfg["evidence_engine"] is True and cfg["evidence_docs_route"] is True
