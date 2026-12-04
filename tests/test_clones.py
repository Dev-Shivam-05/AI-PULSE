"""v3-CL: clone channels — the per-channel overlay, the extra LLM providers, the
keyless sources and the grounded explainer lane. No network, no ffmpeg, no LLM."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CLONES = ("cl-space", "cl-history", "cl-world")


# ------------------------------------------------------------------ channel files
def _clone_file(cid):
    return json.loads((ROOT / "channels" / f"{cid}.json").read_text(encoding="utf-8"))


def test_clone_files_turn_every_tooldojo_surface_off():
    """A clone must never post to ToolDojo's Telegram/IG/FB, run its cohort, splice its
    L2 human clips, or take the tool lane — each of those is ToolDojo's own state."""
    must_be_off = ("tool_format", "telegram", "instagram", "facebook", "twitter", "l2_injection",
                   "recovery_cohort", "native_shorts", "storyboard_shorts", "site_pages",
                   "live_broadcast", "comment_replies", "evidence_engine", "pilot_a",
                   "debate_format", "lane_mix_v2", "node_enabled", "dialogue_news")
    for cid in CLONES:
        c = _clone_file(cid)
        for k in must_be_off:
            assert c.get(k) is False, f"{cid}: {k} must be false"
        assert c["clone_lane"] == "explainer"
        for k in ("channel_name", "channel_handle", "niche", "voice", "llm_provider",
                  "core_hashtags", "visual_examples", "brand_colors"):
            assert c.get(k), f"{cid}: {k} missing"


def test_each_clone_runs_on_a_different_ai_provider():
    provs = [_clone_file(c)["llm_provider"] for c in CLONES]
    assert len(set(provs)) == len(provs), provs
    names = [_clone_file(c)["channel_name"] for c in CLONES]
    assert len(set(names)) == len(names) and "ToolDojo" not in names


def _config_in(cid: str, code: str) -> str:
    env = dict(os.environ, FV_CHANNEL=cid, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), env=env,
                       capture_output=True, text=True, timeout=60)
    return (r.stdout + r.stderr).strip()


def test_overlay_gives_a_clone_its_own_folders_and_brand():
    out = _config_in("cl-space", "from factverse import config as fv; "
                     "print(fv.CHANNEL_ID, fv.CHANNEL_NAME, fv.OUTPUT.name, fv.TEMP.name, "
                     "fv.STATE.name, fv.DATA.name, fv.BRAND_ASSETS.name, fv.setting('tool_format'))")
    assert out.splitlines()[-1] == "cl-space Starward Explained cl-space cl-space cl-space cl-space cl-space False"


@pytest.mark.parametrize("bad", ["../x", "CL SPACE", "no-such-channel", "a"])
def test_overlay_refuses_an_id_that_could_escape_or_does_not_exist(bad):
    out = _config_in(bad, "from factverse import config")
    assert "no channels/<id>.json with a valid id" in out


def test_without_fv_channel_tooldojo_paths_are_unchanged(monkeypatch):
    from factverse import config as fv
    assert fv.CHANNEL_ID == ""
    assert fv.OUTPUT == fv.BASE / "output" and fv.TEMP == fv.BASE / "temp"
    assert fv.DATA == fv.BASE and fv.BRAND_ASSETS == fv.ASSETS


# ------------------------------------------------------------------ llm providers
class _Resp:
    def __init__(self, status, payload):
        self.status_code, self._p, self.headers, self.text = status, payload, {}, json.dumps(payload)

    def json(self):
        return self._p


def test_ollama_provider_sends_think_off_and_the_key_in_a_header(monkeypatch):
    from factverse import llm
    seen = {}

    def post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, body=json, headers=headers)
        return _Resp(200, {"message": {"content": "<think>x</think>{\"ok\": 1}"}})

    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("AAZIKO_OLLAMA_URL", "https://ollama.example.test/")
    monkeypatch.setenv("AAZIKO_OLLAMA_API_KEY", "sekrit")
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.generate_json("hi", model="gemini-2.5-flash-lite") == {"ok": 1}
    assert seen["url"] == "https://ollama.example.test/api/chat"
    assert seen["body"]["think"] is False and seen["body"]["model"] == "qwen3.8:27b"
    assert seen["headers"]["Authorization"] == "Bearer sekrit" and "sekrit" not in seen["url"]


def test_openai_compatible_provider_ignores_gemini_model_names(monkeypatch):
    from factverse import llm
    models = []

    def post(url, json=None, headers=None, timeout=None):
        models.append(json["model"])
        assert url == "https://api.groq.com/openai/v1/chat/completions"
        assert headers["Authorization"] == "Bearer gk" and "gk" not in url
        return _Resp(200, {"choices": [{"message": {"content": "hello"}}]})

    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gk")
    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.generate("x", model="gemini-2.5-flash") == "hello"
    assert models == ["openai/gpt-oss-120b"]


def test_provider_chain_falls_back_and_fails_soft(monkeypatch):
    from factverse import llm
    calls = []

    def post(url, json=None, headers=None, timeout=None):
        calls.append(url)
        if "ollama" in url:
            return _Resp(400, {"error": "model not found"})
        return _Resp(200, {"choices": [{"message": {"content": "from openrouter"}}]})

    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_FALLBACK", "openrouter")
    monkeypatch.setenv("AAZIKO_OLLAMA_URL", "https://ollama.example.test")
    monkeypatch.setenv("OPENROUTER_API_KEY", "ok")
    monkeypatch.setattr(llm.requests, "post", post)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    assert llm.generate("x") == "from openrouter"
    assert calls[0].startswith("https://ollama.example.test") and "openrouter.ai" in calls[-1]
    # no key anywhere: None, never a raise (the daily run is unattended)
    monkeypatch.delenv("OPENROUTER_API_KEY")
    monkeypatch.setenv("AAZIKO_OLLAMA_URL", "")
    assert llm.generate("x") is None


def test_gemini_default_chain_is_unchanged(monkeypatch):
    from factverse import llm
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert llm._chain() == ["gemini"]
    assert llm._models_for("gemini", "gemini-2.5-flash")[0] == "gemini-2.5-flash"


# ------------------------------------------------------------------ sources
def test_still_clip_args_are_limited_range_untagged_and_render_the_exact_length():
    from factverse import sources
    a = sources.still_clip_args("in.jpg", "out.mp4", 10.0, variant=1)
    vf = a[a.index("-vf") + 1]
    assert "s=1920x1080" in vf
    assert a[a.index("-frames:v") + 1] == "300"
    assert "scale=3840:2160" in vf          # cover-scaled first: zoompan never upscales
    # A JPEG decodes full-range: converted to limited range, then left untagged like
    # the stat card it shares a scene with. A tagged still next to the untagged card
    # cut a dry-run dissolve join to 247 of 540 s (measured 2026-12-04).
    tags = vf.split("setparams=")[1]
    assert "out_range=tv" in vf
    assert "bt470bg" not in tags and "colorspace=unknown" in tags and "range=unknown" in tags


def test_licence_filter_refuses_nc_and_nd():
    from factverse import sources
    for ok in ("Public domain", "CC0", "CC BY 4.0", "CC BY-SA 2.5", "PD-USGov"):
        assert sources.OK_LICENCES.match(ok), ok
    for bad in ("CC BY-NC 4.0", "CC BY-NC-SA 3.0", "CC BY-ND 2.0", "Fair use", ""):
        assert not sources.OK_LICENCES.match(bad), bad


def test_nc_licence_is_not_admitted_by_the_prefix_match(monkeypatch):
    """'CC BY-NC' starts with 'CC BY' — the regex prefix alone would admit it."""
    from factverse import sources
    page = {"index": 1, "imageinfo": [{"width": 4000, "thumburl": "https://upload.wikimedia.org/a.jpg",
                                        "extmetadata": {"LicenseShortName": {"value": "CC BY-NC 4.0"},
                                                        "Artist": {"value": "X"}}}]}
    monkeypatch.setattr(sources, "_json", lambda url, params: {"query": {"pages": {"1": page}}})
    assert sources.commons_images("x") == []


def test_nasa_owned_refuses_partner_and_copyright_images():
    from factverse import sources
    assert sources.nasa_owned({}) and sources.nasa_owned({"secondary_creator": "NASA/JPL-Caltech"})
    assert not sources.nasa_owned({"photographer": "ESA/Hubble"})
    assert not sources.nasa_owned({"description": "Image copyright 2021 an observatory"})


def test_wiki_extract_fails_soft_offline(monkeypatch):
    from factverse import sources
    monkeypatch.setattr(sources, "_get", lambda *a, **k: None)
    assert sources.wiki_extract("Panama Canal") == ("", "")
    assert sources.commons_images("x") == [] and sources.nasa_images("x") == []


# ------------------------------------------------------------------ explainer lane
def test_image_credit_block_dedupes_and_cuts_by_whole_lines():
    from factverse import ai_pipeline as ap
    out = ap.image_credit_block("desc", ["A / Wikimedia Commons (CC0)"] * 3 + ["B (PD)"])
    assert out.count("A / Wikimedia Commons") == 1 and out.endswith("• B (PD)")
    many = [f"Author {i} / Wikimedia Commons (CC BY-SA 4.0)" for i in range(80)]
    out = ap.image_credit_block("d", many)
    assert len(out) < ap.IMAGE_CREDITS_MAX + 200 and out.rstrip().endswith("(Wikimedia Commons / NASA)")
    assert ap.image_credit_block("d", []) == "d"


def test_clone_lane_always_runs_the_explainer(monkeypatch):
    from factverse import ai_pipeline as ap
    monkeypatch.setattr(ap, "CLONE_LANE", "explainer")
    import datetime as dt
    assert ap.decide_format(None, [], dt.date(2026, 12, 6))[0] == "evergreen"   # a Sunday
    assert ap.decide_format("evergreen", [])[0] == "evergreen"


def test_clone_lane_never_falls_back_to_ai_news(monkeypatch):
    from factverse import ai_pipeline as ap
    monkeypatch.setattr(ap, "CLONE_LANE", "explainer")
    monkeypatch.setattr(ap, "pick_evergreen_topic", lambda ranked: None)
    monkeypatch.setattr(ap, "script_news", lambda *a, **k: pytest.fail("news lane reached"))
    assert ap.build_script("evergreen", []) is None


def test_clone_topic_must_ground_in_wikipedia(monkeypatch):
    from factverse import ai_pipeline as ap
    monkeypatch.setattr(ap, "CLONE_LANE", "explainer")
    monkeypatch.setattr(ap.learn, "read_runs", lambda p: [])
    monkeypatch.setattr(ap, "_read_json", lambda p, d: [])
    monkeypatch.setattr(ap, "too_many_failures", lambda t: False)
    prompts = []

    def gen(prompt, **k):
        prompts.append(prompt)
        return {"topics": [{"title_idea": "Why Venus spins backwards", "wikipedia_title": "Nope"},
                           {"title_idea": "How the Panama Canal locks lift ships",
                            "wikipedia_title": "Panama Canal locks"}]}

    monkeypatch.setattr(ap.llm, "generate_json", gen)
    monkeypatch.setattr(ap.sources, "wiki_extract",
                        lambda t: ("x" * 2000, "https://en.wikipedia.org/wiki/Panama_Canal_locks")
                        if t == "Panama Canal locks" else ("", ""))
    t = ap.pick_evergreen_topic([])
    assert t["title_idea"].startswith("How the Panama Canal")
    assert t["source_url"].endswith("Panama_Canal_locks") and len(t["grounding"]) == 2000
    assert '"wikipedia_title"' in prompts[0]


def test_grounded_explainer_carries_its_source_to_the_fact_check(monkeypatch):
    from factverse import ai_pipeline as ap
    seen = {}
    scenes = [{"scene_num": i, "narration": f"Fact {i} about the locks.", "visual_query": "canal"}
              for i in range(1, 7)]

    def gen(prompt, **k):
        seen["prompt"] = prompt
        return {"title": "How the Panama Canal Lifts Ships", "scenes": scenes, "description": "d",
                "tags": ["canal"]}

    monkeypatch.setattr(ap.llm, "generate_json", gen)
    s = ap.script_evergreen({"title_idea": "Locks", "grounding": "SOURCE TEXT " * 200,
                             "source_url": "https://en.wikipedia.org/wiki/Panama_Canal_locks"})
    assert "SOURCE EXCERPT" in seen["prompt"] and "SOURCE TEXT" in seen["prompt"]
    assert s["grounding"].startswith("SOURCE TEXT")
    assert s["source_url"].endswith("Panama_Canal_locks")
    assert "Source: https://en.wikipedia.org/wiki/Panama_Canal_locks" in s["description"]
    from factverse import gates
    assert gates.fact_sources(s).startswith("SOURCE TEXT")


def test_l2_store_is_never_spliced_into_a_clone(monkeypatch):
    from factverse import l2
    monkeypatch.setenv("L2_INJECTION", "0")
    monkeypatch.setattr(l2, "next_clip", lambda kind: pytest.fail("L2 store read"))
    assert l2.inject("v.mp4", 12.0) == ("v.mp4", {"cold_open": None, "insight": None})


# ------------------------------------------------------------------ CI state + live board
def test_state_merge_maps_a_clone_to_its_own_files():
    from factverse import state_merge as sm
    assert sm.channel_path("used_topics.json", "cl-space") == "channels/cl-space/used_topics.json"
    assert sm.channel_path("state/runs.jsonl", "cl-space") == "state/cl-space/runs.jsonl"
    assert sm.channel_path("output/production_log.json", "cl-world") == "output/cl-world/production_log.json"
    assert sm.channel_path("state/runs.jsonl") == "state/runs.jsonl"          # ToolDojo unchanged


def test_clone_live_stream_args_keep_the_ingest_settings():
    sys.path.insert(0, str(ROOT / "scripts"))
    import clone_live
    a = clone_live.stream_args("board.png", "rtmp://x/live2/KEY", 6000, None, True)
    assert a[a.index("-g") + 1] == "60" and a[a.index("-keyint_min") + 1] == "60"
    assert a[a.index("-b:v") + 1] == "6000k" == a[a.index("-maxrate") + 1]
    assert a[a.index("-ar") + 1] == "44100" and a[a.index("-ac") + 1] == "2"
    assert "-re" in a and a[a.index("-loop") + 1] == "1"
    assert clone_live.redact("failed rtmp://x/live2/KEY", "KEY") == "failed rtmp://x/live2/***"


def test_live_board_reads_rtsw_rows_and_survives_garbage():
    from factverse import live_board as lb
    f = lb.Feeds()
    f.data["plasma"] = [{"time_tag": "2026-12-04T06:13:00", "active": True, "proton_speed": 532.3,
                         "proton_density": 2.5},
                        {"time_tag": "2026-12-04T06:13:00", "active": False, "proton_speed": 999}]
    f.data["mag"] = [{"time_tag": "2026-12-04T06:13:00", "active": True, "bz_gsm": -3.17}]
    f.data["kp"] = [{"estimated_kp": 2.67}]
    s = lb.solar(f)
    assert (s["speed"], s["density"], s["bz"], s["kp"]) == (532.0, 2.5, -3.2, 2.7)
    f.data.update(plasma="garbage", mag=None, kp={"x": 1}, cad={"fields": ["des"], "data": [["x"]]})
    assert lb.solar(f)["speed"] is None and lb.asteroids(f) == []
    assert lb.countdown("2026-12-04T12:55:00Z", __import__("datetime").datetime(
        2026, 12, 4, 6, 18, 16, tzinfo=__import__("datetime").timezone.utc)) == "T-06:36:44"


def test_reasoning_effort_is_sent_only_when_the_channel_sets_it(monkeypatch):
    from factverse import llm
    bodies = []

    def post(url, json=None, headers=None, timeout=None):
        bodies.append(json)
        return _Resp(200, {"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setattr(llm.requests, "post", post)
    llm.generate("x")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "low")
    llm.generate("x")
    assert "reasoning_effort" not in bodies[0] and bodies[1]["reasoning_effort"] == "low"


def test_the_same_photo_under_two_names_is_used_once(tmp_path):
    from PIL import Image, ImageDraw
    from factverse import sources
    a, b, c = tmp_path / "a.png", tmp_path / "b.png", tmp_path / "c.png"
    im = Image.new("RGB", (400, 300), (20, 40, 90))
    ImageDraw.Draw(im).rectangle((50, 50, 200, 250), fill=(240, 200, 60))
    im.save(a)
    im.resize((800, 600)).save(b)                       # a re-upload at another size
    other = Image.new("RGB", (400, 300), (200, 30, 30))
    ImageDraw.Draw(other).ellipse((150, 20, 390, 280), fill=(10, 10, 10))
    other.save(c)
    seen = [sources.dhash(str(a))]
    assert sources.is_duplicate(sources.dhash(str(b)), seen)
    assert not sources.is_duplicate(sources.dhash(str(c)), seen)
    assert not sources.is_duplicate(None, seen)
