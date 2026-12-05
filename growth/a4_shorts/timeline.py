"""A4: global sentence timeline of an A3 long video (seconds in the final mp4).

The final mp4 is: ch00 speech, then for each later chapter a 3.2 s silent card + its speech,
then a 5 s end card (growth/explainer_a3.py stage_mix). Kokoro wrote per-sentence timings
per chapter (audio/chNN.json), so the global time of a sentence is exact - no ASR needed.

usage: timeline.py <slug> [<slug> ...]  -> E:/a3work/a4_shorts/<slug>.timeline.json + .txt
"""
import json
import subprocess
import sys
from pathlib import Path

CARD_S = 3.2
ROOT = Path("E:/a3work")
OUT = ROOT / "a4_shorts"


def dur(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                        "default=nw=1:nk=1", str(p)], capture_output=True, text=True)
    return float(r.stdout.strip())


def timeline(slug: str) -> list[dict]:
    work = ROOT / slug
    plan = json.loads((work / "plan.json").read_text(encoding="utf-8"))
    out, t = [], 0.0
    for i, ch in enumerate(plan["chapters"]):
        off = t + (0.0 if i == 0 else CARD_S)
        for k, s in enumerate(json.loads((work / "audio" / f"ch{i:02d}.json").read_text(encoding="utf-8"))):
            out.append({"ch": i, "k": k, "para": s.get("para"), "text": s["text"],
                        "s": round(off + s["start"], 3), "e": round(off + s["end"], 3)})
        t = off + dur(work / "audio" / f"ch{i:02d}.wav")
    return out


if __name__ == "__main__":
    for slug in sys.argv[1:]:
        tl = timeline(slug)
        (OUT / f"{slug}.timeline.json").write_text(json.dumps(tl, indent=1), encoding="utf-8")
        lines = [f"{x['ch']}.{x['k']:02d} [{x['s']:7.2f}-{x['e']:7.2f}] {x['text']}" for x in tl]
        (OUT / f"{slug}.timeline.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(slug, len(tl), "sentences, last ends", tl[-1]["e"])
