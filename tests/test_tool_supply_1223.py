"""F1 of docs/spec/KESTREL-MERGE-1223.md: wider tool supply behind `tool_supply_wide`."""
import pytest

from factverse import ai_pipeline as ap
from factverse.intelligence import signal_engine as se
from factverse.intelligence import sources


class _Resp:
    def __init__(self, data, status=200):
        self._d, self.status_code = data, status

    def json(self):
        return self._d


def _repo(name, desc, stars=500):
    return {"full_name": name, "description": desc, "html_url": f"https://github.com/{name}",
            "stargazers_count": stars, "created_at": "2026-12-10T00:00:00Z"}


def _hn(url, title, points=50):
    return {"url": url, "title": title, "points": points, "created_at": "2026-12-15T00:00:00Z"}


@pytest.fixture
def feeds(monkeypatch):
    """Fake `_get`; returns the mutable answers and the recorded calls."""
    state = {"github": [], "hn": [], "status": 200, "calls": []}

    def get(url, params=None, headers=None):
        state["calls"].append((url, params or {}, headers or {}))
        if "api.github.com" in url:
            return _Resp({"items": state["github"]}, state["status"])
        return _Resp({"hits": state["hn"]})
    monkeypatch.setattr(sources, "_get", get)
    monkeypatch.setattr(se, "_used_topics", lambda: set())
    monkeypatch.setattr(se, "_used_urls", lambda: set())
    monkeypatch.setattr(se, "_GATHERED", [])
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    return state


def test_queries_match_the_spec(feeds):
    sources.github_rising()
    qs = [p["q"] for _, p, _ in feeds["calls"]]
    assert len(qs) == 2 and all(p["per_page"] == 50 and p["sort"] == "stars" for _, p, _ in feeds["calls"])
    assert qs[0].startswith("created:>") and qs[0].endswith("stars:>300")
    assert qs[1].startswith("topic:llm created:>") and qs[1].endswith("stars:>200")


def test_token_goes_in_the_header_never_the_url(feeds, monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "tok-1")
    sources.github_rising()
    for url, params, headers in feeds["calls"]:
        assert headers["Authorization"] == "Bearer tok-1"
        assert "tok-1" not in url + str(params)


def test_same_repo_from_two_sources_appears_once(feeds):
    feeds["github"] = [_repo("acme/Agent-Kit", "an ai agent toolkit")]
    feeds["hn"] = [_hn("https://github.com/acme/agent-kit/", "Show HN: Agent Kit, an AI toolkit")]
    pool = se.tool_pool()
    assert [se.url_key(c["url"]) for c in pool] == ["github.com/acme/agent-kit"]


def test_show_hn_keeps_only_repository_links(feeds):
    feeds["hn"] = [_hn("https://github.com/acme/kit", "Show HN: Kit - local AI agent"),
                   _hn("https://acme.dev/ai", "Show HN: AI site"),
                   _hn("https://github.com/acme/kit/issues/3", "Show HN: AI issue"),
                   _hn("https://github.com/acme", "Show HN: AI org"),
                   _hn(None, "Show HN: AI text post")]
    got = sources.show_hn_repos()
    assert [c["title"] for c in got] == ["acme/kit: Kit - local AI agent"]
    assert got[0]["kind"] == "tool"


def test_non_tech_repo_without_a_keyword_is_dropped(feeds):
    feeds["github"] = [_repo("bob/sourdough", "bread journal"), _repo("acme/kit", "run any llm locally")]
    assert [c["title"].split(":")[0] for c in se.tool_pool()] == ["acme/kit"]


def test_http_403_and_a_raising_source_give_nothing(feeds, monkeypatch):
    feeds["status"] = 403
    assert sources.github_rising() == []
    monkeypatch.setattr(sources, "_get", lambda *a, **k: 1 / 0)
    assert sources.github_rising() == [] and sources.show_hn_repos() == [] and se.tool_pool() == []


def test_tools_cut_from_the_top_20_come_back_without_a_request(feeds, monkeypatch):
    cut = {"title": "acme/cut: ai tool", "url": "https://github.com/acme/cut", "source": "github/trending",
           "score": 5.0, "published": "", "kind": "tool", "niche": True}
    news = [{"title": f"AI model story number {w}", "url": f"https://n.example/{w}", "source": "news",
             "score": 1.0, "published": "", "kind": "news", "niche": True}
            for w in ("alpha", "bravo", "carol")]
    monkeypatch.setattr(sources, "gather_all", lambda: news + [cut])
    se.rank(limit=1)
    assert "https://github.com/acme/cut" in [c["url"] for c in se.tool_pool()]


def test_pool_is_limited(feeds):
    feeds["github"] = [_repo(f"o{i}/r{i}", "ai") for i in range(50)]
    assert len(se.tool_pool()) == 30


# ------------------------------------------------------------------ the list run() uses
_RANKED = [{"title": "AI story", "url": "https://n.example/a", "kind": "news"},
           {"title": "acme/one", "url": "https://github.com/acme/one", "kind": "tool"}]


def _tool(url, title="x/y"):
    return {"title": title, "url": url, "kind": "tool"}


def test_add_tools_appends_only_new_eligible_urls(feeds):
    extra = [_tool("https://github.com/acme/one/"), _tool("https://www.producthunt.com/products/z"),
             _tool("https://github.com/acme/two"), _tool("https://huggingface.co/org/model")]
    got = ap.add_tools(_RANKED, extra)
    assert got[:2] == _RANKED
    assert [c["url"] for c in got[2:]] == ["https://github.com/acme/two", "https://huggingface.co/org/model"]


def test_news_candidates_are_unchanged_by_the_pool(feeds):
    got = ap.add_tools(_RANKED, [_tool("https://github.com/acme/two")])
    assert ap.news_candidates(got) == ap.news_candidates(_RANKED)


def test_twice_failed_tools_stay_out(feeds, monkeypatch):
    monkeypatch.setattr(ap, "too_many_failures", lambda t: t == "bad/tool")
    assert ap.add_tools([], [_tool("https://github.com/bad/tool", "bad/tool")]) == []


def _run_seen(monkeypatch):
    """The ranked list run() hands to decide_format."""
    seen = {}
    monkeypatch.setattr(ap.signal_engine, "rank", lambda limit=20: [dict(c) for c in _RANKED])
    monkeypatch.setattr(ap, "decide_format", lambda f, r: seen.update(ranked=r) or ("tool", None))
    monkeypatch.setattr(ap, "build_script", lambda f, r, v: None)
    monkeypatch.setattr(ap, "record_run", lambda **k: None)
    monkeypatch.setattr(ap, "LAST_RANKED", [])
    ap.run(publish=False)
    return seen["ranked"]


def test_flag_off_leaves_the_list_identical(feeds, monkeypatch):
    monkeypatch.setattr(ap.signal_engine, "tool_pool", lambda: pytest.fail("pool read with the flag off"))
    assert _run_seen(monkeypatch) == _RANKED


def test_flag_on_appends_the_pool(feeds, monkeypatch):
    monkeypatch.setenv("TOOL_SUPPLY_WIDE", "1")
    monkeypatch.setattr(ap.signal_engine, "tool_pool", lambda: [_tool("https://github.com/acme/two")])
    got = _run_seen(monkeypatch)
    assert got[:2] == _RANKED and [c["url"] for c in got[2:]] == ["https://github.com/acme/two"]


def test_every_new_flag_off_gives_todays_topics(feeds, monkeypatch):
    """The whole of KESTREL-MERGE-1223 off: run() ranks, and the tool lane tries, exactly what they
    did before, and not one of the new modules looks anything up."""
    boom = lambda *a, **k: pytest.fail("a new feature ran with its flag off")  # noqa: E731
    monkeypatch.setattr(ap.signal_engine, "tool_pool", boom)
    monkeypatch.setattr(ap.outliers, "scan", boom)
    monkeypatch.setattr(ap.winners, "newest_winner", boom)
    monkeypatch.setattr(ap.demand, "measure", boom)
    assert _run_seen(monkeypatch) == _RANKED
    monkeypatch.undo()
    for name in ("TOOL_SUPPLY_WIDE", "DEMAND_RANK", "OUTLIER_SCOUT", "WINNER_FOLLOWUPS",
                 "FOLLOWUP_CANDIDATES", "EVIDENCE_ENGINE", "RECOVERY_COHORT", "TOPIC_SAFETY"):
        monkeypatch.setenv(name, "0")
    tried = []
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    monkeypatch.setattr(ap, "mark_failed", lambda t: None)
    monkeypatch.setattr(ap, "script_tool", lambda c: tried.append(c["url"]) or None)
    monkeypatch.setattr(ap, "pick_evergreen_topic", lambda r: None)
    monkeypatch.setattr(ap, "script_news", lambda *a, **k: None)
    tools = [_tool(f"https://github.com/acme/r{i}", f"acme/r{i}") for i in range(5)]
    ap.build_script("tool", tools)
    assert tried == [t["url"] for t in tools[:3]]
