"""Order 0101-YTNEWS: a blocked story leads to the next story, and a news script names its sources.

No network, no LLM: both are stubbed where the pipeline sees them."""
import json

import pytest

from factverse import ai_pipeline as ap

ROADMAP = "When OpenAI ships your roadmap: 5 lessons for AI founders in 2027"   # blocked twice on 2026-12-29


def _ns_story(title, url="https://techcrunch.com/x", **kw):
    return {"title": title, "url": url, "source": "TechCrunch", "kind": "news", "fit_score": 50, **kw}


@pytest.fixture
def ns_state(tmp_path, monkeypatch):
    monkeypatch.setattr(ap, "FAILED_TOPICS", tmp_path / "failed.json")
    monkeypatch.setattr(ap, "RUNS_LOG", tmp_path / "runs.jsonl")
    monkeypatch.setattr(ap, "LAST_RANKED", [])
    monkeypatch.setattr(ap, "_recent_hook_patterns", lambda n=6: [])
    monkeypatch.setattr(ap.learn, "active_hook_patterns", lambda: None)
    return tmp_path


# =============================================================== 2. the next story of the day
def _ns_day(monkeypatch, ranked, blocked, first):
    """Run the real run() -> gate -> _fall_back chain with the advice gate blocking `blocked`.
    Returns what was written, in order. A script that passes the gate ends the run (fact check)."""
    written = []

    def news(c, **k):
        written.append(c["title"])
        return {"title": c["title"], "format": "news", "description": "d", "tags": [],
                "scenes": [{"scene_num": i, "narration": f"{c['title']} {i}", "visual_query": "v"}
                           for i in range(6)]}

    def evergreen(t):
        written.append("EVERGREEN")
        return dict(news({"title": "EVERGREEN-SCRIPT"}), format="evergreen")

    class Passed(Exception):
        pass

    monkeypatch.setenv("TOOL_FORMAT", "1")
    for off in ("OUTLIER_SCOUT", "TOOL_SUPPLY_WIDE", "QUERY_MAP"):
        monkeypatch.setenv(off, "0")
    monkeypatch.setattr(ap.signal_engine, "rank", lambda limit=20: list(ranked))
    monkeypatch.setattr(ap, "decide_format",
                        lambda f, r, **k: (f, None) if f else (first, None))
    monkeypatch.setattr(ap, "script_news", news)
    monkeypatch.setattr(ap, "script_evergreen", evergreen)
    monkeypatch.setattr(ap, "script_tool", lambda c: dict(news(c), format="tool"))
    monkeypatch.setattr(ap, "pick_evergreen_topic", lambda r: {"title_idea": "How chips work"})
    monkeypatch.setattr(ap, "critique_pass", lambda s: s)
    monkeypatch.setattr(ap, "enforce_length", lambda s, n: s)
    monkeypatch.setattr(ap, "enforce_max_length", lambda s, n: s)
    monkeypatch.setattr(ap, "place_description_blocks", lambda s: None)
    monkeypatch.setattr(ap, "verbatim_overlap", lambda a, b: 0.0)
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: None)
    monkeypatch.setattr(ap.gates, "advice_framing",
                        lambda n: {"advice": any(b in n for b in blocked), "evidence": "x"})

    def passed(*a, **k):
        raise Passed
    monkeypatch.setattr(ap.gates, "fact_check", passed)
    try:
        ap.run(publish=False)
    except Passed:
        pass
    return [w for w in written if w != "EVERGREEN-SCRIPT"]


def test_a_blocked_story_leads_to_the_next_story(monkeypatch, ns_state):
    """2026-12-29, ledger rows 394 and 395: the same story was written and blocked twice."""
    day = [_ns_story(ROADMAP), _ns_story("Anthropic agents run the show"), _ns_story("Third story")]
    assert _ns_day(monkeypatch, day, [ROADMAP], "news") == [ROADMAP, "Anthropic agents run the show"]
    rows = [json.loads(x) for x in (ns_state / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(r["status"], r["format"]) for r in rows] == [("ADVICE_BLOCKED", "news")]


def test_a_blocked_tool_video_leads_to_a_story_before_an_evergreen(monkeypatch, ns_state):
    """2026-12-28, -30, -31: OPENING_BLOCKED tool, then an evergreen, while stories were on the list."""
    day = [_ns_story("org/repo: a tool", "https://github.com/org/repo", kind="tool"), _ns_story("Story one")]
    monkeypatch.setenv("EVIDENCE_REQUIRED", "0")
    assert _ns_day(monkeypatch, day, ["org/repo"], "tool") == ["org/repo: a tool", "Story one"]


def test_two_blocked_stories_still_leave_the_evergreen(monkeypatch, ns_state):
    day = [_ns_story("org/repo: a tool", "https://github.com/org/repo", kind="tool"),
           _ns_story("Story one"), _ns_story("Story two"), _ns_story("Story three")]
    got = _ns_day(monkeypatch, day, ["org/repo", "Story"], "tool")
    assert got == ["org/repo: a tool", "Story one", "Story two", "EVERGREEN"]


def test_no_untried_story_means_the_evergreen_as_before(monkeypatch, ns_state):
    assert _ns_day(monkeypatch, [_ns_story(ROADMAP)], [ROADMAP], "news")[:2] == [ROADMAP, "EVERGREEN"]


def test_the_owner_forced_run_still_never_falls_back():
    assert ap._fallback_format("news", "news", False, True, True) is None
    assert ap._fallback_format("evergreen", None, False, True, True) is None
