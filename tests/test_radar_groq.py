"""growth C8: Radar Live narration asks the Groq key pool first, Gemini as fallback.
No network: the HTTP post and the model calls are stubbed as the consumer sees them."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factverse import keyring, llm  # noqa: E402
from factverse import radar as rd  # noqa: E402

FACTS = ["1,000 stars on GitHub", "created 10 days ago"]
README = "README " * 60
GOOD = ("Groqtool is a small open source library for turning notes into structured tasks. "
        "It reads a plain text file, finds the action items, and writes them back as a "
        "checklist you can import into most task apps. The project has 1,000 stars on "
        "GitHub and was created 10 days ago, so it is still young, but the README shows "
        "a clear install line and a short example. It runs locally, needs no account, "
        "and the author says it works on Windows, macOS and Linux. If you keep meeting "
        "notes in text files, this is a quick way to see what you promised to do.")
TOOL = {"id": "gh:a/groqtool", "kind": "github", "name": "groqtool", "owner": "a",
        "url": "https://github.com/a/groqtool", "desc": "notes to tasks", "stars": 1000,
        "age_days": 10, "velocity": 100, "language": "Python", "license": "MIT"}


@pytest.fixture(autouse=True)
def _clean_pool(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEYS", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    keyring.reset()
    yield
    keyring.reset()


class _Resp:
    def __init__(self, status, body=None, headers=None, text=""):
        self.status_code, self._body = status, body or {}
        self.headers, self.text = headers or {}, text

    def json(self):
        return self._body


def _answer(content):
    return _Resp(200, {"choices": [{"message": {"content": content}}]})


def test_groq_is_asked_first_with_the_same_prompt_and_gates(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "k1,k2")
    monkeypatch.setattr(rd.fv, "GEMINI_KEY", "g")
    asked = []
    monkeypatch.setattr(rd.llm, "groq_json",
                        lambda p, m, **k: asked.append(("groq", m, k)) or {"narration": GOOD})
    monkeypatch.setattr(rd.llm, "generate_json",
                        lambda p, **k: asked.append(("gemini",)) or {"narration": GOOD})
    got = rd.llm_spotlight(TOOL, FACTS, README)
    assert got["narration"] == GOOD and got["provider"] == "groq"
    assert [a[0] for a in asked] == ["groq"]                     # Gemini never called
    assert asked[0][1] == rd.GROQ_NARRATION_MODEL == "openai/gpt-oss-120b"
    assert asked[0][2]["max_tokens"] == 2048
    assert rd.llm_available()


def test_gemini_is_the_fallback_when_groq_fails_or_breaks_the_gate(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "k1")
    monkeypatch.setattr(rd.fv, "GEMINI_KEY", "g")
    monkeypatch.setattr(rd.llm, "generate_json", lambda p, **k: {"narration": GOOD})
    for bad in (None, {"narration": GOOD.replace("10 days", "77 days")}, ["x"]):
        monkeypatch.setattr(rd.llm, "groq_json", lambda p, m, **k: bad)
        got = rd.llm_spotlight(TOOL, FACTS, README)
        assert got["provider"] == "gemini" and got["narration"] == GOOD

    def boom(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(rd.llm, "groq_json", boom)
    assert rd.llm_spotlight(TOOL, FACTS, README)["provider"] == "gemini"


def test_groq_alone_works_without_a_gemini_key_and_nothing_means_template(monkeypatch):
    monkeypatch.setattr(rd.fv, "GEMINI_KEY", "")
    monkeypatch.setattr(rd.llm, "groq_json", lambda p, m, **k: {"narration": GOOD})
    assert not rd.llm_available() and rd.llm_spotlight(TOOL, FACTS, README) is None
    monkeypatch.setenv("GROQ_API_KEY", "only")
    assert rd.llm_available()
    assert rd.llm_spotlight(TOOL, FACTS, README)["provider"] == "groq"


def test_groq_generate_rotates_past_a_429_and_benches_that_key_for_the_model():
    import os
    os.environ["GROQ_API_KEYS"] = "k1,k2"
    try:
        calls = []

        def post(url, json=None, headers=None, timeout=None):
            calls.append((headers["Authorization"], json["model"], timeout))
            if len(calls) == 1:
                return _Resp(429, headers={"Retry-After": "120"}, text="rate limit")
            return _answer('<think>plan</think>{"narration": "hi"}')
        assert llm.groq_json("p", "m1", post=post, timeout=20) == {"narration": "hi"}
        assert [c[0] for c in calls] == ["Bearer k1", "Bearer k2"]
        assert all(c[1] == "m1" and c[2] == 20 for c in calls)
        assert keyring.next_free("GROQ_API_KEY", "m1") == "k2"     # k1 cooling for m1
        assert keyring.next_free("GROQ_API_KEY", "m2") in ("k1", "k2")  # not for m2
    finally:
        os.environ.pop("GROQ_API_KEYS", None)


def test_groq_generate_is_fail_soft_and_never_puts_the_key_in_the_url(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "secret-key")
    seen = []

    def post(url, **k):
        seen.append(url)
        return _Resp(500)
    assert llm.groq_generate("p", "m", post=post) is None
    assert "secret-key" not in seen[0] and seen[0] == llm.GROQ_URL

    def raises(url, **k):
        raise llm.requests.ConnectionError(f"Max retries exceeded with url: {url}")
    assert llm.groq_generate("p", "m", post=raises) is None
    assert llm.groq_generate("p", "m", post=lambda u, **k: _Resp(200, {"choices": []})) is None
    monkeypatch.delenv("GROQ_API_KEY")
    assert llm.groq_generate("p", "m", post=post) is None and not llm.groq_available()
