"""F4 of docs/spec/KESTREL-MERGE-1223.md: neighbours of a winning tool video."""
import datetime as dt
import json

import pytest

from factverse import ai_pipeline as ap
from factverse import winners as w

DAY = dt.date(2026, 12, 21)
VID, OLDER, NEWS = "qWtdahDU7GA", "AAAAAAAAAA1", "BBBBBBBBBB2"


def _row(vid, published, fmt="tool", url="https://github.com/acme/gpu-unlock"):
    return {"status": "PUBLISHED", "format": fmt, "youtube_url": f"https://youtube.com/watch?v={vid}",
            "timestamp": f"{published}T09:00:00", "publish_at": f"{published}T16:45:00Z",
            "source_url": url, "title": "gpu-unlock Demo"}


def _views(**kv):
    return {k: {"views": float(v)} for k, v in kv.items()}


def _found(name, stars, desc="open source ai agent"):
    return {"title": f"{name}: {desc}", "url": f"https://github.com/{name}", "source": w.SOURCE,
            "score": float(stars), "published": "", "kind": "tool", "niche": False}


@pytest.fixture
def on(monkeypatch, tmp_path):
    monkeypatch.setenv("WINNER_FOLLOWUPS", "1")
    runs, stats = tmp_path / "runs.jsonl", tmp_path / "analytics.jsonl"
    runs.write_text(json.dumps(_row(VID, "2026-12-15")) + "\n", encoding="utf-8")
    stats.write_text(json.dumps({"ledger_headers": ["video", "views", "averageViewDuration"],
                                 "ledger_videos": [[VID, 2525, 60]]}) + "\n", encoding="utf-8")
    monkeypatch.setattr(w.signal_engine, "_used_titles", lambda: [])
    monkeypatch.setattr(w.signal_engine, "_used_urls", lambda: {"https://github.com/acme/covered",
                                                                "https://github.com/acme/gpu-unlock"})
    calls = []
    results = [_found("acme/gpu-unlock", 9000), _found("bo/gpu-unlock-win", 60),
               _found("acme/covered", 800), _found("cy/gpu-unlock-mac", 700),
               _found("di/gpu-toolbox", 70), _found("ed/unlock-panel", 900)]
    monkeypatch.setattr(w.sources, "github_search",
                        lambda q, source, n=50: calls.append(q) or list(results))
    return {"runs": runs, "stats": stats, "calls": calls, "results": results}


@pytest.mark.parametrize("published,views,hit", [
    ("2026-12-15", 300, True), ("2026-12-15", 299, False),
    ("2026-11-30", 300, True), ("2026-11-29", 300, False),      # 21 and 22 days old
    ("2026-12-22", 900, False)])                                # not public yet
def test_threshold_and_age_edges(published, views, hit):
    got = w.newest_winner([_row(VID, published)], _views(**{VID: views}), DAY)
    assert bool(got) is hit


def test_newest_winner_wins_and_other_formats_are_ignored():
    rows = [_row(OLDER, "2026-12-05"), _row(VID, "2026-12-15"), _row(NEWS, "2026-12-18", fmt="news")]
    assert w.newest_winner(rows, _views(**{OLDER: 9000, VID: 400, NEWS: 9000}), DAY)["id"] == VID


def test_a_winner_without_a_repo_is_skipped():
    row = _row(VID, "2026-12-15", url="https://huggingface.co/org/model")
    assert w.newest_winner([row], _views(**{VID: 900}), DAY) is None


def test_the_winner_its_ports_and_covered_repos_are_excluded_most_stars_first(on, capsys):
    got = w.items(DAY, on["runs"], on["stats"])
    assert on["calls"] == ["gpu unlock in:name,description stars:>50"]
    assert [c["url"].split("/")[-1] for c in got] == ["unlock-panel", "gpu-toolbox"]
    assert all(c["kind"] == "tool" and c["source"] == "winner/related" for c in got)
    assert VID in capsys.readouterr().out


def test_at_most_five(on, monkeypatch):
    names = ["alpha", "bravo", "carol", "delta", "echos", "foxes", "golfs"]
    monkeypatch.setattr(w.sources, "github_search",
                        lambda *a: [_found(f"{n}/{n}-kit", 100 + i, f"{n} ai") for i, n in enumerate(names)])
    assert len(w.items(DAY, on["runs"], on["stats"])) == 5


def test_missing_analytics_file_and_api_error_give_nothing(on, monkeypatch, tmp_path):
    assert w.items(DAY, on["runs"], tmp_path / "none.jsonl") == []
    monkeypatch.setattr(w.sources, "github_search", lambda *a: 1 / 0)
    assert w.items(DAY, on["runs"], on["stats"]) == []


def test_flag_off_makes_no_call(on, monkeypatch):
    monkeypatch.setenv("WINNER_FOLLOWUPS", "0")
    assert w.items(DAY, on["runs"], on["stats"]) == [] and on["calls"] == []


# ------------------------------------------------------------------ the tool lane
def _tool(name):
    return {"title": name, "url": f"https://github.com/{name}", "kind": "tool"}


def _tried(monkeypatch, winner_items):
    tried = []
    monkeypatch.setattr(ap.memory, "followup_items", lambda: [_tool("own/followup")])
    monkeypatch.setattr(ap.winners, "items", lambda: winner_items)
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    monkeypatch.setattr(ap, "mark_failed", lambda t: None)
    monkeypatch.setattr(ap, "script_tool", lambda c: tried.append(c["title"]) or None)
    monkeypatch.setattr(ap, "pick_evergreen_topic", lambda r: None)
    monkeypatch.setattr(ap, "script_news", lambda *a, **k: None)
    ap.build_script("tool", [_tool("acme/ranked"), _tool("acme/near")])
    return tried


def test_neighbours_go_after_the_follow_up_and_are_tried_once(monkeypatch):
    assert _tried(monkeypatch, [_tool("acme/near")]) == ["own/followup", "acme/near", "acme/ranked"]


def test_no_neighbours_leaves_the_old_order(monkeypatch):
    assert _tried(monkeypatch, []) == ["own/followup", "acme/ranked", "acme/near"]
