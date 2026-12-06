"""Suite-wide defaults.

v3-P.1 turned on three config switches (`evidence_engine`, `evidence_required`,
`claim_substantiation`). With them on, every older test that reaches script_tool,
build_script or run() would gather evidence over the NETWORK, skip its fixture
candidate for having none, or rewrite its fixture title. Tests never touch the
network (CLAUDE.md), and the older tests pin the behaviour without those
switches — so they are OFF by default here, through the env override fv.flag
already honours. tests/test_p1_evidence.py turns them on explicitly per test.

v3-P.2 adds three more for the same reason: `pilot_a` would read and assign from
the real state/pilot_a.json, `query_map` would rename every evidence-backed
fixture title and write state/first_seen.json, `pilot_retention` would add
Analytics queries. tests/test_p2_opening.py turns them on per test.
"""
import pytest


@pytest.fixture(autouse=True)
def _shorts_pace_off(monkeypatch):
    """config.json sets `shorts_pace` 0.98; older tests pin the Shorts commands without it.
    tests/test_shorts_pace.py turns it on per test."""
    monkeypatch.setenv("SHORTS_PACE", "1")


@pytest.fixture(autouse=True)
def _p1_evidence_switches_off(monkeypatch):
    for name in ("EVIDENCE_ENGINE", "EVIDENCE_REQUIRED", "CLAIM_SUBSTANTIATION",
                 "PILOT_A", "QUERY_MAP", "PILOT_RETENTION"):
        monkeypatch.setenv(name, "0")


@pytest.fixture(autouse=True)
def _m1_network_switches_off(monkeypatch):
    """Integration (v3-M.1 + v3-P.1): `followup_candidates` and `shadow_queue` read
    the REAL state files and, now that evidence.py exists, call `evidence.probe`
    — GitHub/HF over the network — for any family with enough search views. Every
    older build_script("tool") test reaches memory.followup_items, so once main's
    analytics carry `search_terms` they would go to the network. Off by default;
    tests/test_m1_memory.py turns them on with `_m1_flag`, which overrides this."""
    for name in ("FOLLOWUP_CANDIDATES", "SHADOW_QUEUE"):
        monkeypatch.setenv(name, "0")


@pytest.fixture(autouse=True)
def _r2_cohort_off(monkeypatch):
    """v3-R: `recovery_cohort` is ON in config.json, and it changes the lane, the
    schedule, the Shorts and the evidence route. Every older test pins the
    behaviour without it, so it is OFF here; tests/test_r2_cohort.py turns it on
    per test (the same env override fv.flag honours)."""
    monkeypatch.setenv("RECOVERY_COHORT", "0")


@pytest.fixture(autouse=True)
def _c6_upload_languages_off(monkeypatch):
    """growth C6: `upload_languages` is set in config.json, and yt_upload would then ask the
    LLM for translations. Off suite-wide; tests/test_c6_localize.py turns it on per test."""
    monkeypatch.setenv("UPLOAD_LANGUAGES", "")


@pytest.fixture(autouse=True)
def _a2_tool_first_off(monkeypatch):
    """A2: `tool_first` is ON in config.json and makes every day with a tool signal a tool
    day, which changes what older decide_format tests expect (Sunday roundup, Wednesday
    debate). Off suite-wide; tests/test_a2_tool_first.py turns it on per test."""
    monkeypatch.setenv("TOOL_FIRST", "0")


@pytest.fixture(autouse=True)
def _a1b_demand_rank_off(monkeypatch):
    """A1-1206b: `demand_rank` is ON in config.json and reorders the tool lane's feed
    candidates by the REAL state/analytics.jsonl search terms, so an older tool-lane test
    would depend on what viewers searched. Off suite-wide; tests/test_a1b_monetize.py turns
    it on per test.

    A1c: `support_url` is now the live Ko-fi page, which would append a support line to every
    pinned comment and description older tests pin verbatim. Off here too; the A1b tests set
    it per test with `_a1b_support`."""
    monkeypatch.setenv("DEMAND_RANK", "0")
    monkeypatch.setenv("SUPPORT_URL", "")
