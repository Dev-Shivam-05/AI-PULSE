"""Groq multi-key rotation (factverse/keyring.py): GROQ_API_KEYS + the old GROQ_API_KEY,
round-robin per call, a 429 benches that key for that model and the next free key answers
in the same call. Only GROQ_API_KEY set = exactly the old single-key behaviour.
Tests never touch the network: requests.post is stubbed as the consumer sees it."""
import pytest

from factverse import debate as dbt
from factverse import keyring
from factverse import llm

GK_MODEL = "openai/gpt-oss-120b"


@pytest.fixture(autouse=True)
def _gk_clean(monkeypatch):
    for name in ("GROQ_API_KEY", "GROQ_API_KEYS", "LLM_KEY_ENV", "LLM_BASE_URL",
                 "LLM_REASONING_EFFORT", "LLM_MODELS", "LLM_FALLBACK"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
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


# ------------------------------------------------------------------ llm.py
def test_only_groq_api_key_behaves_as_before(monkeypatch):
    """One key: every call uses it, and a short 429 sleeps and retries on the SAME key."""
    monkeypatch.setenv("GROQ_API_KEY", "only")
    seen, sleeps, n = [], [], {"i": 0}
    monkeypatch.setattr(llm.time, "sleep", lambda s: sleeps.append(s))

    def answer():
        n["i"] += 1
        return _GkResp(429, headers={"Retry-After": "7"}, text="TPM") if n["i"] == 1 else _gk_ok("hi")
    monkeypatch.setattr(llm.requests, "post", _gk_post({"*": answer}, seen))
    assert llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 3) == "hi"
    assert [k for _, k, _ in seen] == ["only", "only"] and sleeps == [7]


def test_round_robin_each_call_starts_at_the_next_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "a,b,c")
    seen = []
    monkeypatch.setattr(llm.requests, "post", _gk_post({"*": _gk_ok}, seen))
    for _ in range(4):
        assert llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 3) == "ok"
    assert [k for _, k, _ in seen] == ["a", "b", "c", "a"]


def test_429_benches_that_key_for_that_model_and_the_next_key_answers_now(monkeypatch, capsys):
    monkeypatch.setenv("GROQ_API_KEYS", "a,b,c")
    seen, sleeps = [], []
    monkeypatch.setattr(llm.time, "sleep", lambda s: sleeps.append(s))
    table = {"a": lambda: _GkResp(429, headers={"Retry-After": "30"}, text="tokens per minute"),
             "*": lambda: _gk_ok("from other")}
    monkeypatch.setattr(llm.requests, "post", _gk_post(table, seen))
    assert llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 1) == "from other"
    assert [k for _, k, _ in seen] == ["a", "b"] and sleeps == []   # no wait, retries=1 kept
    seen.clear()
    for _ in range(3):
        llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 1)
    assert "a" not in [k for _, k, _ in seen]                        # a cools for gpt-oss ...
    assert keyring._until("GROQ_API_KEY", GK_MODEL, "a") > 0
    assert keyring._until("GROQ_API_KEY", "qwen/qwen3.8-27b", "a") == 0  # ... not for qwen
    out = capsys.readouterr().out
    assert "next API key" in out and "Bearer" not in out


def test_daily_429_falls_through_to_the_next_key_then_today_s_path_when_all_spent(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "a,b")
    seen, sleeps = [], []
    monkeypatch.setattr(llm.time, "sleep", lambda s: sleeps.append(s))
    tpd = lambda: _GkResp(429, text="Rate limit reached on tokens per day (TPD): Limit 200000")  # noqa: E731
    monkeypatch.setattr(llm.requests, "post", _gk_post({"*": tpd}, seen))
    # both keys spent: a -> b, then b takes today's 429 path (sleep + retry, same key)
    assert llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 2) is None
    assert [k for _, k, _ in seen][:2] == ["a", "b"]
    assert keyring.next_free("GROQ_API_KEY", GK_MODEL) == ""         # both benched >= 600 s
    seen.clear()
    # all cooling: a call still goes out (today's behaviour), and does not hop keys
    hopeless = lambda: _GkResp(429, headers={"Retry-After": "3600"}, text="TPD")  # noqa: E731
    monkeypatch.setattr(llm.requests, "post", _gk_post({"*": hopeless}, seen))
    assert llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 3) is None
    assert len(seen) == 1


def test_request_too_large_never_switches_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "a,b")
    seen = []
    big = lambda: _GkResp(429, text="Request too large for model")  # noqa: E731
    monkeypatch.setattr(llm.requests, "post", _gk_post({"*": big}, seen))
    assert llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 3) is None
    assert len(seen) == 1
    assert keyring.next_free("GROQ_API_KEY", GK_MODEL) != ""         # nobody benched


def test_keys_go_only_in_the_authorization_header(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "SECRET-ONE,SECRET-TWO")
    seen = []
    table = {"SECRET-ONE": lambda: _GkResp(429, headers={"Retry-After": "9"}), "*": _gk_ok}
    monkeypatch.setattr(llm.requests, "post", _gk_post(table, seen))
    assert llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 2) == "ok"
    assert all("SECRET" not in url for url, _, _ in seen)


def test_a_channel_s_llm_key_env_rotates_its_own_list(monkeypatch):
    monkeypatch.setenv("LLM_KEY_ENV", "CH_GROQ_KEY")
    monkeypatch.setenv("CH_GROQ_KEYS", "x,y")
    monkeypatch.setenv("GROQ_API_KEY", "not-this-one")
    seen = []
    monkeypatch.setattr(llm.requests, "post", _gk_post({"*": _gk_ok}, seen))
    llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 1)
    llm._openai_once("groq", "p", GK_MODEL, 0.5, 100, 1)
    assert [k for _, k, _ in seen] == ["x", "y"]


def test_a_rotate_hook_that_raises_costs_one_call_not_the_run(monkeypatch):
    seen = []
    monkeypatch.setattr(llm.requests, "post",
                        _gk_post({"*": lambda: _GkResp(429, text="x")}, seen))

    def boom(ra, text):
        raise RuntimeError("no")
    assert llm._post("https://x.test/v1", {}, {"Authorization": "Bearer k"}, 3, "t",
                     rotate=boom) is None


def test_generate_reaches_the_next_key_through_the_whole_facade(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEYS", "a,b")
    monkeypatch.setenv("LLM_MODELS", GK_MODEL)
    seen = []
    table = {"a": lambda: _GkResp(429, text="tokens per day (TPD)"), "*": lambda: _gk_ok("b says hi")}
    monkeypatch.setattr(llm.requests, "post", _gk_post(table, seen))
    assert llm.generate("x") == "b says hi"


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
