"""A2 Track 2: pure parts of scripts/benchmark_8gb.py (no GPU, no subprocess)."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "benchmark_8gb", Path(__file__).resolve().parent.parent / "scripts" / "benchmark_8gb.py")
bm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bm)

_A2_GPU = {"name": "RTX 3070 Ti", "driver": "1", "total_mib": 8192, "used_mib": 6144, "free_mib": 2048}


def test_preflight_refuses_a_crowded_gpu():
    reasons = bm.preflight(5.5, _A2_GPU, 10.0)
    assert len(reasons) == 1 and "free VRAM 2.0 GB < 5.5 GB" in reasons[0]


def test_preflight_refuses_low_commit_and_missing_gpu():
    reasons = bm.preflight(1.0, {}, 2.0)
    assert any("no NVIDIA GPU" in r for r in reasons) and any("free commit" in r for r in reasons)


def test_preflight_go():
    gpu = dict(_A2_GPU, used_mib=500, free_mib=7692)
    assert bm.preflight(7.0, gpu, 8.0) == []


def test_worker_env_has_no_credentials():
    env = {"PATH": "x", "YT_STREAM_KEY": "s", "GEMINI_API_KEY": "k", "GROQ_API_KEYS": "k",
           "AAZIKO_OLLAMA_API_KEY": "k", "SYSTEMROOT": "C:/Windows", "GH_TOKEN": "t"}
    assert set(bm.clean_env(env)) == {"PATH", "SYSTEMROOT"}


def test_wer_and_summary():
    assert bm.wer("the quick brown fox", "the quick brown fox") == 0.0
    assert abs(bm.wer("the quick brown fox", "the quack brown") - 0.5) < 1e-9
    assert bm.summarize([3.0, 1.0, 2.0]) == {"median": 2.0, "min": 1.0, "max": 3.0}
    assert bm.summarize([]) == {"median": None, "min": None, "max": None}
