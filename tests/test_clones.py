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


# ------------------------------------------------------------------ v3-CL.2 topic anchoring
def test_topic_anchor_is_the_wikipedia_article_title():
    from factverse import sources
    assert sources.topic_anchor({"source_url": "https://en.wikipedia.org/wiki/Roman_concrete"}) \
        == "Roman concrete"
    assert sources.topic_anchor({"source_url": "https://en.wikipedia.org/wiki/Mercury_(planet)"}) \
        == "Mercury"
    assert sources.topic_anchor({"source_url": "https://en.wikipedia.org/wiki/Caf%C3%A9_Royal"}) \
        == "Café Royal"
    assert sources.topic_anchor({"source_url": "https://example.com/wiki/Roman_concrete"}) == ""
    assert sources.topic_anchor({}) == "" and sources.topic_anchor(None) == ""


def test_topic_words_drop_short_and_stop_words():
    from factverse import sources
    assert sources.topic_words("Orbit of the Moon") == ["moon"]
    assert sources.topic_words("History of the Suez Canal") == ["suez", "canal"]
    assert sources.topic_words("") == []


def test_anchored_query_puts_the_subject_first_and_keeps_the_scene_noun():
    from factverse import sources
    # the 2026-12-04 dry run sent "volcanic rock" alone and got a balancing rock
    assert sources.anchored_query("volcanic rock", "Roman concrete") == "Roman concrete volcanic rock"
    # filler and words already in the subject are dropped, at most 2 scene words kept
    assert sources.anchored_query("ancient Roman harbor breakwater photo", "Roman concrete") \
        == "Roman concrete harbor breakwater"
    assert sources.anchored_query("close up of concrete", "Roman concrete") == "Roman concrete"
    assert sources.anchored_query("container ship", "") == "container ship"


def test_candidate_queries_order_and_no_anchor():
    from factverse import sources
    assert sources.candidate_queries("container ship", "Suez Canal") == \
        ["Suez Canal container ship"]
    assert sources.candidate_queries("container ship", "") == ["container ship"]
    assert sources.candidate_queries("Suez Canal", "Suez Canal") == ["Suez Canal"]


def test_every_anchored_query_carries_the_subject_and_needs_two_subject_words():
    """5 Dec: 'red dirt road' and a stormy ship got into the Silk Road video through the
    bare scene query and a one-word ('road') match."""
    from factverse import sources
    for q in ("red dirt road", "ship in stormy sea", "oasis town caravan", ""):
        assert all("Silk Road" in c for c in sources.candidate_queries(q, "Silk Road"))
    w = sources.topic_words("Silk Road")
    assert sources.min_relevance(w) == 2
    assert sources.relevance("File:Red dirt road in rural area.jpg", w) < sources.min_relevance(w)
    assert sources.relevance("Caravan on the Silk Road near Kashgar", w) >= sources.min_relevance(w)
    assert sources.min_relevance(sources.topic_words("Battle of Ain Jalut")) == 2
    assert sources.min_relevance(["moon"]) == 1 and sources.min_relevance([]) == 0


def test_relevance_counts_topic_words_at_word_starts():
    from factverse import sources
    w = ["roman", "concrete"]
    assert sources.relevance("File:Ancient Roman concrete vault.jpg", w) == 2
    assert sources.relevance("Romans built harbours", w) == 1        # plural still counts
    assert sources.relevance("Lumber planks in a yard; Category:Wood", w) == 0
    assert sources.relevance("Nicotine molecule ball and stick", w) == 0
    assert sources.relevance("anything", []) == 0


def _commons_page(i, title, desc="", cats="", lic="CC BY-SA 4.0"):
    return {"index": i, "title": f"File:{title}",
            "imageinfo": [{"width": 3000, "thumburl": f"https://upload.wikimedia.org/{i}.jpg",
                           "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{title}",
                           "extmetadata": {"LicenseShortName": {"value": lic},
                                           "Artist": {"value": "A"},
                                           "ImageDescription": {"value": desc},
                                           "Categories": {"value": cats}}}]}


def test_commons_filter_refuses_off_topic_files_and_ranks_by_topic_words(monkeypatch):
    """The off-topic frames of the Roman-concrete dry run, as Commons answers."""
    from factverse import sources
    pages = [_commons_page(1, "Lumber planks.jpg", "Stacked pine boards", "Wood"),
             _commons_page(2, "Pozzuoli harbour.jpg", "A Roman harbour", "Roman harbours"),
             _commons_page(3, "Baseball crowd 1924.jpg", "Fans", "Baseball"),
             _commons_page(4, "Opus caementicium.jpg", "Ancient Roman concrete wall", "Roman concrete"),
             _commons_page(5, "Nicotine 3D.png", "ball and stick model", "Molecules")]
    monkeypatch.setattr(sources, "_json",
                        lambda url, params: {"query": {"pages": {str(p["index"]): p for p in pages}}})
    got = sources.commons_images("lime", n=5, topic=["roman", "concrete"])
    # a two-word subject needs both words: "A Roman harbour" is not Roman concrete
    assert [g["url"].rsplit("/", 1)[-1] for g in got] == ["4.jpg"]
    # without a topic the old behaviour is unchanged (ToolDojo never passes one)
    assert len(sources.commons_images("lime", n=5)) == 5


def test_scene_candidates_falls_back_to_the_topic_pool_never_to_a_bare_query(monkeypatch):
    from factverse import sources
    monkeypatch.setattr(sources, "_SEEN_URLS", set())
    monkeypatch.setattr(sources, "_POOLS", {})
    calls = []

    def finder(q, n=3, topic=None):
        calls.append((q, tuple(topic or ())))
        if q == "Roman concrete":                      # the subject alone: the pool
            return [{"url": f"https://upload.wikimedia.org/p{i}.jpg", "score": 2} for i in range(4)]
        return []                                      # the scene's searches find nothing
    monkeypatch.setattr(sources, "commons_images", finder)
    monkeypatch.setattr(sources, "article_images", lambda t, n=40: [])   # no network in tests
    got = sources.scene_candidates("volcanic rock", "Roman concrete", "commons", want=3)
    # the subject is in every search: the bare scene query is never sent
    assert [q for q, _ in calls] == ["Roman concrete volcanic rock", "Roman concrete"]
    assert all(t == ("roman", "concrete") for _, t in calls)      # every search is filtered
    assert len(got) == 3
    # a pool still is handed out once per video
    sources._SEEN_URLS.update(c["url"] for c in got)
    again = sources.scene_candidates("harbour", "Roman concrete", "commons", want=3)
    assert [c["url"] for c in again] == ["https://upload.wikimedia.org/p3.jpg"]
    assert calls.count(("Roman concrete", ("roman", "concrete"))) == 1   # pool fetched once


def test_nasa_filter_uses_title_description_and_keywords(monkeypatch):
    from factverse import sources
    items = [{"href": "https://images-assets.nasa.gov/a/collection.json",
              "data": [{"title": "Shuttle launch", "description": "STS-1", "keywords": ["launch"]}]},
             {"href": "https://images-assets.nasa.gov/b/collection.json",
              "data": [{"title": "Apollo 11 retroreflector", "description": "",
                        "keywords": ["Moon", "laser ranging"]}]}]
    monkeypatch.setattr(sources, "_json", lambda url, params: {"collection": {"items": items}})
    monkeypatch.setattr(sources, "_nasa_rendition", lambda href: href.replace("collection.json", "x~large.jpg"))
    got = sources.nasa_images("q", n=3, topic=["orbit", "moon"])
    assert len(got) == 1 and "/b/" in got[0]["url"]


def test_merge_added_scenes_inserts_in_place_and_keeps_the_ending_last():
    from factverse import ai_pipeline as ap
    scenes = [{"scene_num": i, "narration": f"s{i}", "visual_query": "q"} for i in range(1, 6)]
    adds = [{"after_scene": 2, "narration": "new A", "visual_query": "aqueduct"},
            {"after_scene": 99, "narration": "new B"},           # clamped: before the ending
            {"after_scene": "x", "narration": "new C"},          # unknown: before the ending
            {"after_scene": 1, "narration": "  "}, "junk"]       # dropped
    got = ap.merge_added_scenes(scenes, adds)
    assert [s["narration"] for s in got] == ["s1", "s2", "new A", "s3", "s4", "new B", "new C", "s5"]
    assert [s["scene_num"] for s in got] == list(range(1, 9))
    assert got[5]["visual_query"] == ap.VISUAL_DEFAULT
    assert ap.merge_added_scenes(scenes, None) == scenes and scenes[0]["scene_num"] == 1


def test_enforce_length_falls_back_to_new_scenes_only_for_a_clone(monkeypatch):
    """2026-12-04: qwen re-emitted the whole script no longer, and the pass was silent."""
    from factverse import ai_pipeline as ap
    scenes = [{"scene_num": i, "narration": "word " * 60, "visual_query": "Roman wall"}
              for i in range(1, 7)]
    script = {"title": "Roman concrete", "description": "d " * 200, "tags": ["a"],
              "thumb_text": "X", "scenes": scenes, "grounding": "SRC TEXT",
              "source_url": "https://en.wikipedia.org/wiki/Roman_concrete"}
    prompts = []

    def fake(prompt, **kw):
        prompts.append(prompt)
        if "additions" in prompt:
            return {"additions": [{"after_scene": 3, "narration": "more " * 70,
                                   "visual_query": "harbour"}] * 2}
        return dict(script, scenes=scenes[:5])                  # the full re-emit: shorter
    monkeypatch.setattr(ap.llm, "generate_json", fake)
    monkeypatch.setattr(ap, "CLONE_LANE", "explainer")
    out = ap.enforce_length(dict(script), 500)
    assert sum(len(s["narration"].split()) for s in out["scenes"]) == 360 + 140
    # order 1225e: a sourced clone is never asked to "deepen" without its source
    assert len(prompts) == 1 and "SRC TEXT" in prompts[0]         # grounded in the source
    assert out.get("grounding") == "SRC TEXT"
    prompts.clear()                                               # no source: the old two steps
    out = ap.enforce_length(dict(script, grounding=""), 500)
    assert len(prompts) == 2 and "additions" in prompts[1]
    monkeypatch.setattr(ap, "CLONE_LANE", "")                     # ToolDojo: unchanged
    prompts.clear()
    assert ap.enforce_length(dict(script), 500)["scenes"] == scenes and len(prompts) == 1


def test_gpu_args_swaps_x264_for_nvenc_only_when_asked(monkeypatch):
    from factverse import config as fv
    cmd = ["ffmpeg", "-y", "-i", "a.mp4", "-c:v", "libx264", "-preset", "fast", "-crf", "22",
           "-c:a", "aac", "-b:a", "192k", "out.mp4"]
    monkeypatch.delenv("FV_ENCODER", raising=False)
    assert fv.gpu_args(cmd) == cmd                       # CI / ToolDojo: untouched
    got = fv.gpu_args(cmd, "nvenc")
    assert got == ["ffmpeg", "-y", "-i", "a.mp4", "-c:v", "h264_nvenc", "-cq", "22", "-b:v", "0",
                   "-c:a", "aac", "-b:a", "192k", "out.mp4"]
    monkeypatch.setenv("FV_ENCODER", "NVENC")
    assert fv.gpu_args(cmd)[5] == "h264_nvenc"
    assert fv.gpu_args(["edge-tts", "--voice", "x"]) == ["edge-tts", "--voice", "x"]
    copy = ["ffmpeg", "-i", "a", "-c", "copy", "b"]
    assert fv.gpu_args(copy) == copy


def test_engine_passes_the_subject_to_every_clone_image_search():
    """The engine's 'last two words' retry sent an unanchored query; it must be gone."""
    src = (ROOT / "scripts" / "factverse_engine.py").read_text(encoding="utf-8")
    body = src[src.index("def _channel_clips"):src.index("def step3_download")]
    assert body.count("anchor=anchor") == 2 and 'q.split()[-2:]' not in body
    assert body.count("entities=entities") == 2
    assert "sources.topic_anchor(script)" in src and "sources.script_entities(" in src


def test_topic_words_keep_only_the_name_in_a_class_of_name_title():
    """'battle' alone admitted three unrelated battles into the Ain Jalut dry run."""
    from factverse import sources
    assert sources.topic_words("Battle of Ain Jalut") == ["ain", "jalut"]
    assert sources.topic_words("First Battle of Bull Run") == ["bull", "run"]
    assert sources.topic_words("Suez Canal") == ["suez", "canal"]
    w = sources.topic_words("Battle of Ain Jalut")
    assert sources.relevance("File:Battle of Mactan painting.jpg; Category:Battles", w) == 0
    assert sources.relevance("File:Ain Jalud in the PEF Survey of Palestine.jpg", w) == 1


def test_script_entities_are_repeated_proper_nouns_not_sentence_starts():
    from factverse import sources
    narr = ["Hulagu sacked Baghdad. Then the army of Hulagu turned west.",
            "The Mamluks waited. Their leader Qutuz led the Mamluks, and Qutuz chose the valley.",
            "Every soldier knew it. Baghdad had fallen; Battle lines formed near Ain Jalut."]
    got = sources.script_entities(narr, "Battle of Ain Jalut")
    # Hulagu: once at a sentence start, once mid-sentence -> 1, so dropped
    assert got == ["Mamluks", "Qutuz"]
    assert sources.script_entities([], "x") == []
    # a multi-word name stays whole: 'Lake' alone would fetch the generic Lake article
    narr = ["Ships climb to Gatun Lake first. Water from Gatun Lake fills each lock.",
            "The Chagres River feeds it, and the Chagres River floods. The Panama Canal works."]
    assert sources.script_entities(narr, "Panama Canal") == ["Gatun Lake", "Chagres River"]


def _ent_page(i, title, lic="CC BY-SA 4.0", width=3000):
    return {"title": f"File:{title}",
            "imageinfo": [{"width": width, "thumburl": f"https://upload.wikimedia.org/e{i}.jpg",
                           "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{title}",
                           "extmetadata": {"LicenseShortName": {"value": lic},
                                           "Artist": {"value": "A"}}}]}


def test_article_images_apply_the_licence_size_and_bitmap_rules(monkeypatch):
    from factverse import sources
    pages = {"1": _ent_page(1, "HulaguInBagdad.jpg"), "2": _ent_page(2, "Flag.svg"),
             "3": _ent_page(3, "Poster.jpg", lic="Fair use"), "4": _ent_page(4, "Tiny.jpg", width=400)}
    monkeypatch.setattr(sources, "_json", lambda url, params: {"query": {"pages": pages}})
    got = sources.article_images("Hulagu Khan")
    assert [g["url"] for g in got] == ["https://upload.wikimedia.org/e1.jpg"]
    assert sources.article_images("") == []


def test_a_scene_gets_the_images_of_the_entity_it_names_first(monkeypatch):
    from factverse import sources
    monkeypatch.setattr(sources, "_SEEN_URLS", set())
    monkeypatch.setattr(sources, "_POOLS", {})
    monkeypatch.setattr(sources, "commons_images", lambda q, n=3, topic=None: [])
    monkeypatch.setattr(sources, "article_images",
                        lambda t, n=40: [{"url": f"https://upload.wikimedia.org/{t}.jpg", "score": 99}])
    got = sources.scene_candidates("army", "Battle of Ain Jalut", "commons", want=3,
                                   entities=["Mamluks", "Hulagu"], narration="Hulagu sacked Baghdad.")
    # Mamluks is not named in this scene: its article images are never borrowed
    # (the Egypt article's Suez bridge in the Aswan Dam video, 5 Dec)
    assert [g["url"].rsplit("/", 1)[-1] for g in got] == ["Hulagu.jpg", "Battle of Ain Jalut.jpg"]
    other = sources.scene_candidates("dam", "Aswan High Dam", "commons", want=3,
                                     entities=["Egypt"], narration="This was pivotal for industry.")
    assert all("Egypt" not in g["url"] for g in other)


# ------------------------------------------------------------------ explainer lane
def test_image_credit_block_dedupes_and_cuts_by_whole_lines():
    from factverse import ai_pipeline as ap
    out = ap.image_credit_block("desc", ["A / Wikimedia Commons (CC0)"] * 3 + ["B (PD)"])
    assert out.count("A / Wikimedia Commons") == 1 and out.endswith("• B (PD)")
    many = [f"Author {i} / Wikimedia Commons (CC BY-SA 4.0)" for i in range(80)]
    out = ap.image_credit_block("d", many)
    assert len(out) < ap.IMAGE_CREDITS_MAX + 200 and out.rstrip().endswith("(Wikimedia Commons / NASA)")
    assert ap.image_credit_block("d", []) == "d"
    # every author of a real-sized video fits (the old 900 cap dropped CC BY names)
    forty = [f"Author {i:02d} / Wikimedia Commons (CC BY-SA 4.0)" for i in range(40)]
    out = ap.image_credit_block("d", forty)
    assert all(c in out for c in forty)
    # a long description keeps the total under YouTube's 5000 BYTES, in non-ASCII too
    out = ap.image_credit_block("é" * 2000, [f"Autor {i} é / Commons (CC BY 4.0)" for i in range(80)])
    assert len(out.encode("utf-8")) <= ap.YT_DESC_BYTES
    assert "<" not in ap.image_credit_block("d", ["A <b> / Commons"])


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


def test_live_board_encodes_on_nvenc_when_asked():
    import clone_live
    a = clone_live.stream_args("board.png", "rtmp://x/live2/KEY", 6000, None, True, encoder="nvenc")
    assert a[a.index("-c:v") + 1] == "h264_nvenc" and "libx264" not in a
    assert a[a.index("-g") + 1] == "60" and a[a.index("-b:v") + 1] == "6000k" and a[-1].endswith("KEY")
