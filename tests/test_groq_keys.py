"""Groq multi-key rotation (factverse/keyring.py, the same file as in the clones tree):
GROQ_API_KEYS + the old GROQ_API_KEY, round-robin per call; in debate.py a 429 benches that
key for that model and the seat retries ONCE on the next free key. Only GROQ_API_KEY set =
exactly the old single-key behaviour.
Tests never touch the network: requests.post is stubbed as the consumer sees it."""
import pytest

from factverse import debate as dbt
from factverse import keyring

GK_MODEL = "openai/gpt-oss-120b"


@pytest.fixture(autouse=True)
def _gk_clean(monkeypatch):
    for name in ("GROQ_API_KEY", "GROQ_API_KEYS"):
        monkeypatch.delenv(name, raising=False)
    keyring.reset()
    yield
    keyring.reset()


class _GkResp:
    def __init__(self, code, body=None, headers=None, text=""):
        self.status_code, self._b = code, body or {}
        self.headers, self.text = headers or {}, text

    def json(self):
        return self._b


def _gk_ok(content="ok"):
    return _GkResp(200, {"choices": [{"message": {"content": content}}]})


def _gk_post(table, seen):
    """A requests.post stub answering per key (from the Authorization header)."""
    def post(url, json=None, headers=None, timeout=None):
        key = headers["Authorization"].replace("Bearer ", "")
        seen.append((url, key, json.get("model")))
        f = table.get(key) or table["*"]
        return f()
    return post


# ------------------------------------------------------------------ keyring (pure)
def test_keys_list_then_single_key_joins_dupes_and_blanks_dropped(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", " kA, kB ,,kA \n kD")
    monkeypatch.setenv("GROQ_API_KEY", "kC")
    assert keyring.keys("GROQ_API_KEY") == ["kA", "kB", "kD", "kC"]
    monkeypatch.setenv("GROQ_API_KEY", "kB")
    assert keyring.keys("GROQ_API_KEY") == ["kA", "kB", "kD"]
    monkeypatch.delenv("GROQ_API_KEYS")
    assert keyring.keys("GROQ_API_KEY") == ["kB"]
    monkeypatch.delenv("GROQ_API_KEY")
    assert keyring.keys("GROQ_API_KEY") == [] and keyring.next_key("GROQ_API_KEY") == ""


def test_single_key_is_returned_every_time_even_while_cooling(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", " only ")
    keyring.cool("GROQ_API_KEY", "only", GK_MODEL, 3600)
    assert [keyring.next_key("GROQ_API_KEY", GK_MODEL) for _ in range(3)] == ["only"] * 3
    assert keyring.next_free("GROQ_API_KEY", GK_MODEL) == ""


def test_cool_seconds_retry_after_try_again_default_daily_floor_and_cap():
    assert keyring.cool_seconds("30", "tokens per minute (TPM)") == 30
    assert keyring.cool_seconds(None, "") == 60
    assert keyring.cool_seconds("abc", "") == 60
    assert keyring.cool_seconds(None, "Please try again in 2m3.5s.") == pytest.approx(123.5)
    assert keyring.cool_seconds(None, "Please try again in 500ms") == pytest.approx(0.5)
    assert keyring.cool_seconds("5", "on tokens per day (TPD): Limit 200000") == 600
    assert keyring.cool_seconds("7200", "tokens per day (TPD)") == 7200
    assert keyring.cool_seconds("999999999", "tokens per day (TPD)") == 24 * 3600
    assert keyring.cool_seconds("999999999", "") == 24 * 3600


def test_keyring_is_fail_soft():
    keyring.cool("GROQ_API_KEY", "k", GK_MODEL, "not a number")     # swallowed
    keyring.cool("GROQ_API_KEY", "", GK_MODEL, 10)
    assert isinstance(keyring.cool_seconds(object(), object()), float)
    assert keyring.next_key("NO_SUCH_ENV_XYZ") == ""


def test_state_never_holds_a_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "SECRET-AAA,SECRET-BBB")
    keyring.cool("GROQ_API_KEY", "SECRET-AAA", GK_MODEL, 60)
    assert "SECRET" not in repr(keyring._cool) + repr(keyring._cursor)


# ------------------------------------------------------------------ debate.py
def test_debate_key_rotates_and_panel_accepts_the_list_alone(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "d1,d2")
    assert [dbt._key("groq", "m") for _ in range(3)] == ["d1", "d2", "d1"]
    monkeypatch.setattr(dbt.fv, "setting", lambda n, d=None: (
        [{"name": "A", "lab": "L", "provider": "groq", "model": "a"}] if n == "debate_panel" else d))
    assert [s["name"] for s in dbt.panel()] == ["A"]


def test_debate_429_retries_once_on_the_next_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "d1,d2,d3")
    seen = []
    table = {"d1": lambda: _GkResp(429, headers={"Retry-After": "20"}, text="TPM"),
             "*": lambda: _GkResp(200, {"model": "m-served",
                                        "choices": [{"message": {"content": "YES because."}}]})}
    monkeypatch.setattr(dbt.requests, "post", _gk_post(table, seen))
    seat = {"name": "GPT-OSS", "lab": "OpenAI", "provider": "groq", "model": "m"}
    assert dbt._chat(seat, "Q?", 100) == ("YES because.", "m-served")
    assert [k for _, k, _ in seen] == ["d1", "d2"]
    # every key 429: exactly one retry, then the seat is skipped as before
    seen.clear()
    keyring.reset()
    monkeypatch.setattr(dbt.requests, "post",
                        _gk_post({"*": lambda: _GkResp(429, text="TPM")}, seen))
    assert dbt._chat(seat, "Q?", 100) == (None, "HTTP 429")
    assert len(seen) == 2 and all("d1" not in url and "d2" not in url for url, _, _ in seen)


def test_debate_single_key_429_is_not_retried(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "solo")
    seen = []
    monkeypatch.setattr(dbt.requests, "post",
                        _gk_post({"*": lambda: _GkResp(429, text="TPM")}, seen))
    seat = {"name": "GPT-OSS", "lab": "OpenAI", "provider": "groq", "model": "m"}
    assert dbt._chat(seat, "Q?", 100) == (None, "HTTP 429")
    assert [k for _, k, _ in seen] == ["solo"]
