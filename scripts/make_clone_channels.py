"""v3-CL: writes channels/<id>.json for the clone channels (one source for the shared
OFF/COMMON blocks, so the three files cannot drift apart). Edit here, re-run, commit."""
import json
from pathlib import Path

# ToolDojo-only experiments and surfaces: off for every clone.
OFF = ["dialogue_news", "tool_format", "storyboard_shorts", "native_shorts", "pilot_b",
       "reels_native_only", "reach_report", "debate_format", "lane_mix_v2", "recovery_cohort",
       "comment_replies", "live_broadcast", "cohort_reads", "receipts_check", "evidence_engine",
       "evidence_required", "claim_substantiation", "pilot_a", "query_map", "pilot_retention",
       "site_pages", "telegram", "twitter", "instagram", "facebook", "memory_analytics",
       "north_star", "followup_candidates", "shadow_queue", "task_hubs", "task_alerts",
       "node_enabled", "node_self_update", "node_alert_telegram", "trials_live",
       "elevenlabs_tts", "l2_injection", "auto_upload_instagram"]

COMMON = {
    "clone_lane": "explainer",
    "tts_provider": "edge",
    "voice_rate": "+0%",
    "shorts_per_day": 2,
    "videos_per_run": 1,
    # v3-CL.6: uploads are always private; "schedule" lets the release gate publish what passes
    # (owner order 2026-12-05)
    "upload_privacy": "schedule",
    "transitions": True,
    "music_bed": True,
    "honest_titles": True,
    "memory_fields": True,
    "promo_block": "",
    "deliverable_base_url": "",
    "cohort_queue": [],
    "node_jobs": [],
    "thumb_rule": ("It MUST contain one concrete number, date or name taken from the SOURCE EXCERPT\n"
                   "  (e.g. \"4.6 BILLION YEARS\", \"ROME, 476 AD\", \"72-YEAR RULE\")."),
    "critique_thumb_rule": "does it contain one concrete number, date or name from the script?",
    "banner_promise": "NEW DOCUMENTARIES EVERY WEEK",
    # debate 2026-12-04 row 10: 8-12 min documentaries (150 wpm), past the 8-min mid-roll line
    "min_words": 1250,
    "max_words": 1800,
    "scene_range": "20-24",
    "words_per_scene": "60-80",
}

CHANNELS = {
    "cl-space": {
        "_about": "Clone 1: space & astronomy explainers. AI = Gemini (its own Google project key).",
        "channel_name": "Starward Explained",
        "youtube_channel_name": "Starward Explained",
        "channel_handle": "starward.explained",
        "channel_tagline": "The universe, explained",
        "tagline": "THE UNIVERSE, EXPLAINED",
        "outro_line": "for the universe, explained",
        "niche": "space and astronomy",
        "niche_audience": "curious adults who love space documentaries",
        "niche_themes": "black holes, the Moon, Mars, exoplanets, the Sun, galaxies, space missions, the Big Bang",
        "topic_brief": ("Every topic must be answerable from ONE Wikipedia article about a real object, mission, "
                        "phenomenon or discovery. Prefer scale, 'what would happen if' and 'how do we know' angles."),
        "writer_voice": "Calm, awe-filled documentary narration; precise numbers, vivid scale comparisons.",
        "entity_hint": "planet/star/mission/telescope name",
        "core_hashtags": "#Space #Astronomy #Universe",
        "brand_tags": ["space", "astronomy", "universe", "space documentary", "nasa", "planets",
                       "science explained", "cosmos"],
        "visual_examples": ["Saturn rings", "Hubble deep field", "Mars surface", "solar flare",
                            "Andromeda galaxy", "astronaut spacewalk", "rocket launch", "Moon craters",
                            "Jupiter Great Red Spot", "nebula", "Earth from space", "International Space Station"],
        "visual_default": "galaxy",
        "stock_provider": "nasa",
        "voice": "en-US-AndrewNeural",
        "llm_provider": "gemini",
        "writer_model": "gemini-2.5-flash",
        "llm_fallback": [],
        "brand_colors": {"bg": [6, 10, 28], "accent": [255, 196, 77], "accent2": [94, 140, 255],
                         "accent3": [170, 120, 255]},
        "longform_slot_utc": "14:00",
        "youtube_category": "28",
        "live_board": "space",
    },
    "cl-history": {
        "_about": "Clone 2: history documentary explainers. AI = Groq (free tier, OpenAI-compatible).",
        "channel_name": "Chronicle Lane",
        "youtube_channel_name": "Chronicle Lane",
        "channel_handle": "chroniclelanehistory",
        "channel_tagline": "History, told straight",
        "tagline": "HISTORY, TOLD STRAIGHT",
        "outro_line": "for history, told straight",
        "niche": "history",
        "niche_audience": "adults who watch history documentaries",
        "niche_themes": "ancient Rome, ancient Egypt, the Middle Ages, empires, famous battles, lost cities, inventions that changed history",
        "topic_brief": ("Every topic must be answerable from ONE Wikipedia article about a real event, person, "
                        "place or civilisation. No living politicians, no current wars, no atrocity detail."),
        "writer_voice": "Story-driven documentary narration with a clear cause-and-effect thread.",
        "entity_hint": "empire/person/event/place name",
        "core_hashtags": "#History #Documentary #AncientHistory",
        "brand_tags": ["history", "history documentary", "ancient history", "world history",
                       "history explained", "medieval history", "civilization"],
        "visual_examples": ["Roman Colosseum", "Egyptian pyramids", "medieval castle", "illuminated manuscript",
                            "ancient map", "Greek temple ruins", "Viking ship", "old battle painting",
                            "Great Wall of China", "museum artifact"],
        "visual_default": "ancient ruins",
        "stock_provider": "commons",
        "voice": "en-GB-RyanNeural",
        "llm_provider": "groq",
        "llm_models": ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"],
        "llm_reasoning_effort": "low",
        "llm_fallback": ["ollama"],      # Groq's 200K tokens a day ran out (2026-12-05)
        "brand_colors": {"bg": [24, 18, 12], "accent": [212, 166, 82], "accent2": [176, 74, 46],
                         "accent3": [230, 214, 180]},
        "longform_slot_utc": "15:00",
        "youtube_category": "27",
        "live_board": "",
        # docs/CINEMATIC.md: the opt-in film look, this channel only
        "cinematic": {"grade": "warm_film", "vignette": True, "grain": 6, "letterbox": True,
                      "ratio": 2.39, "xfade_s": 0.9, "shots": True, "title_card_s": 3.2,
                      "title_font": "C:/Windows/Fonts/georgiab.ttf"},
    },
    "cl-world": {
        "_about": ("Clone 3: how-the-world-works explainers (geography, trade, infrastructure, energy). "
                   "AI = the self-hosted Qwen on Ollama (AAZIKO_OLLAMA_URL); OpenRouter free as fallback "
                   "because that server may go offline."),
        "channel_name": "World Mechanisms",
        "youtube_channel_name": "World Mechanisms",
        "channel_handle": "world.mechanisms",
        "channel_tagline": "How the world actually works",
        "tagline": "HOW THE WORLD WORKS",
        "outro_line": "for how the world works",
        "niche": "geography, trade and infrastructure",
        "niche_audience": "curious adults who watch geography and 'how the world works' documentaries",
        "niche_themes": ("canals and shipping lanes, ports, borders, megaprojects, energy grids, rivers and dams, "
                         "why cities are where they are, trade routes, railways"),
        "topic_brief": ("Explain WHY a place, route or system works the way it does, from ONE Wikipedia article "
                        "about a real place, structure or system. No current wars, no elections, no living "
                        "politicians, no investment or money advice."),
        "writer_voice": "Curious analyst; cause and effect, distances, sizes and costs made tangible by comparison.",
        "entity_hint": "place/route/structure name",
        "core_hashtags": "#Geography #HowTheWorldWorks #Infrastructure",
        "brand_tags": ["geography", "how the world works", "infrastructure", "megaprojects", "trade",
                       "shipping", "maps", "explained"],
        "visual_examples": ["Panama Canal locks", "container ship", "port cranes", "satellite view city",
                            "hydroelectric dam", "high speed train", "world map", "oil tanker",
                            "suspension bridge", "river delta aerial"],
        "visual_default": "world map",
        "stock_provider": "commons",
        "voice": "en-US-AvaNeural",
        "llm_provider": "ollama",
        "llm_models": ["qwen3.8:27b"],
        "llm_fallback": ["openrouter"],
        "brand_colors": {"bg": [8, 20, 26], "accent": [45, 212, 191], "accent2": [56, 189, 248],
                         "accent3": [250, 204, 21]},
        "longform_slot_utc": "16:00",
        "youtube_category": "27",
        "live_board": "",
    },
}

# Run from the repo root: python scripts/make_clone_channels.py
out = Path("channels")
out.mkdir(exist_ok=True)
for cid, ch in CHANNELS.items():
    d = {"_about": ch.pop("_about")}
    d.update(COMMON)
    d.update({k: False for k in OFF})
    d.update(ch)
    (out / f"{cid}.json").write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(cid, len(d))
