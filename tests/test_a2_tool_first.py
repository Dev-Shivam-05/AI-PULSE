"""A2: `tool_first` keeps the daily cadence but makes every day with a tool signal a tool day."""
import datetime as dt

from factverse import ai_pipeline as ap

A2_DAYS = [dt.date(2026, 11, d) for d in range(2, 9)]       # Mon..Sun


def _a2_sig(kind):
    return {"title": f"a {kind} signal", "url": "https://x.test/a", "source": "s",
            "kind": kind, "fit_score": 50.0}


def _a2_lane(monkeypatch, tool_first="1", viral=10.0):
    monkeypatch.setenv("TOOL_FIRST", tool_first)
    monkeypatch.setenv("TOOL_FORMAT", "1")
    monkeypatch.setenv("LANE_MIX_V2", "1")
    monkeypatch.setenv("DEBATE_FORMAT", "1")
    monkeypatch.setattr(ap, "viral_pick",
                        lambda ranked, top_n=8: (ranked[0], viral, "a", "h") if viral else None)
    monkeypatch.setattr(ap.debate, "panel", lambda: [{}] * 3)
    monkeypatch.setattr(ap.learn, "read_runs", lambda path=None: [])


def test_a2_tool_every_day_when_a_tool_signal_exists(monkeypatch):
    _a2_lane(monkeypatch)
    sigs = [_a2_sig("news"), _a2_sig("tool")]
    assert [ap.decide_format(None, sigs, today=d)[0] for d in A2_DAYS] == ["tool"] * 7


def test_a2_no_tool_signal_falls_back_to_the_old_mix(monkeypatch):
    _a2_lane(monkeypatch)
    news = [_a2_sig("news")]
    assert ap.decide_format(None, news, today=A2_DAYS[6])[0] == "roundup"     # Sunday
    assert ap.decide_format(None, news, today=A2_DAYS[0])[0] == "news"        # hot story


def test_a2_switch_off_restores_the_mix(monkeypatch):
    _a2_lane(monkeypatch, tool_first="0", viral=None)
    sigs = [_a2_sig("tool")]
    assert ap.decide_format(None, sigs, today=A2_DAYS[6])[0] == "roundup"
    assert ap.decide_format(None, sigs, today=A2_DAYS[2])[0] == "debate"


def test_a2_cohort_and_force_still_win(monkeypatch):
    _a2_lane(monkeypatch)
    assert ap.decide_format("news", [_a2_sig("tool")], today=A2_DAYS[0])[0] == "news"
    monkeypatch.setenv("RECOVERY_COHORT", "1")
    assert ap.decide_format(None, [_a2_sig("news")], today=A2_DAYS[0])[0] == "tool"
