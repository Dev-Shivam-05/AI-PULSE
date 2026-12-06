"""A7: the Great Wall Short is re-pointed at the corrected long only once that long is scheduled."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "growth"))
import a7_relink_short as rl  # noqa: E402

PLAN = {"great_wall_built": {"channel": "cl-history", "long_id": "V4c7GA1M224", "title": "t"},
        "moon_form": {"channel": "cl-space", "long_id": "4SVQNtHknDE", "title": "m"}}
SCHEDULED = {"video_id": "NEWLONG0001", "release_row": {"action": "scheduled"}}


def test_relink_changes_only_that_key():
    new, msg = rl.relink(PLAN, "great_wall_built", SCHEDULED, {})
    assert new["great_wall_built"]["long_id"] == "NEWLONG0001"
    assert new["moon_form"] == PLAN["moon_form"]
    assert PLAN["great_wall_built"]["long_id"] == "V4c7GA1M224"      # input not mutated
    assert "V4c7GA1M224 -> NEWLONG0001" in msg


def test_relink_refuses_before_the_long_is_scheduled():
    assert rl.relink(PLAN, "great_wall_built", {}, {})[0] is None
    refused = {"video_id": "NEWLONG0001", "release_row": {"action": "unconfirmed"}}
    assert rl.relink(PLAN, "great_wall_built", refused, {})[0] is None


def test_relink_refuses_a_short_already_up_on_the_old_long_but_accepts_a_finished_rerun():
    up = {"great_wall_built": {"video_id": "SHORT000001"}}
    assert rl.relink(PLAN, "great_wall_built", SCHEDULED, up)[0] is None
    done = {**PLAN, "great_wall_built": {**PLAN["great_wall_built"], "long_id": "NEWLONG0001"}}
    assert rl.relink(done, "great_wall_built", SCHEDULED, up)[0] is not None


def test_cli_dry_run_writes_nothing(tmp_path):
    import json
    p = tmp_path / "upload_plan.json"
    p.write_text(json.dumps(PLAN), encoding="utf-8")
    r = tmp_path / "upload.json"
    r.write_text(json.dumps(SCHEDULED), encoding="utf-8")
    assert rl.main([str(p), "great_wall_built", str(r), "--dry-run"]) == 0
    assert json.loads(p.read_text(encoding="utf-8")) == PLAN
    assert rl.main([str(p), "great_wall_built", str(tmp_path / "missing.json"), "--dry-run"]) == 2
    assert rl.main([str(p), "great_wall_built", str(r)]) == 0
    assert json.loads(p.read_text(encoding="utf-8"))["great_wall_built"]["long_id"] == "NEWLONG0001"
    assert (tmp_path / "upload_plan.before_a7.json").exists()
