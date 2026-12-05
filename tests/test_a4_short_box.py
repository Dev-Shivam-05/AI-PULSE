"""A6: Short captions sit in A5's dark box, drawn as one run on its own layer."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "growth"))
sys.path.insert(0, str(ROOT / "growth" / "a4_shorts"))

import explainer_a3 as ex  # noqa: E402
import make_short_a4 as ms  # noqa: E402


def _style(head: str, name: str) -> list:
    return next(ln for ln in head.splitlines() if ln.startswith(f"Style: {name},")).split(",")


def test_short_captions_use_the_long_videos_dark_box(monkeypatch):
    monkeypatch.setattr(ms, "width", lambda text, size: len(text) * 10)   # no font file in CI
    words = [{"w": "Water", "s": 1.0, "e": 1.4}, {"w": "towers", "s": 1.4, "e": 1.9}]
    ass = ms.build_ass(words, 1.0, 5.0, "Why so tall?")
    box, long_box = _style(ass, "CapBox"), _style(ex.ASS_HEAD, "Cap")
    assert [box[i] for i in (5, 6, 15, 16, 17)] == [long_box[i] for i in (5, 6, 15, 16, 17)]
    boxes = [ln for ln in ass.splitlines() if ",CapBox," in ln]
    assert len(boxes) == 2                                  # one per highlighted word
    # invisible text and no colour change on the box layer, so it stays a single box
    assert all(ln.endswith("\\1a&HFF&}Water towers") and "\\c&" not in ln for ln in boxes)
