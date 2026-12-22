"""Order 1223-YTGATE: one memory per channel plus one shared file. No network, no model."""
import datetime as dt
import json
from pathlib import Path

import pytest

from factverse import ai_pipeline as ap
from factverse import channel_memory as cm
from factverse import state_merge as sm

ROOT = Path(__file__).resolve().parent.parent
DAY = dt.date(2026, 12, 21)


def _vid(i):
    return f"v{i:010d}"


def _row(i, fmt="evergreen", title="Plain Words Here", day="2026-11-10", **over):
    return {"status": "PUBLISHED", "format": fmt, "title": title, "youtube_url": f"https://youtube.com/watch?v={_vid(i)}",
            "timestamp": f"{day}T09:00:00", "publish_at": f"{day}T16:45:00Z",
            "confidence": {"score": 0.8, "components": {"facts": 1.0, "policy": 0.9}}, **over}


def _views(**kv):
    return {_vid(int(k[1:])): {"views": float(v)} for k, v in kv.items()}


def _data(tools=6, tool_views=200, plain=8, plain_views=20):
    rows = [_row(i, "tool", f"Kit {i}") for i in range(tools)] + [_row(100 + i) for i in range(plain)]
    m = {_vid(i): {"views": float(tool_views)} for i in range(tools)}
    m.update({_vid(100 + i): {"views": float(plain_views)} for i in range(plain)})
    return rows, m


def _by_key(lines):
    return {x["key"]: x for x in lines}


@pytest.fixture
def on(monkeypatch, tmp_path):
    """Memory on, in an empty checkout of its own."""
    monkeypatch.setenv("CHANNEL_MEMORY", "1")
    monkeypatch.setattr(cm.fv, "BASE", tmp_path)
    monkeypatch.setattr(cm.fv, "CHANNEL_HANDLE", "tooldojo")
    (tmp_path / "state").mkdir()
    return tmp_path


def _save(base, rel, *lines):
    (base / rel).write_text(cm.dump(list(lines)), encoding="utf-8")


def _lesson(key="subject:cost", kind="failed", n=9, weak=False, scope=("evergreen",), **over):
    return {"key": key, "kind": kind, "text": "the subject 'cost'", "number": 3, "against": 12, "unit": "median views",
            "n": n, "weak": weak, "date": "2026-12-01", "video": _vid(1), "scope": list(scope), "updated": "2026-12-20", **over}


# ------------------------------------------------------------------ lessons
def test_a_clear_difference_becomes_a_lesson_with_its_numbers():
    rows, m = _data()
    got = _by_key(cm.lessons(cm.videos(rows, m, DAY))[0])
    x = got["format:tool"]
    assert (x["kind"], x["number"], x["against"], x["n"], x["weak"]) == ("worked", 200, 20, 6, False)
    assert x["date"] == "2026-11-10" and x["video"] in m and got["format:evergreen"]["kind"] == "failed"


def test_fewer_than_five_videos_is_weak_and_fewer_than_three_is_nothing():
    for n, want in ((5, False), (4, True)):
        rows, m = _data(tools=n)
        assert _by_key(cm.lessons(cm.videos(rows, m, DAY))[0])["format:tool"]["weak"] is want
    rows, m = _data(tools=2)
    assert "format:tool" not in _by_key(cm.lessons(cm.videos(rows, m, DAY))[0])


def test_a_difference_nobody_watched_is_weak():
    rows, m = _data(tools=6, tool_views=12, plain_views=4)            # 72 views in all
    assert _by_key(cm.lessons(cm.videos(rows, m, DAY))[0])["format:tool"]["weak"] is True


def test_small_differences_and_young_videos_teach_nothing():
    rows, m = _data(tool_views=39)
    assert cm.lessons(cm.videos(rows, m, DAY))[0] == []
    rows, m = _data()
    assert cm.videos(rows, m, dt.date(2026, 11, 16)) == []            # 6 days old


def test_a_subject_is_judged_inside_its_formats_and_never_from_tools():
    rows = [_row(i, title="Quantum Physics Story") for i in range(6)] + [_row(20 + i) for i in range(6)]
    rows += [_row(40 + i, "tool", "Quantum Kit") for i in range(6)]
    m = {cm.learn.video_id(r["youtube_url"]): {"views": 5000.0 if r["format"] == "tool" else 1.0 if "Quantum" in r["title"] else 50.0}
         for r in rows}
    x = _by_key(cm.lessons(cm.videos(rows, m, DAY))[0])["subject:quantum"]
    assert (x["kind"], x["number"], x["against"], x["scope"]) == ("failed", 1, 50, ["evergreen"])


# ------------------------------------------------------------------ rules and verdicts
def test_rules_count_the_ledger():
    rows = [_row(1, "tool", opening={"passed": True}),
            {"status": "OPENING_BLOCKED", "format": "tool", "timestamp": "2026-12-02T01:00:00", "opening": {"failures": ["limitation_missing"]}},
            {"status": "OPENING_BLOCKED", "format": "tool", "timestamp": "2026-12-03T01:00:00", "opening": {"failures": ["scene_count"]}},
            {"status": "FACTCHECK_BLOCKED", "timestamp": "2026-12-04T01:00:00"}]
    got = _by_key(cm.rules(rows))
    assert (got["rule:limit"]["number"], got["rule:limit"]["n"], got["rule:limit"]["date"]) == (1, 3, "2026-12-02")
    assert got["rule:limit"]["video"] == _vid(1) and got["rule:limit"]["weak"] is True
    assert (got["rule:facts"]["number"], got["rule:facts"]["n"]) == (1, 2) and "rule:advice" not in got


@pytest.mark.parametrize("views,word", [(9, "weak"), (60, "usual"), (99, "usual"), (100, "good"), (None, "new")])
def test_verdict_word(views, word):
    v = cm.verdict(_row(1), {} if views is None else _views(v1=views), {"evergreen": 20.0}, DAY)
    assert v["text"].startswith(word + ":") and v["n"] == 1
    if views is None:
        assert v["number"] == 0.8 and "not measured" in v["unit"]


def test_verdict_gives_its_reasons():
    row = _row(1, "tool", opening={"passed": True, "attempts": 2}, claims_fixed=["x"],
               confidence={"score": 0.5, "components": {"facts": 0.4, "policy": 0.9}})
    v = cm.verdict(row, _views(v1=900), {"tool": 100.0}, DAY)
    assert v["why"] == "9.0x the tool median of 100; opening passed on try 2; low marks: facts 0.40; 1 claim(s) corrected"


def test_one_verdict_per_finished_video_and_none_for_a_stopped_one():
    rows, m = _data(tools=3, plain=3)
    rows.append({"status": "OPENING_BLOCKED", "format": "tool", "timestamp": "2026-12-20T01:00:00"})
    lines = cm.build(rows, m, DAY, [])
    assert sum(x["kind"] == "verdict" for x in lines) == 6


# ------------------------------------------------------------------ the 40 lines
def test_the_file_keeps_40_lines_and_drops_the_weak_and_old_first():
    rule = dict(_lesson("rule:x", "rule"), date="2020-01-01")
    strong = [_lesson(f"subject:s{i}", date="2025-01-01") for i in range(10)]
    weak = [_lesson(f"subject:w{i}", weak=True, date=f"2026-11-{i + 1:02d}") for i in range(30)]
    got = cm.prune(weak + strong + [rule])
    keys = {x["key"] for x in got}
    assert len(got) == 40 and "rule:x" in keys and {x["key"] for x in strong} <= keys
    assert "subject:w0" not in keys and "subject:w1" in keys


def test_a_lesson_the_data_disproves_goes_and_one_it_cannot_measure_stays():
    rows, m = _data(tool_views=20)
    old = [_lesson("format:tool", "worked"), _lesson("subject:retired", date="2026-10-01")]
    keys = {x["key"] for x in cm.build(rows, m, DAY, old)}
    assert "format:tool" not in keys and "subject:retired" in keys


def test_a_lesson_two_channels_hold_becomes_shared():
    a, b = _lesson(n=9), _lesson(n=6)
    got = _by_key(cm.build_shared([], DAY, [], [[a, _lesson("subject:one")], [b, _lesson("subject:w", weak=True)]]))
    assert set(got) == {"subject:cost"} and got["subject:cost"]["n"] == 15 and got["subject:cost"]["channels"] == 2


def test_update_writes_both_files_and_every_line_is_complete(on):
    rows, m = _data()
    rows.append({"status": "FACTCHECK_BLOCKED", "timestamp": "2026-12-04T01:00:00"})
    (on / "runs.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    (on / "an.jsonl").write_text(json.dumps({"ledger_headers": ["video", "views", "averageViewDuration"],
                                             "ledger_videos": [[k, v["views"], 9] for k, v in m.items()]}), encoding="utf-8")
    cm.update(DAY, on / "runs.jsonl", on / "an.jsonl")
    for rel in cm.FILES:
        lines = cm.load(rel)
        assert lines and all(isinstance(x["number"], (int, float)) and x["n"] >= 1 and x["date"] and x["video"] for x in lines)
        assert all(str(x["n"]) in cm.say(x) and str(x["number"]).rstrip("0").rstrip(".") in cm.say(x) for x in lines)


def test_the_committed_files_are_complete():
    for rel in cm.FILES:
        lines = cm.parse((ROOT / rel).read_text(encoding="utf-8"))
        assert 0 < len(lines) <= 40 and all(x["n"] >= 1 and x["date"] and x["video"] for x in lines)


# ------------------------------------------------------------------ reading
def test_at_most_eight_strong_lines_reach_a_prompt(on):
    _save(on, cm.SHARED, _lesson("rule:facts", "rule", scope=(), unit="scripts stopped for it"))
    _save(on, cm.CHANNEL, *[_lesson(f"subject:s{i}") for i in range(12)], _lesson("subject:w", weak=True),
          _lesson("subject:few", n=4), dict(_lesson("verdict:1", "verdict"), why="x"))
    text = cm.prompt_block("evergreen")
    assert text.count("\n- ") == 8 and "RULE:" in text.split("\n- ")[1]
    assert "weak" not in text and "VERDICT" not in text and "(4 videos" not in text and _vid(1) not in text


def test_scope_and_format_lessons(on):
    _save(on, cm.CHANNEL, _lesson("subject:a"), _lesson("format:tool", "worked", scope=("tool",), text="tool videos"))
    assert "tool videos" not in cm.prompt_block("evergreen") and "tool videos" in cm.prompt_block("evergreen", choosing=True)
    assert cm.prompt_block("tool") == ""                              # nothing learnt inside this format


def test_off_or_broken_reads_nothing(on, monkeypatch):
    (on / cm.CHANNEL).write_text('not json\n{"key":"subject:x","kind":"failed","n":9}\n', encoding="utf-8")
    assert cm.prompt_block("evergreen", choosing=True) == ""           # a hand-edited line without a number
    _save(on, cm.CHANNEL, _lesson())
    monkeypatch.setenv("CHANNEL_MEMORY", "0")
    ideas = [{"title_idea": "The Cost of AI"}, {"title_idea": "How Rain Works"}]
    assert cm.prompt_block("evergreen") == "" and cm.avoid_last(ideas, "evergreen", ap.subject_terms) == ideas
    monkeypatch.setattr(cm, "update", lambda: pytest.fail("written with the switch off"))
    assert cm.main() == 0


def _topic(monkeypatch, *ideas):
    prompts = []
    monkeypatch.setattr(ap, "_read_json", lambda p, default: default)
    monkeypatch.setattr(ap.learn, "read_runs", lambda *a: [])
    monkeypatch.setattr(ap.llm, "generate_json",
                        lambda p, **k: prompts.append(p) or {"topics": [{"title_idea": i} for i in ideas]})
    return ap.pick_evergreen_topic([])["title_idea"], prompts[0]


def test_topic_choice_tries_a_failed_subject_last(on, monkeypatch):
    ideas = ("Why AI Has a Huge Cost", "How Vector Databases Work")
    _save(on, cm.CHANNEL, _lesson())
    got, prompt = _topic(monkeypatch, *ideas)
    assert got == ideas[1] and "CHANNEL MEMORY" in prompt
    assert _topic(monkeypatch, ideas[0])[0] == ideas[0]               # last, not dropped
    monkeypatch.setenv("CHANNEL_MEMORY", "0")
    got, off = _topic(monkeypatch, *ideas)
    assert got == ideas[0] and "CHANNEL MEMORY" not in off
    assert off == prompt.replace(prompt[prompt.index("\nCHANNEL MEMORY"):prompt.index("\n\nPropose 5")], "")


def test_the_writers_read_it_and_off_is_the_old_prompt(on, monkeypatch):
    _save(on, cm.SHARED, _lesson("rule:facts", "rule", scope=(), unit="scripts stopped for it", text="Only facts."))
    prompts = []
    monkeypatch.setattr(ap.llm, "generate_json", lambda p, **k: prompts.append(p))
    monkeypatch.setattr(ap, "fetch_text", lambda u, limit=4000: "word " * 700)
    monkeypatch.setattr(ap, "_verified_facts", lambda u: {})
    monkeypatch.setattr(ap, "_top_issues", lambda u: [])
    item = {"title": "o/tool", "source": "g", "url": "https://github.com/o/tool"}
    calls = (lambda: ap.script_tool(item), lambda: ap.script_news(item), lambda: ap.script_evergreen({"title_idea": "T"}),
             lambda: ap.script_roundup([dict(item, kind="news", source=str(i)) for i in range(3)]))
    for call in calls:
        monkeypatch.setenv("CHANNEL_MEMORY", "1")
        call()
        monkeypatch.setenv("CHANNEL_MEMORY", "0")
        call()
        with_it, without = prompts[-2:]
        block = with_it[with_it.index("\nCHANNEL MEMORY"):]
        block = block[:block.index("\n", block.index("- RULE")) + 1]
        assert "Only facts." in block and with_it.replace(block, "") == without


# ------------------------------------------------------------------ state files (the CI trap)
def test_the_files_are_stashed_and_merged():
    wf = (ROOT / ".github" / "workflows" / "publish.yml").read_text(encoding="utf-8")
    for rel in cm.FILES:
        assert rel in sm.FILES and rel in wf
    assert cm.channel_file("tooldojo") == cm.CHANNEL and cm.channel_file("cl-history") == "state/memory_clhistory.jsonl"
    assert json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["channel_handle"] == "tooldojo"


def test_merge_keeps_the_later_measurement_and_never_revives_a_dropped_lesson():
    old = cm.dump([_lesson("subject:gone", updated="2026-12-20"), _lesson("subject:kept", updated="2026-12-20")])
    new = cm.dump([_lesson("subject:kept", updated="2026-12-21", n=11)])
    for theirs, ours in ((old, new), (new, old)):
        got = cm.parse(sm.merge_file(cm.CHANNEL, ours, theirs))
        assert [(x["key"], x["n"]) for x in got] == [("subject:kept", 11)]
    assert sm.merge_file(cm.CHANNEL, None, old) and sm.merge_file(cm.CHANNEL, "broken", old)
    assert sm.merge_file(cm.CHANNEL, None, None) is None


def test_analytics_updates_the_memory_after_the_snapshot(monkeypatch, tmp_path):
    from factverse import analytics
    order = []
    monkeypatch.setattr(analytics, "OUT", tmp_path / "a.jsonl")
    monkeypatch.setattr(analytics, "collect", lambda: order.append("snapshot") or {"channel_days": [], "top_videos_7d": []})
    monkeypatch.setattr(analytics.learn, "main", lambda: 0)
    monkeypatch.setattr(cm, "main", lambda: order.append("memory") or 0)
    assert analytics.main() == 0 and order == ["snapshot", "memory"]


# ------------------------------------------------------------------ order 1223-YTFIX S8: a damaged file heals
@pytest.mark.parametrize("damage", [
    b"\xff\xfe junk\n", b'{"key": "x\xff", "kind": "worked", "text": "t"}\n', b"<<<<<<< ours\n", b'{"key": "cut off',
    b'{"key": 5, "kind": "worked", "date": "2026-12-01"}\n',
    b'{"key": "x", "kind": "worked", "n": 9, "number": "a", "against": 1, "text": "t", "date": "2026-12-01"}\n',
    b'{"key": "x", "kind": "worked", "n": 9, "number": NaN, "against": 1, "text": "t", "date": "2026-12-01"}\n',
    b'{"key": "x", "kind": ["worked"], "n": 9, "number": 1, "against": 1, "text": "t", "date": "2026-12-01"}\n',
    b'{"key": "x", "kind": "worked", "n": 9, "number": 1, "against": 1, "text": "t", "date": 7}\n',
    b'{"key": "x", "kind": "worked", "n": 9, "number": 1, "against": 1, "text": "t", "date": "2026-12-01", "scope": 3}\n',
    b'{"key": "x", "kind": "verdict", "n": 1, "number": 1, "text": "t", "date": "2026-12-01", "unit": "views"}\n'])
@pytest.mark.parametrize("rel", cm.FILES)
def test_a_damaged_line_counts_as_absent_and_the_next_run_heals_the_file(on, damage, rel, capsys):
    rows, m = _data()
    (on / "state" / "runs.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    (on / "an.jsonl").write_text(json.dumps({"ledger_headers": ["video", "views", "averageViewDuration"],
                                             "ledger_videos": [[k, v["views"], 9] for k, v in m.items()]}), encoding="utf-8")
    good = _lesson("subject:kept")
    (on / rel).write_bytes(cm.dump([good]).encode() + damage)
    assert [x["key"] for x in cm.load(rel)] == ["subject:kept"]
    assert cm.prompt_block("evergreen") and cm.avoid_last([{"title_idea": "a"}], "evergreen", lambda t: set())
    cm.update(DAY, on / "state" / "runs.jsonl", on / "an.jsonl")
    healed = (on / rel).read_bytes()
    assert damage not in healed and b"subject:kept" in healed
    assert len(cm.load(rel)) == len(healed.decode("utf-8").splitlines()) and "not updated" not in capsys.readouterr().out


def test_the_cap_keeps_the_newest_verdicts_only(on):
    """S9: the file holds 40 lines, so an old video's verdict is not there."""
    lines = [dict(_lesson(f"verdict:{i:03d}", "verdict", weak=True), why="w", date=f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}")
             for i in range(132)]
    kept = cm.prune([_lesson("subject:a")] + lines)
    assert len(kept) == 40 and {x["key"] for x in kept if x["kind"] == "verdict"} == {f"verdict:{i:03d}" for i in range(93, 132)}
