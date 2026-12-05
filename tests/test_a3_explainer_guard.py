"""A3 memory guard: a heavy child must not start without commit headroom and must be killed
when free commit falls under the stop line (owner rule after the 2026-12-06 WinError 1455 crash)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "growth"))
import explainer_a3 as ex  # noqa: E402


def test_heavy_job_does_not_start_without_headroom(monkeypatch):
    monkeypatch.setattr(ex, "free_commit_gb", lambda: 4.0)
    monkeypatch.setattr(ex, "c_free_gb", lambda: 50.0)
    with pytest.raises(SystemExit, match="no headroom"):
        ex.wait_for_headroom(wait_s=0)


def test_heavy_job_does_not_start_when_c_is_nearly_full(monkeypatch):
    monkeypatch.setattr(ex, "free_commit_gb", lambda: 20.0)
    monkeypatch.setattr(ex, "c_free_gb", lambda: 2.5)
    with pytest.raises(SystemExit, match="C: 2.5"):
        ex.wait_for_headroom(wait_s=0)


def test_running_job_is_killed_below_stop_line(monkeypatch):
    reads = iter([20.0] + [1.0] * 1000)     # headroom at start, then commit collapses
    monkeypatch.setattr(ex, "free_commit_gb", lambda: next(reads))
    monkeypatch.setattr(ex, "c_free_gb", lambda: 50.0)
    with pytest.raises(SystemExit, match="free commit 1.0"):
        ex.run([sys.executable, "-c", "import time; time.sleep(30)"])


def test_ffprobe_is_not_gated(monkeypatch):
    monkeypatch.setattr(ex, "free_commit_gb", lambda: 0.5)
    called = {}
    monkeypatch.setattr(ex.subprocess, "run", lambda cmd, **kw: called.setdefault("cmd", cmd))
    ex.run(["ffprobe", "-version"])
    assert called["cmd"][0] == "ffprobe"


def test_captions_sit_in_a_dark_box():
    """A5: captions use an opaque-box style (BorderStyle 3) with a mostly opaque dark box, so
    white text stays readable over white or light grey stills."""
    style = next(ln for ln in ex.ASS_HEAD.splitlines() if ln.startswith("Style: Cap,"))
    f = style.split(",")
    assert f[15] == "3"                                    # BorderStyle: opaque box
    alpha = int(f[5][2:4], 16)                             # OutlineColour &HAABBGGRR = the box
    assert f[5].endswith("000000") and alpha <= 0x50       # black, at least ~69 percent opaque


def test_voice_respelling_is_whole_word_and_leaves_other_words():
    """A5: pinyin respelled for the voice only - "Qi" must not hit "Qin", and plain English
    words that contain a key are left alone."""
    import explainer_kokoro as kk
    say = {"Qin": "Chin", "Qi": "Chee", "Xiongnu": "Shyong-noo"}
    assert kk.spoken("The state of Qi fell to Qin.", say) == "The state of Chee fell to Chin."
    assert kk.spoken("Qin's walls faced the Xiongnu, quietly.", say) == "Chin's walls faced the Shyong-noo, quietly."
    assert kk.spoken("Qingdao and Qiang are untouched.", say) == "Qingdao and Qiang are untouched."
