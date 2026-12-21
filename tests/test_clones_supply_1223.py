"""Order 1223-YTCLONES: the clones' demand check, topic memory and their switch. No network, no model."""
import datetime as dt
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from factverse import clone_memory as cm
from factverse import clone_topics as ct
from factverse import config as fv

ROOT = Path(__file__).resolve().parents[1]
CLONES = ("cl-history", "cl-space", "cl-world")
TODAY = dt.date(2026, 12, 21)


def _channel(cid):
    return json.loads((ROOT / "channels" / f"{cid}.json").read_text(encoding="utf-8"))


@pytest.fixture
def clone(monkeypatch, tmp_path):
    """This process as cl-history with the switch on, its state in a temp folder."""
    monkeypatch.setattr(fv, "CHANNEL_ID", "cl-history")
    monkeypatch.setattr(fv, "STATE", tmp_path)
    monkeypatch.setenv("TOPIC_SUPPLY", "1")
    monkeypatch.setitem(fv.CONFIG, "made_topics", [])
    return tmp_path


class _Reply:
    def __init__(self, body=None, status=200):
        self.body, self.status_code = body, status

    def json(self):
        if isinstance(self.body, Exception):
            raise self.body
        return self.body


def _wiki(monkeypatch, views, redirects=(), calls=None, pages=None, along=()):
    """A Wikimedia with these articles: title -> daily views (a number, a list or a _Reply). The counts of
    `along` come with the title lookup."""
    import requests

    def get(url, params=None, headers=None, timeout=None):
        if calls is not None:
            calls.append({"url": url, "headers": headers, "timeout": timeout})
        if url == ct.WIKI_API:
            if pages is not None:
                return pages
            step = dict(redirects)
            names = [step.get(n, n) for n in params["titles"].split("|")]
            return _Reply({"query": {
                "redirects": [{"from": a, "to": b} for a, b in redirects],
                "pages": {str(i): ({"title": n, **({"pageviews": {"d1": views[n], "d2": None}} if n in along else {})}
                                   if n in views else {"title": n, "missing": ""})
                          for i, n in enumerate(names)}}})
        name = url[len(ct.PAGEVIEWS):].split("/")[0].replace("_", " ")
        v = views[name]
        if isinstance(v, _Reply):
            return v
        return _Reply({"items": [{"views": x} for x in (v if isinstance(v, list) else [v] * 3)]})

    monkeypatch.setattr(requests, "get", get)


def _t(title, article=None):
    return {"title_idea": title, "wikipedia_title": article or title}


NAMES = [_t("Hanging Gardens"), _t("Colosseum"), _t("Petra")]


# ------------------------------------------------------------------ the score
def test_most_read_first_with_the_stated_score(clone, monkeypatch):
    _wiki(monkeypatch, {"Hanging Gardens": 99, "Colosseum": 9999, "Petra": 999})
    out = ct.order(NAMES, [])
    assert [t["title_idea"] for t in out] == ["Colosseum", "Petra", "Hanging Gardens"]
    assert out[0]["_demand"] == {"article": "Colosseum", "readers": 9999.0, "score": pytest.approx(4.0)}


def test_one_day_in_the_news_is_not_demand(clone, monkeypatch):
    _wiki(monkeypatch, {"Hanging Gardens": [10, 10, 90000], "Colosseum": 500, "Petra": 20})
    assert ct.order(NAMES, [])[0]["title_idea"] == "Colosseum"


def test_a_redirect_is_counted_at_its_target(clone, monkeypatch):
    calls = []
    _wiki(monkeypatch, {"Petra": 700}, redirects=[("Rose City", "Petra")], calls=calls)
    out = ct.order([_t("The Rose City", "Rose City")], [])
    assert out[0]["_demand"]["article"] == "Petra"
    assert calls[-1]["url"].startswith(ct.PAGEVIEWS + "Petra/daily/")


def test_one_request_when_the_counts_come_along(clone, monkeypatch):
    calls = []
    views = {"Hanging Gardens": 99, "Colosseum": 9999, "Petra": 999}
    _wiki(monkeypatch, views, calls=calls, along=views)
    assert [t["_demand"]["readers"] for t in ct.order(NAMES, [])] == [9999, 999, 99] and len(calls) == 1


def test_only_the_gaps_are_asked_one_by_one(clone, monkeypatch):
    calls = []
    _wiki(monkeypatch, {"Hanging Gardens": 99, "Colosseum": 9999, "Petra": 999}, calls=calls, along=["Colosseum"])
    assert ct.order(NAMES, [])[1]["title_idea"] == "Petra" and len(calls) == 3


def test_the_first_refusal_ends_the_asking(clone, monkeypatch):
    calls = []
    _wiki(monkeypatch, {"Hanging Gardens": _Reply(status=429), "Colosseum": 1, "Petra": 1}, calls=calls)
    ct.order(NAMES, [])
    assert len(calls) == 2


def test_no_article_goes_last_but_stays(clone, monkeypatch):
    _wiki(monkeypatch, {"Petra": 5})
    out = ct.order([_t("Nowhere"), _t("Petra")], [])
    assert [t["title_idea"] for t in out] == ["Petra", "Nowhere"] and out[1]["_demand"] is None


def test_an_article_without_counts_scores_zero(clone, monkeypatch):
    _wiki(monkeypatch, {"Petra": _Reply(status=404), "Colosseum": 3})
    out = ct.order([_t("Petra"), _t("Colosseum")], [])
    assert [t["_demand"]["score"] for t in out] == [pytest.approx(math.log10(4)), 0.0]


def test_the_window_is_30_counted_days(monkeypatch):
    seen = []
    _wiki(monkeypatch, {"Petra": 5}, calls=seen)
    ct.readers("Petra", time.monotonic() + 5, today=TODAY)
    assert seen[0]["url"].endswith("/daily/20261120/20261219")


def test_the_user_agent_names_nobody(clone, monkeypatch):
    calls = []
    _wiki(monkeypatch, {"Petra": 5}, calls=calls)
    ct.order([_t("Petra")], [])
    assert len(calls) == 2
    for c in calls:
        ua = c["headers"]["User-Agent"].lower()
        assert "@" not in ua and "http" not in ua
        for word in ("pulse", "tooldojo", "chronicle", "starward", "mechanisms", "aaziko", "shivam", "shovam"):
            assert word not in ua


# ------------------------------------------------------------------ source down, slow, empty
@pytest.mark.parametrize("reply", [
    _Reply(status=403), _Reply(status=429), _Reply(status=500), _Reply({}), _Reply({"items": []}),
    _Reply({"items": [{"views": None}]}), _Reply([]), _Reply(ValueError("no json"))])
def test_source_down_or_empty_keeps_the_models_order(clone, monkeypatch, capsys, reply):
    _wiki(monkeypatch, {"Hanging Gardens": 1, "Colosseum": reply, "Petra": 999})
    out = ct.order(NAMES, [])
    assert [t["title_idea"] for t in out] == [t["title_idea"] for t in NAMES]
    assert capsys.readouterr().out.count("not checked") == 1


@pytest.mark.parametrize("pages", [_Reply(status=503), _Reply({}), _Reply({"query": {}}), _Reply(None)])
def test_a_broken_title_lookup_keeps_the_models_order(clone, monkeypatch, capsys, pages):
    _wiki(monkeypatch, {}, pages=pages)
    assert [t["title_idea"] for t in ct.order(NAMES, [])] == [t["title_idea"] for t in NAMES]
    assert capsys.readouterr().out.count("not checked") == 1


def test_no_connection_keeps_the_models_order(clone, monkeypatch, capsys):
    import requests

    def down(*a, **k):
        raise requests.ConnectionError("no route")
    monkeypatch.setattr(requests, "get", down)
    assert len(ct.order(NAMES, [])) == 3
    assert "ConnectionError" in capsys.readouterr().out


@pytest.mark.parametrize("slow", ["lookup", "views"])
def test_a_slow_source_is_left_after_the_limit(clone, monkeypatch, capsys, slow):
    import requests
    assert ct.LIMIT_S == 5.0
    monkeypatch.setattr(ct, "LIMIT_S", 0.3)
    _wiki(monkeypatch, {"Hanging Gardens": 1, "Colosseum": 5, "Petra": 9})
    quick = requests.get

    def drip(url, **k):                 # ignores its timeout, as a slow drip does
        if (url == ct.WIKI_API) == (slow == "lookup"):
            time.sleep(1.2)
        return quick(url, **k)
    monkeypatch.setattr(requests, "get", drip)
    t0 = time.monotonic()
    out = ct.order(NAMES, [])
    assert time.monotonic() - t0 < 1.0
    assert [t["title_idea"] for t in out] == [t["title_idea"] for t in NAMES]
    assert capsys.readouterr().out.count("over the time limit") == 1


@pytest.mark.parametrize("junk", [None, "text", {}, [], ["x", 3, None], [{}], [{"wikipedia_title": ["a"]}]])
def test_junk_from_the_model_never_raises(clone, monkeypatch, junk):
    _wiki(monkeypatch, {})
    assert isinstance(ct.order(junk, junk), list)


# ------------------------------------------------------------------ already made
def test_a_covered_article_is_left_out(clone, monkeypatch):
    _wiki(monkeypatch, {"Hanging Gardens": 1, "Colosseum": 9999, "Petra": 5})
    out = ct.order(NAMES, ["https://en.wikipedia.org/wiki/Colosseum"])
    assert [t["title_idea"] for t in out] == ["Petra", "Hanging Gardens"]


def test_a_video_made_outside_the_pipeline_is_left_out(clone, monkeypatch):
    monkeypatch.setitem(fv.CONFIG, "made_topics", [{"title": "Rome", "articles": ["Colosseum"], "video": "x"}])
    _wiki(monkeypatch, {"Hanging Gardens": 1, "Colosseum": 9999, "Petra": 5},
          redirects=[("Flavian Amphitheatre", "Colosseum")])
    out = ct.order([_t("The arena", "Flavian Amphitheatre"), _t("Petra")], [])
    assert [t["title_idea"] for t in out] == ["Petra"]


def test_a_covered_article_is_left_out_with_the_source_down_too(clone, monkeypatch):
    _wiki(monkeypatch, {}, pages=_Reply(status=503))
    out = ct.order(NAMES, ["https://en.wikipedia.org/wiki/Hanging_Gardens"])
    assert [t["title_idea"] for t in out] == ["Colosseum", "Petra"]


def test_article_key_joins_url_and_title():
    assert ct.article_key("https://en.wikipedia.org/wiki/Giant-impact_hypothesis#x") == "giant-impact hypothesis"
    assert ct.article_key("https://en.m.wikipedia.org/wiki/Caf%C3%A9") == ct.article_key(" Café ")


# ------------------------------------------------------------------ the picker
PROPOSED = [_t("Why Petra was carved into rock", "Petra"), _t("How the Colosseum was built", "Colosseum")]


def _picker(monkeypatch, on, views=None, pages=None):
    from factverse import ai_pipeline as ap
    monkeypatch.setattr(ap, "CLONE_LANE", "explainer")
    monkeypatch.setattr(ap.learn, "read_runs", lambda p: [])
    monkeypatch.setattr(ap, "_read_json", lambda p, d: [])
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    monkeypatch.setattr(ap.sources, "wiki_extract",
                        lambda t: ("x" * 2000, "https://en.wikipedia.org/wiki/" + t.replace(" ", "_")))
    prompts = []
    monkeypatch.setattr(ap.llm, "generate_json",
                        lambda prompt, **k: prompts.append(prompt) or {"topics": [dict(t) for t in PROPOSED]})
    monkeypatch.setenv("TOPIC_SUPPLY", "1" if on else "0")
    if views or pages:
        _wiki(monkeypatch, views or {}, pages=pages)
    else:
        import requests
        monkeypatch.setattr(requests, "get", lambda *a, **k: pytest.fail("network used"))
    return ap, prompts


def test_on_the_picker_takes_the_most_read(clone, monkeypatch):
    ap, prompts = _picker(monkeypatch, True, {"Petra": 50, "Colosseum": 5000})
    assert ap.pick_evergreen_topic([])["title_idea"] == "How the Colosseum was built"
    assert "Propose 10 EVERGREEN" in prompts[0]


def test_on_videos_made_elsewhere_are_named_as_covered(clone, monkeypatch):
    monkeypatch.setitem(fv.CONFIG, "made_topics", [{"title": "The Great Wall in brick", "articles": ["Great Wall"]}])
    ap, prompts = _picker(monkeypatch, True, {"Petra": 50, "Colosseum": 5000})
    ap.pick_evergreen_topic([])
    assert "near-repeat): The Great Wall in brick" in prompts[0]


def test_on_with_the_source_down_the_choice_is_todays(clone, monkeypatch):
    ap, _ = _picker(monkeypatch, True, {"Petra": _Reply(status=503), "Colosseum": 5000})
    assert ap.pick_evergreen_topic([])["title_idea"] == "Why Petra was carved into rock"


def test_a_refusal_after_the_check_started_does_not_cost_the_day(clone, monkeypatch):
    """2026-12-21, live: the view requests brought 429 and then every article was refused."""
    ap, _ = _picker(monkeypatch, True, {"Petra": _Reply(status=429), "Colosseum": 5000})
    asked = []

    def extract(t):
        asked.append(t)
        return ("x" * 2000, "https://en.wikipedia.org/wiki/Petra") if len(asked) == 1 else ("", "")
    monkeypatch.setattr(ap.sources, "wiki_extract", extract)
    t = ap.pick_evergreen_topic([])
    assert t["title_idea"] == "Why Petra was carved into rock" and len(t["grounding"]) == 2000
    assert asked == ["Petra"]


def test_the_best_topics_article_is_refused_todays_choice_stands(clone, monkeypatch):
    ap, _ = _picker(monkeypatch, True, {"Petra": 50, "Colosseum": 5000})
    monkeypatch.setattr(ap.sources, "wiki_extract", lambda t: (
        ("x" * 2000, "https://en.wikipedia.org/wiki/Petra") if t == "Petra" else ("", "")))
    assert ap.pick_evergreen_topic([])["title_idea"] == "Why Petra was carved into rock"


def test_a_topic_today_would_refuse_is_never_looked_up(clone, monkeypatch):
    ap, _ = _picker(monkeypatch, True, {"Colosseum": 5})
    monkeypatch.setattr(ap, "too_many_failures", lambda t: "Petra" in t)
    calls = []
    _wiki(monkeypatch, {"Colosseum": 5}, calls=calls, pages=None)
    assert ap.pick_evergreen_topic([])["title_idea"] == "How the Colosseum was built"
    assert not any("Petra" in c["url"] for c in calls)


OFF_PICK = """You are the strategist for {name}, an {niche} education YouTube channel.

Current subject areas (for relevance only): {themes}
ALREADY COVERED (never repeat or near-repeat):{space}
{brief}
Propose 5 EVERGREEN video topics {audience} actively SEARCHES for — "how does X
"""


def test_off_choice_and_prompts_are_as_before(clone, monkeypatch):
    """No request, the model's first good topic, and prompts without one added character."""
    monkeypatch.setitem(fv.CONFIG, "made_topics", [{"title": "The Great Wall in brick", "articles": ["Petra"]}])
    _lesson(clone)
    ap, prompts = _picker(monkeypatch, False)
    assert ap.pick_evergreen_topic([])["title_idea"] == "Why Petra was carved into rock"
    assert prompts[0].startswith(OFF_PICK.format(
        space=" ", name=fv.CHANNEL_NAME, niche=ap.NICHE, themes=ap.NICHE_THEMES, audience=ap.NICHE_AUDIENCE,
        brief=str(fv.setting("topic_brief", "") or "")))
    ap.script_evergreen({"title_idea": "T", "angle": "A"})
    assert "ANGLE: A\n\nTIMELESSNESS RULES:" in prompts[1] and "CHANNEL MEMORY" not in "".join(prompts)


def test_tooldojo_never_uses_it(monkeypatch):
    monkeypatch.setattr(fv, "CHANNEL_ID", "")
    monkeypatch.setenv("TOPIC_SUPPLY", "1")
    assert not ct.enabled() and cm.prompt_block() == "" and cm.load() == []
    with pytest.raises(RuntimeError):
        cm.path()


# ------------------------------------------------------------------ the switch in the channel files
def test_the_switch_is_on_for_history_only():
    assert {c: _channel(c).get("topic_supply") for c in CLONES} == {
        "cl-history": True, "cl-space": False, "cl-world": False}


def test_made_topics_are_complete_and_never_shared():
    seen = []
    for c in CLONES:
        for r in _channel(c)["made_topics"]:
            assert r["title"] and r["articles"] and len(r["video"]) == 11 and dt.date.fromisoformat(r["date"])
            seen.append(r["video"])
    assert len(seen) == len(set(seen)) == 18


# ------------------------------------------------------------------ memory
def _lesson(folder, n=6, kind="failed", weak=False):
    line = {"key": "subject:petra", "kind": kind, "text": "the subject 'petra'", "number": 3, "against": 300,
            "n": n, "date": "2026-12-20", "video": "AAAAAAAAAAA", "weak": weak}
    (folder / "memory.jsonl").write_text(json.dumps(line) + "\n", encoding="utf-8")


def _runs(folder, rows):
    (folder / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _run(vid, title, day="2026-12-01"):
    return {"status": "PUBLISHED", "youtube_url": f"https://youtu.be/{vid}", "title": title,
            "timestamp": f"{day}T07:30:00", "format": "evergreen"}


def test_missing_memory_changes_nothing(clone):
    assert cm.load() == [] and cm.prompt_block() == ""
    assert cm.failed_last(PROPOSED, lambda t: {"petra"}) == PROPOSED


@pytest.mark.parametrize("raw", [b"", b"{broken", b"\xff\xfe\x00bad", b"[1,2]\nnull\n3\n", b'{"kind":"failed"}\n',
                                 b'{"kind":"failed","key":"subject:petra","text":"x","n":"many"}\n',
                                 b'{"kind":"failed","key":"petra","text":"x","n":9}\n',
                                 b'{"kind":"failed","key":5,"text":"x","n":9,"number":1,"against":9,"date":"2026-12-01"}\n',
                                 b'{"kind":"failed","key":"subject:petra","text":"x","n":9,"number":"a","against":9,"date":"2026-12-01"}\n'])
def test_broken_memory_changes_nothing(clone, monkeypatch, raw):
    (clone / "memory.jsonl").write_bytes(raw)
    assert cm.prompt_block() == ""
    ap, _ = _picker(monkeypatch, True, {"Petra": 5000, "Colosseum": 50})
    assert ap.pick_evergreen_topic([])["title_idea"] == "Why Petra was carved into rock"


def test_a_good_line_survives_a_broken_neighbour(clone):
    _lesson(clone)
    p = clone / "memory.jsonl"
    p.write_text("{half\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
    assert [x["key"] for x in cm.load()] == ["subject:petra"]


def test_a_failed_subject_goes_behind_the_others(clone, monkeypatch):
    _lesson(clone)
    ap, prompts = _picker(monkeypatch, True, {"Petra": 5000, "Colosseum": 50})
    assert ap.pick_evergreen_topic([])["title_idea"] == "How the Colosseum was built"
    assert "CHANNEL MEMORY" in prompts[0]


@pytest.mark.parametrize("kw", [{"weak": True}, {"n": 4}])
def test_a_weak_lesson_is_never_used(clone, kw):
    _lesson(clone, **kw)
    assert cm.prompt_block() == "" and cm.failed_last(PROPOSED, lambda t: {"petra"}) == PROPOSED


def test_without_view_numbers_memory_is_the_video_list(clone, monkeypatch):
    monkeypatch.setitem(fv.CONFIG, "made_topics", [
        {"title": "Made by hand", "articles": ["X"], "video": "BBBBBBBBBBB", "date": "2026-12-06"}])
    _runs(clone, [_run("AAAAAAAAAAA", "Petra"), {"status": "FACTCHECK_BLOCKED", "title": "No video"}])
    (clone / "release.jsonl").write_text(json.dumps(
        {"video_id": "AAAAAAAAAAA", "action": "private", "reasons": ["two wrong pictures"]}) + "\n", encoding="utf-8")
    lines = cm.update(today=TODAY)
    assert {x["kind"] for x in lines} == {"video"} and [x["number"] for x in lines] == [None, None]
    said = "\n".join(cm.say(x) for x in lines)
    assert "Petra (views not measured, 2026-12-01, AAAAAAAAAAA) - private: two wrong pictures" in said
    assert "Made by hand" in said and "0 views" not in said
    assert cm.load() == lines and cm.prompt_block() == ""


def test_a_new_channel_starts_empty(clone):
    assert cm.update(today=TODAY) == [] and (clone / "memory.jsonl").read_text(encoding="utf-8") == ""


def test_measured_views_make_lessons(clone, monkeypatch):
    ids = [f"{c * 11}" for c in "ABCDEFGHIJ"]
    rows = [_run(v, ("Rome in stone" if i < 5 else f"Topic{i}")) for i, v in enumerate(ids)]
    views = {v: {"views": 500 if i < 5 else 10} for i, v in enumerate(ids)}
    got = cm.lessons(rows, views, TODAY, lambda t: {t.split()[0].lower()})
    assert [(x["kind"], x["key"], x["number"], x["against"], x["weak"]) for x in got] == [
        ("worked", "subject:rome", 500, 10, False)]
    few = {v: {"views": 15 if i < 5 else 2} for i, v in enumerate(ids)}
    assert cm.lessons(rows, few, TODAY, lambda t: {t.split()[0].lower()})[0]["weak"]


def test_the_file_never_grows_past_40_lines(clone):
    _runs(clone, [_run(f"V{i:010d}", f"T{i}", f"2026-11-{1 + i % 28:02d}") for i in range(60)])
    assert len(cm.update(today=TODAY)) == cm.MAX_LINES


def test_main_never_raises_and_the_switch_off_writes_nothing(clone, monkeypatch, capsys):
    monkeypatch.setattr(cm, "update", lambda *a: (_ for _ in ()).throw(OSError("disk")))
    assert cm.main() == 0 and "not updated" in capsys.readouterr().out
    monkeypatch.setenv("TOPIC_SUPPLY", "0")
    assert cm.main() == 0 and capsys.readouterr().out == ""


def test_each_channel_opens_only_its_own_memory():
    """In real processes, as the tasks run: three channels, three files, none of them ToolDojo's."""
    code = ("from factverse import clone_memory as m, clone_topics as t, config as fv;"
            "print(m.path().relative_to(fv.BASE).as_posix(), t.enabled(), len(t.made_rows()))")
    env = {k: v for k, v in os.environ.items() if k not in ("TOPIC_SUPPLY", "MADE_TOPICS")}
    jobs = {c: subprocess.Popen([sys.executable, "-X", "utf8", "-c", code], cwd=ROOT, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(env, FV_CHANNEL=c))
            for c in CLONES}
    out = {}
    for c, j in jobs.items():
        so, se = j.communicate(timeout=110)
        assert j.returncode == 0, se
        out[c] = so.split()[-3:]
    assert out == {c: [f"state/{c}/memory.jsonl", str(c == "cl-history"), "6"] for c in CLONES}


# ------------------------------------------------------------------ the run
def test_a_run_updates_the_memory_and_survives_it_failing(monkeypatch, capsys):
    import scripts.clone_run as cr
    done = []
    monkeypatch.setattr(cm, "main", lambda: done.append(1))
    cr.remember()
    assert done == [1]
    monkeypatch.setattr(cm, "main", lambda: (_ for _ in ()).throw(RuntimeError("x")))
    cr.remember()
    assert "not updated" in capsys.readouterr().out


# ------------------------------------------------------------------ order 1223-YTFIX, the review's faults here
@pytest.mark.parametrize("damage", [b"\xff\xfe junk\n", b'{"key": 5, "kind": "worked", "date": "2026-12-01"}\n',
                                    b'{"key": "x", "kind": "worked", "n": 9, "number": "a", "against": 1, "text": "t", "date": "2026-12-01"}\n',
                                    b"<<<<<<< ours\n", b'{"key": "cut off'])
def test_a_damaged_line_costs_only_itself_and_the_next_run_heals_the_file(clone, damage):
    _lesson(clone)
    p = clone / "memory.jsonl"
    p.write_bytes(p.read_bytes() + damage)
    assert "the subject 'petra'" in cm.prompt_block()
    _runs(clone, [_run("AAAAAAAAAAA", "Petra")])
    cm.update(today=TODAY)
    assert damage not in p.read_bytes() and len(cm.load()) == len(p.read_text(encoding="utf-8").splitlines()) == 1


@pytest.mark.parametrize("name,again", [
    ("Panama Canal", True), ("Panama Canal expansion project", True), ("panama_canal", True),
    ("https://en.wikipedia.org/wiki/Panama_Canal#History", True), ("History of the Panama Canal", True),
    ("Suez Canal", False), ("Canal", False), ("Panama", False),
    ("Nebula", True), ("Crab Nebula", False), ("Mercury (element)", False), ("Mercury (planet)", True)])
def test_a_covered_subject_is_known_under_a_longer_name(name, again):
    assert bool(ct.covered(name, {"panama canal", "nebula", "mercury (planet)"})) is again


def test_a_part_of_a_covered_subject_is_left_out(clone, monkeypatch):
    monkeypatch.setitem(fv.CONFIG, "made_topics", [{"title": "P", "articles": ["Panama Canal"], "video": "x"}])
    _wiki(monkeypatch, {"Panama Canal expansion project": 9999, "Petra": 5})
    out = ct.order([_t("Bigger locks", "Panama Canal expansion project"), _t("Petra")], [])
    assert [t["title_idea"] for t in out] == ["Petra"]


def test_unreadable_articles_stop_the_asking_after_six(clone, monkeypatch, capsys):
    ap, _ = _picker(monkeypatch, True, {f"City {i}": 9 for i in range(10)})
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {"topics": [_t(f"The story of city number {i} x{i}", f"City {i}") for i in range(10)]})
    monkeypatch.setattr(ap.signal_engine, "_is_used", lambda *a, **k: False)
    asked = []
    monkeypatch.setattr(ap.sources, "wiki_extract", lambda t: asked.append(t) or ("", ""))
    assert ap.pick_evergreen_topic([]) is None
    assert len(asked) == ct.MAX_UNREAD == 6 and capsys.readouterr().out.count("not coming through") == 1


def test_slow_articles_stop_after_the_total_time(monkeypatch):
    assert ct.READ_TOTAL_S == 180.0
    monkeypatch.setattr(ct, "READ_TOTAL_S", 0.3)
    read = ct.Reader(lambda t: time.sleep(2) or ("x", "u"))
    t0 = time.monotonic()
    assert [read("a"), read("b")] == [("", ""), ("", "")] and time.monotonic() - t0 < 1.5


def test_a_search_that_is_not_ai_only_is_gated_by_whole_words():
    from factverse.intelligence import signal_engine as se
    pain = {"title": "o/cancel-without-pain: direct cancellation links", "kind": "tool", "niche": False}
    assert se._relevance(pain) == 0 and se._relevance(dict(pain, title="o/x: Qwen4 agents")) > 0
    assert se._relevance({"title": "Pain relief chairs", "kind": "news", "niche": False}) > 0     # news: as before


@pytest.mark.parametrize("spelling", ["Aqueducts of Ancient Rome", "Roman aqueducts", "Ancient Roman aqueduct system"])
def test_a_filmed_article_is_refused_by_its_address_when_wikimedia_answers_429(clone, monkeypatch, capsys, spelling):
    """1223-RVYT, second review: the reader check gets 429, article texts still come, and the model's spelling
    of the filmed article (13 Dec, cl-history) is new."""
    monkeypatch.setitem(fv.CONFIG, "made_topics", _channel("cl-history")["made_topics"])
    ap, _ = _picker(monkeypatch, True, pages=_Reply(status=429))
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {"topics": [
        _t("How Rome Carried Water Across Whole Valleys", spelling), _t("How Vikings Found Their Way", "Viking")]})
    monkeypatch.setattr(ap.sources, "wiki_extract", lambda n: ("An article. " * 300, "https://en.wikipedia.org/wiki/"
                                                               + ("Roman_aqueduct" if "queduct" in n else n.replace(" ", "_"))))
    t = ap.pick_evergreen_topic([])
    assert t["title_idea"] == "How Vikings Found Their Way" and "HTTP 429" in capsys.readouterr().out


def test_only_filmed_articles_left_means_no_topic(clone, monkeypatch):
    monkeypatch.setitem(fv.CONFIG, "made_topics", _channel("cl-history")["made_topics"])
    ap, _ = _picker(monkeypatch, True, pages=_Reply(status=429))
    monkeypatch.setattr(ap.llm, "generate_json", lambda *a, **k: {"topics": [_t("Water over valleys", "Aqueducts of Rome")]})
    monkeypatch.setattr(ap.sources, "wiki_extract", lambda n: ("An article. " * 300, "https://en.wikipedia.org/wiki/Roman_aqueduct"))
    assert ap.pick_evergreen_topic([]) is None
