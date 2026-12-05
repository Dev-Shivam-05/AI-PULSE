"""A4: write upload_plan.json (the format of AI-PULSE-clones/temp/c8_upload_short.py) from picks.json.

Slots: one Short per channel per day, the day AFTER its long publishes (so the link in the
description is live), at the C8 Short hours - cl-space 04:00Z, cl-history 04:30Z,
cl-world 05:00Z - never the hour of a long (14:00/15:00/16:00Z) or of the runner's 01:30Z Shorts.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
A3 = Path("E:/a3work")
HOUR = {"cl-space": "04:00", "cl-history": "04:30", "cl-world": "05:00"}
# slug -> Short publish date (day after its long; longs from docs/director-report-A3.md)
DAYS = {
    "black_holes_form": "2026-12-07", "pluto_not_planet": "2026-12-10", "venus_fix": "2026-12-12",
    "pyramids_built": "2026-12-07", "rome_fell": "2026-12-10", "antikythera_fix": "2026-12-12",
    "aqueducts_fix": "2026-12-14",
    "dam_electricity": "2026-12-07", "panama_canal_works": "2026-12-10", "stlawrence_fix": "2026-12-12",
    "corinth_fix": "2026-12-14",
    "jupiter_fix": "2026-12-14",
    # A6: Shorts from A5's Wed 16 Dec longs
    "moon_form": "2026-12-17", "great_wall_built": "2026-12-17", "water_to_house": "2026-12-17",
}
DISCLOSURE = ("Narration: AI voice (Kokoro-82M). Researched and drafted with AI assistance; every "
              "factual sentence was checked against two independent sources.")


def main():
    picks = json.loads((HERE / "picks.json").read_text(encoding="utf-8"))
    plan = {}
    for slug, day in DAYS.items():
        up = json.loads((A3 / slug / "upload.json").read_text(encoding="utf-8"))
        p = picks[slug]
        ch = up["channel"]
        assert up.get("video_id") and up["publish_at"][:10] < day, slug
        plan[slug] = {
            "channel": ch, "long_id": up["video_id"],
            "file": str(HERE / f"{slug}_short.mp4").replace("\\", "/"),
            "publish_at": f"{day}T{HOUR[ch]}:00Z",
            "title": p["title"], "intro": p["intro"] + "\n\n" + DISCLOSURE,
            "tags": p["tags"], "hashtags": p["hashtags"],
        }
    (HERE / "upload_plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    for k, v in plan.items():
        print(v["channel"], v["publish_at"], k, v["long_id"], v["title"])


if __name__ == "__main__":
    main()
