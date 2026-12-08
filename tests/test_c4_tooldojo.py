"""growth C4: ToolDojo changes. The switches are pinned to the OLD behaviour in conftest."""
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
