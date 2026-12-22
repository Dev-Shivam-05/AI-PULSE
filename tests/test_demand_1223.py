"""F2 of docs/spec/KESTREL-MERGE-1223.md: demand ranking, which ships switched off. No network."""
import datetime as dt
import json
import math
from pathlib import Path

import pytest

from factverse import ai_pipeline as ap
from factverse import demand as d

ROOT = Path(__file__).resolve().parent.parent
NOW = dt.datetime.now(dt.timezone.utc)


class _Svc:
    """A YouTube client double: `videos` maps a phrase to [(title, views, age in days)]."""

    def __init__(self, videos=None, fail=False):
        self.data, self.fail, self.calls = videos or {}, fail, []

    def search(self):
        return _Call(self, "search")

    def videos(self):
        return _Call(self, "videos")


class _Call:
    def __init__(self, svc, kind):
        self.svc, self.kind = svc, kind

    def list(self, **k):
        self.svc.calls.append((self.kind, k))
        self.k = k
        return self

    def execute(self):
        if self.svc.fail:
            raise RuntimeError("quotaExceeded")
        if self.kind == "search":
            return {"items": [{"id": {"videoId": f"{self.k['q']}#{i}"}}
                              for i in range(len(self.svc.data.get(self.k["q"], [])))]}
        out = []
        for vid in self.k["id"].split(","):
            q, i = vid.rsplit("#", 1)
            title, views, age = self.svc.data[q][int(i)]
            born = (NOW - dt.timedelta(days=age)).strftime("%Y-%m-%dT%H:%M:%SZ")
            out.append({"snippet": {"title": title, "publishedAt": born}, "statistics": {"viewCount": str(views)}})
        return {"items": out}


@pytest.fixture
def yt(monkeypatch):
    """Demand on, with a client double; set yt.data per test."""
    svc = _Svc()
    monkeypatch.setenv("DEMAND_RANK", "1")
    monkeypatch.setattr(d, "_SEEN", {})
    monkeypatch.setattr(d, "_client", lambda: svc)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    return svc


def _tool(name):
    return {"title": name, "url": f"https://github.com/o/{name}", "kind": "tool"}


# ------------------------------------------------------------------ the score
def test_score_on_fixed_inputs():
    assert d.score_of([]) == (0, 0, 0.0)
    r, f, s = d.score_of([(1000, 10), (100, 100), (0, 0)])       # 100, 1 and 0 views a day
    assert (r, f) == (3, 2) and s == pytest.approx(math.log10(2) / 1.4)


def test_measure_counts_only_titles_that_name_the_topic(yt):
    yt.data = {"gpu unlock": [("GPU-Unlock on Linux", 4000, 40), ("Best GPUs of 2026", 9_000_000, 40)]}
    m = d.measure("gpu unlock")
    assert (m["R"], m["F"]) == (1, 0) and m["score"] == pytest.approx(math.log10(101), rel=1e-3)
    assert yt.calls[0][1] == {"part": "snippet", "type": "video", "q": "gpu unlock", "maxResults": 10}


def test_a_name_without_latin_letters_is_not_measured(yt):
    assert d.measure("大模型") is None and yt.calls == []


def test_autocomplete_is_added_only_with_its_own_switch(yt, monkeypatch):
    yt.data = {"kit": [("kit", 90, 10)]}
    monkeypatch.setattr(d, "_suggestions", lambda p: pytest.fail("autocomplete with its flag off"))
    base = d.measure("kit")["score"]
    monkeypatch.setattr(d, "_SEEN", {})
    monkeypatch.setenv("DEMAND_AUTOCOMPLETE", "1")
    monkeypatch.setattr(d, "_suggestions", lambda p: 7)
    assert d.measure("kit")["score"] == pytest.approx(base + 0.7, abs=1e-3)


def test_no_request_carries_a_token_in_its_url(yt, monkeypatch):
    import requests
    asked = []

    class R:
        status_code = 200

        def json(self):
            return ["kit", ["kit demo", "other"]]
    monkeypatch.setenv("GH_TOKEN", "secret-1")
    monkeypatch.setattr(requests, "get", lambda url, params=None, **k: asked.append((url, params, k)) or R())
    monkeypatch.setenv("DEMAND_AUTOCOMPLETE", "1")
    yt.data = {"kit": [("kit", 90, 10)]}
    assert d.measure("kit")
    assert asked and not any(w in str(asked + yt.calls).lower() for w in ("secret-1", "token", "key="))


# ------------------------------------------------------------------ the order
def test_order_is_stable_and_highest_first(yt):
    yt.data = {"b": [("b", 500, 50)], "d": [("d", 5000, 50)]}
    assert d.order(["a", "b", "c", "d", "e"]) == [3, 1, 0, 2, 4]


def test_all_failures_keep_the_order_and_never_raise(yt, monkeypatch, capsys):
    yt.fail = True
    assert d.order(["a", "b", "c"]) == [0, 1, 2]
    monkeypatch.setattr(d, "_SEEN", {})
    monkeypatch.setattr(d, "_client", lambda: 1 / 0)              # no token
    tools = [_tool("x"), _tool("y")]
    assert d.sort_tools(tools, set()) == tools
    assert "quotaExceeded" not in capsys.readouterr().out         # the type is logged, not the text


def test_at_most_eight_searches_in_a_run(yt):
    d.order([f"name{c}" for c in "abcdefghijkl"])
    d.order(["other"])
    d.order(["namea"])
    assert sum(k == "search" for k, _ in yt.calls) == 8


def test_follow_ups_stay_first(yt):
    yt.data = {"hot": [("hot", 90000, 50)]}
    tools = [_tool("queue"), _tool("cold"), _tool("hot")]
    got = d.sort_tools(tools, {"https://github.com/o/queue"})
    assert [t["title"] for t in got] == ["queue", "hot", "cold"]
    assert "queue" not in [k.get("q") for _, k in yt.calls]


# ------------------------------------------------------------------ the pipeline
def _lane(monkeypatch):
    tried = []
    monkeypatch.setattr(ap.memory, "followup_items", lambda: [_tool("follow")])
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    monkeypatch.setattr(ap, "mark_failed", lambda t: None)
    monkeypatch.setattr(ap, "script_tool", lambda c: tried.append(c["title"]) or None)
    monkeypatch.setattr(ap, "pick_evergreen_topic", lambda r: None)
    monkeypatch.setattr(ap, "script_news", lambda *a, **k: None)
    ap.build_script("tool", [_tool("cold"), _tool("mild"), _tool("tepid"), _tool("hot")])
    return tried


def test_tool_lane_with_the_switch_on(yt, monkeypatch):
    yt.data = {"hot": [("hot", 90000, 50)]}
    assert _lane(monkeypatch) == ["follow", "hot", "cold"]


def test_tool_lane_with_the_switch_off_is_unchanged(yt, monkeypatch):
    monkeypatch.setenv("DEMAND_RANK", "0")
    assert _lane(monkeypatch) == ["follow", "cold", "mild"] and yt.calls == []


def _evergreen(monkeypatch, *topics):
    prompts = []
    monkeypatch.setattr(ap, "_read_json", lambda p, default: default)
    monkeypatch.setattr(ap.learn, "read_runs", lambda *a: [])
    monkeypatch.setattr(ap.llm, "generate_json", lambda p, **k: prompts.append(p) or {"topics": list(topics)})
    return ap.pick_evergreen_topic([]), prompts[0]


_T = ({"title_idea": "How Do Vector Databases Work", "search_phrase": "vector database"},
      {"title_idea": "Why Quantization Shrinks Models", "search_phrase": "quantization"})


def test_evergreen_takes_the_highest_demand(yt, monkeypatch):
    yt.data = {"quantization": [("Quantization explained", 90000, 50)]}
    topic, prompt = _evergreen(monkeypatch, *_T)
    assert topic is _T[1] and "search_phrase" in prompt


def test_evergreen_without_data_keeps_the_model_order(yt, monkeypatch):
    yt.fail = True
    assert _evergreen(monkeypatch, *_T)[0] is _T[0]


def test_evergreen_with_the_switch_off_is_unchanged(yt, monkeypatch):
    monkeypatch.setenv("DEMAND_RANK", "0")
    topic, prompt = _evergreen(monkeypatch, *_T)
    assert topic is _T[0] and "search_phrase" not in prompt and yt.calls == []


def test_demand_rank_ships_on_and_autocomplete_stays_off():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    assert cfg["demand_rank"] is True and cfg["demand_autocomplete"] is False


def test_no_token_file_or_quota_error_falls_back_to_the_old_order(monkeypatch):
    """The REAL client path: no youtube_token.pickle (fresh checkout, fork) and then a quota
    error from search.list. Both must give back the input order, never raise."""
    from factverse import analytics
    monkeypatch.setenv("DEMAND_RANK", "1")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    tools = [_tool("a"), _tool("b"), _tool("c")]
    monkeypatch.setattr(d, "_SEEN", {})
    monkeypatch.setattr(d, "_CLIENT", [])
    monkeypatch.setattr(d.fv, "BASE", ROOT / "no-such-dir")      # _creds: token file missing
    with pytest.raises(RuntimeError):
        analytics._creds()
    assert d.sort_tools(tools, set()) == tools
    monkeypatch.setattr(d, "_SEEN", {})
    monkeypatch.setattr(d, "_client", lambda: _Svc(fail=True))   # quotaExceeded
    assert d.sort_tools(tools, set()) == tools
    assert d.best_topic([{"search_phrase": "x"}, {"search_phrase": "y"}])["search_phrase"] == "x"
