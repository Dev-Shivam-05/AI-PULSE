"""F3 of docs/spec/KESTREL-MERGE-1223.md: outlier scout over public feeds. No network here."""
import datetime as dt
import importlib.util
import json
from pathlib import Path

import pytest

from factverse import ai_pipeline as ap
from factverse import outliers as o

ROOT = Path(__file__).resolve().parent.parent
NOW = dt.datetime(2026, 12, 21, 12, 0, tzinfo=dt.timezone.utc)
CH = "UC" + "a" * 22
CH2 = "UC" + "b" * 22


def _entry(n, views, age, likes=None, short=False, desc=""):
    pub = (NOW - dt.timedelta(days=age)).isoformat()
    path = "shorts/" if short else "watch?v="
    likes = views // 20 if likes is None else likes
    return (f"<entry><yt:videoId>vid{n:08d}</yt:videoId><title>Video {n}</title>"
            f'<link rel="alternate" href="https://www.youtube.com/{path}vid{n:08d}"/>'
            f"<published>{pub}</published><media:group><media:description>{desc}</media:description>"
            f'<media:community><media:starRating count="{likes}" average="5.00" min="1" max="5"/>'
            f'<media:statistics views="{views}"/></media:community></media:group></entry>')


def _feed(*entries):
    return ('<?xml version="1.0" encoding="UTF-8"?><feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
            'xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom">'
            f"<title>Chan</title>{''.join(entries)}</feed>")


def _usual(k=5, views=100, start=100, **kw):
    return [_entry(start + i, views, 5 + i, **kw) for i in range(k)]


def _find(*entries):
    return o.find_outliers(o.parse_feed(_feed(*entries)), NOW)


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(o, "_DONE", {})
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def test_multiple_is_views_over_the_median_of_the_others():
    got = _find(_entry(1, 400, 2), *_usual())
    assert len(got) == 1 and got[0]["multiple"] == 4.0 and got[0]["peers"] == 5 and got[0]["usual"] == 100


def test_edges_multiple_and_age():
    assert _find(_entry(1, 300, 14), *_usual())
    assert not _find(_entry(1, 299, 2), *_usual())
    assert not _find(_entry(1, 900, 15), *_usual())


def test_tiny_channels_are_measured_against_the_floor():
    assert not _find(_entry(1, 149, 2), *_usual(views=3))
    assert _find(_entry(1, 150, 2), *_usual(views=3))[0]["usual"] == 50


def test_fewer_than_five_mature_peers_is_no_verdict():
    assert not _find(_entry(1, 9000, 2), *_usual(4))
    assert not _find(_entry(1, 9000, 2), *_usual(4), _entry(2, 100, 1))     # the fifth is one day old


def test_shorts_and_long_have_separate_baselines():
    shorts = _usual(5, views=5000, start=200, short=True)
    got = _find(_entry(1, 400, 2), _entry(2, 6000, 2, short=True), *_usual(), *shorts)
    assert [(v["id"], v["short"]) for v in got] == [("vid00000001", False)]


def test_boost_flag_needs_a_low_like_ratio():
    assert _find(_entry(1, 1000, 2, likes=12), *_usual())[0]["boosted"] is True       # 1.2% against 5%
    assert _find(_entry(1, 1000, 2, likes=13), *_usual())[0]["boosted"] is False


def test_boosted_outliers_are_listed_last_and_never_become_candidates(monkeypatch):
    link = "https://github.com/acme/{}"
    xml = _feed(_entry(1, 9000, 2, likes=1, desc=link.format("paid")),
                _entry(2, 400, 2, desc=link.format("real")), *_usual())
    res = o.scan([CH], NOW, fetch=lambda c, d: xml, sleep=lambda s: None)
    assert [v["id"] for v in res["outliers"]] == ["vid00000002", "vid00000001"]
    _stub_filters(monkeypatch)
    assert [c["url"] for c in o.candidates(res["outliers"])] == [link.format("real")]


# ------------------------------------------------------------------ links
def test_link_extraction():
    text = ("Repo: https://github.com/acme/kit. (github.com/acme/two) https://github.com/acme/three.git, "
            "https://github.com/acme/kit/tree/main/docs https://huggingface.co/org/model-1! "
            "https://huggingface.co/org/model-1?library=x")
    assert o.repo_links(text) == [
        "https://github.com/acme/kit", "https://github.com/acme/two", "https://github.com/acme/three",
        "https://huggingface.co/org/model-1"]


def test_non_repo_paths_are_rejected():
    text = ("https://github.com/topics/llm https://github.com/sponsors/acme https://github.com/acme "
            "https://gist.github.com/acme/123 https://huggingface.co/spaces/org/demo "
            "https://huggingface.co/datasets/org/data https://huggingface.co/papers/2401.1 "
            "https://notgithub.com.evil.test/a/b")
    assert o.repo_links(text) == []


def test_a_standing_link_of_the_channel_is_not_a_find():
    mine = "https://github.com/me/tutorials"
    got = _find(_entry(1, 400, 2, desc=f"{mine} https://github.com/acme/kit"), *_usual(desc=mine))
    assert got[0]["links"] == ["https://github.com/acme/kit"]


# ------------------------------------------------------------------ the loop
def test_one_broken_feed_does_not_stop_the_loop():
    good = _feed(_entry(1, 400, 2), *_usual())
    res = o.scan([CH, CH2], NOW, fetch=lambda c, d: "<not xml" if c == CH else good, sleep=lambda s: None)
    assert res["read"] == 1 and res["failed"] == 1 and len(res["outliers"]) == 1


def test_a_refusal_stops_the_loop():
    calls = []

    def fetch(c, d):
        calls.append(c)
        raise o.Blocked("HTTP 429")
    res = o.scan([CH, CH2], NOW, fetch=fetch, sleep=lambda s: None)
    assert calls == [CH] and "refused" in res["stopped"]


@pytest.mark.parametrize("status,url,blocked", [
    (403, o.FEED, True), (429, o.FEED, True), (200, "https://accounts.google.com/signin", True), (404, o.FEED, False)])
def test_fetch_tells_a_refusal_from_a_missing_channel(monkeypatch, status, url, blocked):
    import requests

    class R:
        status_code = status

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    R.url = url
    monkeypatch.setattr(requests, "get", lambda *a, **k: R())
    if blocked:
        with pytest.raises(o.Blocked):
            o.fetch_feed(CH, 1e18)
    else:
        assert o.fetch_feed(CH, 1e18) == ""


def test_the_time_box_stops_the_loop(monkeypatch):
    clock = iter([0.0, 1.0, 1.0, 91.0, 92.0])
    monkeypatch.setattr(o.time, "monotonic", lambda: next(clock))
    res = o.scan([CH, CH2], NOW, fetch=lambda c, d: _feed(), sleep=lambda s: None)
    assert res["read"] == 1 and "time box" in res["stopped"]


def test_own_channels_are_skipped_and_match_the_kpi_script():
    spec = importlib.util.spec_from_file_location("kpi_views", ROOT / "scripts" / "kpi_views.py")
    kpi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kpi)
    assert set(o.OWN_CHANNELS) == {cid for _, cid in kpi.CHANNELS}
    res = o.scan(list(o.OWN_CHANNELS), NOW, fetch=lambda c, d: pytest.fail("own channel read"))
    assert res["read"] == 0


def test_configured_channels_are_valid_and_documented():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    rows = cfg["outlier_channels"]
    assert 12 <= len(rows) <= 20 and all(r["source"] and r["date"] for r in rows)
    assert len(set(o.configured_channels())) == len(rows)
    assert cfg["outlier_api_search"] is False


# ------------------------------------------------------------------ candidates and run()
def _stub_filters(monkeypatch, desc="open source ai agent"):
    from factverse.intelligence import signal_engine, sources
    monkeypatch.setattr(signal_engine, "_used_topics", lambda: set())
    monkeypatch.setattr(signal_engine, "_used_urls", lambda: {"https://github.com/acme/covered"})
    monkeypatch.setattr(sources, "github_repo", lambda n: None if n == "acme/gone" else {
        "name": n, "url": f"https://github.com/{n}", "description": desc, "published": "2026-12-01T00:00:00Z"})


def _out(multiple, *links):
    return {"boosted": False, "multiple": multiple, "links": list(links), "title": "Their secret title"}


def test_candidates_use_the_repository_text_and_every_filter(monkeypatch):
    _stub_filters(monkeypatch)
    got = o.candidates([_out(6, "https://github.com/acme/kit", "https://github.com/acme/covered"),
                        _out(4, "https://github.com/ACME/kit", "https://github.com/acme/gone",
                             "https://huggingface.co/org/model")])
    assert [c["title"] for c in got] == ["acme/kit: open source ai agent", "org/model"]
    assert all(c["kind"] == "tool" and c["source"] == "outlier/youtube" for c in got)
    assert "secret" not in str(got)


def test_a_repo_that_is_off_niche_is_dropped(monkeypatch):
    _stub_filters(monkeypatch, desc="bread journal")
    assert o.candidates([_out(6, "https://github.com/bob/loaf")]) == []


def test_flag_off_makes_no_network_call(monkeypatch):
    monkeypatch.setattr(o, "scan", lambda *a, **k: pytest.fail("scan ran with the flag off"))
    assert o.tool_items() == []


def test_the_search_stays_off_unless_its_own_switch_is_on(monkeypatch):
    monkeypatch.setenv("OUTLIER_SCOUT", "1")
    monkeypatch.setattr(o, "configured_channels", lambda: [CH])
    monkeypatch.setattr(o, "search_channels", lambda q: pytest.fail("API search with its flag off"))
    monkeypatch.setattr(o, "scan", lambda ids: {"read": 1, "failed": 0, "outliers": [], "stopped": ""})
    assert o.tool_items() == []


def test_one_scan_per_process_and_a_failure_is_swallowed(monkeypatch):
    monkeypatch.setenv("OUTLIER_SCOUT", "1")
    monkeypatch.setattr(o, "configured_channels", lambda: [CH])
    calls = []
    monkeypatch.setattr(o, "scan", lambda ids, deadline: calls.append(ids) or 1 / 0)
    assert o.tool_items() == [] and o.tool_items() == [] and len(calls) == 1


def test_search_counts_channels_with_one_call_per_query():
    asked = []

    class Svc:
        def search(self):
            return self

        def list(self, **k):
            asked.append(k)
            return self

        def execute(self):
            return {"items": [{"snippet": {"channelId": CH2}}, {"snippet": {"channelId": CH}},
                              {"snippet": {"channelId": CH2}}]}
    assert o.search_channels(["a", "b"], Svc()) == [CH2, CH]
    assert [k["q"] for k in asked] == ["a", "b"] and all(k["type"] == "video" for k in asked)


def test_report_goes_to_the_step_summary_with_safe_cells(monkeypatch, tmp_path):
    f = tmp_path / "sum.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(f))
    v = _find(_entry(1, 400, 2), *_usual())[0]
    v["title"] = "a | b\n::error::x"
    text = o.report({"read": 1, "failed": 0, "outliers": [v], "stopped": ""})
    o.step_summary(text)
    row = f.read_text(encoding="utf-8").strip().splitlines()[-1]
    assert row.startswith("| 4.0x | 400 | 100 (5) | 2 d | long |") and row.count("|") == 10


def test_run_puts_outliers_before_the_wider_pool(monkeypatch):
    seen = {}
    monkeypatch.setenv("OUTLIER_SCOUT", "1")
    monkeypatch.setenv("TOOL_SUPPLY_WIDE", "1")
    tool = lambda n: {"title": n, "url": f"https://github.com/{n}", "kind": "tool"}  # noqa: E731
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    monkeypatch.setattr(ap.signal_engine, "rank", lambda limit=20: [tool("a/ranked")])
    monkeypatch.setattr(ap.outliers, "tool_items", lambda: [tool("b/outlier"), tool("a/ranked")])
    monkeypatch.setattr(ap.signal_engine, "tool_pool", lambda: [tool("c/pool"), tool("b/outlier")])
    monkeypatch.setattr(ap, "decide_format", lambda f, r: seen.update(r=r) or ("tool", None))
    monkeypatch.setattr(ap, "build_script", lambda f, r, v: None)
    monkeypatch.setattr(ap, "record_run", lambda **k: None)
    monkeypatch.setattr(ap, "LAST_RANKED", [])
    ap.run(publish=False)
    assert [c["title"] for c in seen["r"]] == ["a/ranked", "b/outlier", "c/pool"]
