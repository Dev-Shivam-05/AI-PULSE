"""A1-1206b: fan-funding link blocks (factverse/support.py), S12 demand ranking and S13
packaging candidates (factverse/demand.py), the Monday report (scripts/monday_report.py)."""
import importlib.util
import json
from pathlib import Path

from factverse import ai_pipeline as ap
from factverse import demand
from factverse import support

BASE = Path(__file__).resolve().parent.parent
URL = "https://buymeacoffee.com/example"


def _a1b_support(monkeypatch, url=URL, text=""):
    monkeypatch.setenv("SUPPORT_URL", url)
    monkeypatch.setenv("SUPPORT_TEXT", text)


def _a1b_vid(n: int) -> str:
    return f"vid{n:08d}"          # 11 characters: learn.video_id only matches real-length ids


# ------------------------------------------------------------------ support
def test_a1b_support_is_off_until_a_real_https_link_exists(monkeypatch):
    # A1c: the owner's Ko-fi page went live on 6 Dec; the line is on from the next upload
    assert (json.loads((BASE / "config.json").read_text(encoding="utf-8"))["support_url"]
            == "https://ko-fi.com/tooldojo")
    for bad in ("", "http://buymeacoffee.com/x", "javascript:alert(1)", "https://a b"):
        _a1b_support(monkeypatch, bad)
        assert support.support_line() == ""
        assert support.add_to_description("Body", 4900) == "Body"
        assert support.add_to_comment("Hi") == "Hi"


def test_a1b_support_line_is_last_once_and_replaced_when_the_url_changes(monkeypatch):
    _a1b_support(monkeypatch)
    d1 = support.add_to_description("Hook\n\nBody\n\n#AI #Tools")
    assert d1.endswith(f"☕ Support the free guides and GPU tests: {URL}")
    assert support.add_to_description(d1) == d1                    # idempotent
    _a1b_support(monkeypatch, "https://ko-fi.com/other")
    d2 = support.add_to_description(d1)
    assert d2.count("☕ Support") == 1 and d2.endswith("https://ko-fi.com/other")
    _a1b_support(monkeypatch, URL, "  my   tests\nand more " + "x" * 200)
    assert len(support.support_line()) < 140                       # one short line


def test_a1b_support_line_never_cuts_the_description(monkeypatch):
    _a1b_support(monkeypatch)
    full = "é" * 2440                                               # 4880 bytes
    assert support.add_to_description(full, 4900) == full


def test_a1b_support_never_raises(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("config exploded")
    monkeypatch.setattr(support.fv, "setting", boom)
    assert support.add_to_description("Body") == "Body"
    assert support.add_to_comment("Hi") == "Hi"


def test_a1b_pinned_comment_gets_the_line_only_when_set(monkeypatch):
    news = {"format": "news", "title": "T"}
    tool = {"format": "tool", "title": "T", "deliverable": {"text": "pip install x"}}
    _a1b_support(monkeypatch, "")
    before_news, before_tool = ap.pinned_comment(news), ap.pinned_comment(tool)
    assert "☕" not in before_news + before_tool
    _a1b_support(monkeypatch)
    assert ap.pinned_comment(news) == f"{before_news}\n\n☕ Support the free guides and GPU tests: {URL}"
    assert ap.pinned_comment(tool).startswith(before_tool) and ap.pinned_comment(tool).endswith(URL)


def test_a1b_run_adds_the_line_before_the_upload_not_after():
    src = (BASE / "factverse" / "ai_pipeline.py").read_text(encoding="utf-8")
    i_line = src.index('script["description"] = support.add_to_description(script["description"])')
    i_up = src.index("yt_url = eng.yt_upload(video, script[\"title\"], script[\"description\"]")
    assert 0 < i_up - i_line < 400, "the line must be added just before the long-form upload"


# ------------------------------------------------------------------ S12
TERMS = [("gpu unlock", 537), ("gpu unlock github", 148), ("nv uefi unlocker", 35),
         ("claude black hole", 2), ("debloat macos", 16)]


def test_a1b_demand_needs_every_word_of_a_search_phrase():
    def sc(t):
        return demand.score({"title": t, "url": f"https://github.com/{t}"}, TERMS)
    assert sc("Zagitta/gpu-unlock") == 537 + 148
    assert sc("physicsdolphin/nv-uefi-unlocker") == 35
    # the two false matches the one-shared-word rule made on real shadow-queue candidates
    assert sc("alesha-pro/llm.asm: bare-metal UEFI LLM") == 0
    assert sc("heydamir/unslop: A Claude skill") == 0


def test_a1b_term_views_sums_over_videos_and_survives_junk():
    snap = {"videos": {_a1b_vid(1): [["GPU  Unlock", 5], ["x", "bad"], "junk"],
                       _a1b_vid(2): [["gpu unlock", 3]], _a1b_vid(3): "junk"}}
    assert demand.term_views(snap) == [("gpu unlock", 8)]
    assert demand.term_views(None) == [] and demand.term_views({"videos": 3}) == []


def test_a1b_rank_moves_demand_first_and_keeps_feed_order_in_a_tie():
    a = {"kind": "tool", "title": "a/one"}
    b = {"kind": "tool", "title": "b/two"}
    c = {"kind": "tool", "title": "c/gpu-unlock"}
    d = {"kind": "news", "title": "d/three"}
    assert demand.rank([a, b, c, d], TERMS) == [c, a, b, d]
    assert demand.rank([a, b], []) == [a, b]


def test_a1b_rank_tools_seam_is_off_by_default_and_fail_soft(monkeypatch, tmp_path, capsys):
    ana = tmp_path / "a.jsonl"
    ana.write_text(json.dumps({"search_terms": {"videos": {_a1b_vid(1): [["gpu unlock", 9]]}}})
                   + "\n", encoding="utf-8")
    a, c = {"kind": "tool", "title": "a/one"}, {"kind": "tool", "title": "c/gpu-unlock"}
    assert demand.rank_tools([a, c], ana) == [a, c]                 # conftest: off
    monkeypatch.setenv("DEMAND_RANK", "1")
    assert demand.rank_tools([a, c], ana) == [c, a]
    assert "demand rank" in capsys.readouterr().out

    def boom(*a, **k):
        raise RuntimeError("bad snapshot")
    monkeypatch.setattr(demand, "term_views", boom)
    assert demand.rank_tools([a, c], ana) == [a, c]
    assert "demand rank skipped" in capsys.readouterr().out


def test_a1b_build_script_tries_the_ranked_feed_after_queue_and_followups(monkeypatch):
    monkeypatch.setattr(ap.memory, "followup_items", lambda: [])
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    monkeypatch.setattr(ap.demand, "rank_tools", lambda cands: list(reversed(cands)))
    tried = []
    monkeypatch.setattr(ap, "script_tool",
                        lambda c: tried.append(c["title"]) or {"format": "tool", "title": "T"})
    ranked = [{"kind": "tool", "title": "a/one", "url": "https://github.com/a/one"},
              {"kind": "tool", "title": "b/two", "url": "https://github.com/b/two"}]
    ap.build_script("tool", ranked)
    assert tried == ["b/two"], "the seam's order is the order the lane tries"


# ------------------------------------------------------------------ S13
def _a1b_rows():
    return [{"status": "PUBLISHED", "format": "tool", "title": "Double Your AI Speed: gpu-unlock",
             "title_alt": "gpu-unlock on RTX", "thumb_text": "2X",
             "youtube_url": f"https://youtube.com/watch?v={_a1b_vid(1)}"},
            {"status": "PUBLISHED", "format": "tool", "title": "gpu-unlock: RTX on Linux?",
             "youtube_url": f"https://youtube.com/watch?v={_a1b_vid(2)}"},
            {"status": "HELD", "title": "x", "youtube_url": f"https://youtube.com/watch?v={_a1b_vid(3)}"}]


def test_a1b_packaging_ranks_by_search_views_and_flags_a_missing_query():
    snaps = [{"search_terms": {"start": "2026-11-07", "end": "2026-12-04", "videos": {
        _a1b_vid(1): [["gpu unlock", 50], ["gpu unlock github", 10]],
        _a1b_vid(2): [["nvidia linux", 2], ["free gpu", 1]],
        _a1b_vid(3): [["held", 99]]}}}]
    out = demand.packaging_candidates(_a1b_rows(), snaps)
    assert out["ctr_available"] is False and out["window"] == ["2026-11-07", "2026-12-04"]
    v = out["videos"]
    assert [x["video"] for x in v] == [_a1b_vid(1), _a1b_vid(2)]   # HELD row excluded
    assert v[0]["search_views_28d"] == 60 and v[0]["title_misses_query"] is False
    assert v[0]["title_alt"] == "gpu-unlock on RTX"
    assert v[1]["title_misses_query"] is True                      # "nvidia" not in the title


def test_a1b_packaging_reads_ctr_when_reach_rows_exist():
    heads = ["date", "video_id", "video_thumbnail_impressions", "video_thumbnail_impressions_ctr"]
    snaps = [{"reach_headers": heads, "reach_rows": [["2026-12-01", _a1b_vid(1), 100, 0.02]]},
             {"reach_headers": heads, "reach_rows": [["2026-12-01", _a1b_vid(1), 100, 0.04],
                                                     ["2026-12-02", _a1b_vid(1), 300, 0.08]]},
             {"search_terms": {"videos": {_a1b_vid(1): [["gpu unlock", 5]]}}}]
    v = demand.packaging_candidates(_a1b_rows(), snaps)
    assert v["ctr_available"] is True
    assert v["videos"][0]["impressions"] == 400                     # newest copy of 12-01 wins
    assert abs(v["videos"][0]["ctr"] - (100 * 0.04 + 300 * 0.08) / 400) < 1e-9


# ------------------------------------------------------------------ Monday report
def _a1b_report_module():
    spec = importlib.util.spec_from_file_location("monday_report", BASE / "scripts" / "monday_report.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _a1b_snap():
    days = [[f"2026-11-{d:02d}", 100, 600, 30, 10.0, 1 if d % 2 else 0, 0, 0] for d in range(7, 31)]
    return {"collected": "2026-12-05T22:03:26",
            "channel_headers": ["day", "views", "estimatedMinutesWatched", "averageViewDuration",
                                "averageViewPercentage", "subscribersGained", "likes", "comments"],
            "channel_days": days,
            "north_star": {"start": "2026-11-07", "end": "2026-12-04", "by_type": {
                "videoOnDemand": {"minutes": 2400}, "liveStream": {"minutes": 1200},
                "shorts": {"minutes": 120}}},
            "age_bands": {_a1b_vid(1): {"published": "2026-11-20",
                                        "perf": {"7d": {"views": 80, "minutes": 120, "complete": True}}},
                          _a1b_vid(2): {"published": "2026-12-03",
                                        "perf": {"7d": {"views": 5, "minutes": 3, "complete": False}}},
                          _a1b_vid(3): {"published": "2026-09-01",
                                        "perf": {"7d": {"views": 999, "minutes": 999, "complete": True}}}},
            "search_terms": {"start": "2026-11-07", "end": "2026-12-04",
                             "videos": {_a1b_vid(1): [["gpu unlock", 40]]}}}


def _a1b_ledger():
    def row(n, fmt, day):
        return {"status": "PUBLISHED", "format": fmt, "title": f"T{n}",
                "publish_at": f"2026-12-{day:02d}T16:45:00Z",
                "youtube_url": f"https://youtube.com/watch?v={_a1b_vid(n)}"}
    return [row(1, "tool", 1), row(2, "news", 4), row(3, "evergreen", 5),
            {"status": "HELD", "format": "tool", "publish_at": "2026-12-05T16:45:00Z"}]


def test_a1b_report_numbers_come_from_the_snapshot():
    mr = _a1b_report_module()
    ch = mr.channel_numbers(_a1b_snap())
    assert ch["qual_h_28d"] == 60 and ch["qual_h_week"] == 15 and ch["live_h_28d"] == 20
    assert ch["subs_7d"] == 3                        # days 24-30: odd days 25, 27, 29
    assert abs(ch["subs_per_1000_views"] - 12 / 2400 * 1000) < 1e-9
    today = mr._dt.date(2026, 12, 6)
    nv = mr.new_video_table([_a1b_snap()], _a1b_ledger(), today)
    assert nv["by_format"] == {"tool": {"n": 1, "median_h": 2.0, "median_views": 80}}
    assert nv["pending"] == 1                        # vid 2 still in its first week; vid 3 too old
    assert mr.lane_mix(_a1b_ledger(), today) == {"tool": 1, "news": 1, "evergreen": 1}


def test_a1b_readiness_is_capped_and_reaches_100_when_both_rates_do():
    mr = _a1b_report_module()
    d = mr._dt.date(2026, 12, 6)
    low, _ = mr.readiness(25, 114, 0, 0, d)
    assert abs(low - 100 * 114 / 3000) < 1e-9      # the hours side is the binding one
    full, day = mr.readiness(25, 114, 10, 20, d)
    assert full == 100 and day < mr.READINESS_END


def test_a1b_report_builds_and_says_what_is_not_collected(tmp_path):
    mr = _a1b_report_module()
    ana, runs = tmp_path / "a.jsonl", tmp_path / "r.jsonl"
    ana.write_text(json.dumps(_a1b_snap()) + "\n", encoding="utf-8")
    runs.write_text("\n".join(json.dumps(r) for r in _a1b_ledger()) + "\n", encoding="utf-8")
    assert mr.main(["--jsonl", str(ana), "--runs", str(runs), "--out", str(tmp_path / "rep"),
                    "--today", "2026-12-06"]) == 0
    md = (tmp_path / "rep" / "monday-2026-12-06.md").read_text(encoding="utf-8")
    assert "| Qualified hours / week" in md and "| 15.0 | 20 |" in md
    assert "Returning viewers: not collected" in md and "CTR: **not available**" in md
    assert "| gpu unlock | 40 |" in md
    html_text = (tmp_path / "rep" / "monday-2026-12-06.html").read_text(encoding="utf-8")
    assert html_text.startswith("<!doctype html>") and "&lt;" not in md


def test_a1b_report_registration_is_below_normal_and_weekly():
    ps = (BASE / "scripts" / "monday_report.ps1").read_text(encoding="utf-8")
    assert "BelowNormal" in ps and "-Weekly" in ps and "-Priority 7" in ps
    assert "monday_report.py" in ps
