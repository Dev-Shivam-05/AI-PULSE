"""
Provider-agnostic LLM facade with retry + model fallback.

Today this routes to Google Gemini; tomorrow swap the backend via
config.LLM_PROVIDER without touching callers. Both the pipeline engine and the
intelligence brain should call THIS, not the Gemini REST endpoint directly.

Resilience (critical for unattended multi-month operation):
  * 429 / 5xx are retried with exponential backoff (honoring Retry-After).
  * If a model is unavailable/limited, we fall back across a model chain.
"""
from __future__ import annotations

import json
import os
import re
import time

import requests

from factverse import config as fv
from factverse import keyring

_RETRYABLE = {429, 500, 502, 503, 504}
# If one model is down/limited, try the next. Order = cheapest/fastest first.
# The 3.5 pair is LAST on purpose: keys created after 2026-10 get a 404 ("no longer
# available to new users") on every 2.x model, while older keys (CI's) still use them.
# A 404 fails fast in _gemini_once, so an old key never reaches these.
# growth C6 2026-12-05: a new key 404s on 2.x and the 3.5 pair can be over its daily quota;
# the "gemini-flash-latest" alias still answered. Last, so it only adds a try.
_FALLBACK_MODELS = ("gemini-2.5-flash-lite", "gemini-2.5-flash",
                    "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest")


def _strip_json(text: str | None):
    if not text:
        return None
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    m = re.search(r"[\[{][\s\S]*[\]}]", text)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            return None
    return None


def _gemini_text(parts) -> str | None:
    """The whole answer. Gemini 3.x splits one answer over several parts: reading only the
    first cut a script's JSON after 242 characters (cl-space, 2026-12-04). Thought parts are
    not the answer."""
    if not isinstance(parts, list):
        return None
    text = "".join(str(p.get("text") or "") for p in parts
                   if isinstance(p, dict) and not p.get("thought"))
    return text or None


def _gemini_once(prompt: str, model: str, temperature: float, max_tokens: int, retries: int) -> str | None:
    """Call a single Gemini model with backoff on 429/5xx. None on give-up."""
    key = fv.GEMINI_KEY
    if not key or "PASTE" in key:
        return None
    # Key goes in a header, not the URL, so it can never leak into logged URLs.
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    for attempt in range(retries):
        try:
            r = requests.post(url, json=body, headers=headers, timeout=90)
            if r.status_code in _RETRYABLE:
                ra = r.headers.get("Retry-After")
                # Cap Retry-After so one hostile/broken response can't stall an unattended run.
                wait = min(60, int(ra)) if (ra and ra.isdigit()) else min(45, (2 ** attempt) * 5)
                time.sleep(wait)
                continue
            if r.status_code >= 400:
                # Non-retryable client error (bad key, bad request): fail fast, try next model.
                print(f"   ⚠️ Gemini {model} HTTP {r.status_code}: {r.text[:200]}")
                return None
            cands = r.json().get("candidates", [])
            if not cands:
                return None
            return _gemini_text(cands[0].get("content", {}).get("parts", []))
        except requests.RequestException:
            time.sleep(min(30, (2 ** attempt) * 3))
        except Exception:
            return None
    return None


# --------------------------------------------------------------- other providers
# v3-CL (clones): each clone channel runs on its own free-tier API so one quota
# never takes down two channels. All of these speak OpenAI chat/completions; the
# key only ever goes in a header (CLAUDE.md: a token in a URL leaks into logs).
OPENAI_COMPAT = {
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY",
             ("openai/gpt-oss-120b", "qwen/qwen3.8-27b")),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
                   # free rosters move: super-120b:free was gone on 2026-12-04
                   ("nvidia/nemotron-3-ultra-550b-a55b:free",
                    "nvidia/nemotron-3.5-lightning:free")),
    "cerebras": ("https://api.cerebras.ai/v1", "CEREBRAS_API_KEY", ("gpt-oss-120b",)),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY", ("mistral-small-latest",)),
    "deepseek": ("https://api.deepseek.com", "DEEPSEEK_API_KEY", ("deepseek-chat",)),
}
# The shared Ollama server (CLAUDE.md "Shared resources"): native /api/chat, Bearer key.
OLLAMA_URL_ENV, OLLAMA_KEY_ENV = "AAZIKO_OLLAMA_URL", "AAZIKO_OLLAMA_API_KEY"
OLLAMA_MODELS = ("qwen3.8:27b",)
_TIMEOUT = (10, 180)            # connect, read; a 27B local model needs the long read


def _clean_text(text) -> str | None:
    """Reasoning models may emit a <think> block before the answer; callers want the answer."""
    if not text:
        return None
    s = re.sub(r"<think>[\s\S]*?</think>", "", str(text), flags=re.I).strip()
    return s or None


def _hopeless(retry_after, text) -> bool:
    """PURE. A 429 that no short wait can clear (Groq: tokens per day; request too large)."""
    ra = str(retry_after or "")
    return (ra.isdigit() and int(ra) > 120) or "Request too large" in str(text or "")


# a backstop only: each switch benches a key, so a pool runs dry long before this
_MAX_KEY_SWITCHES = 16


def _post(url: str, body: dict, headers: dict, retries: int, label: str, rotate=None):
    """POST with backoff on 429/5xx; the parsed JSON or None. Never raises.

    `rotate(retry_after, text)` (optional) is asked first on a 429: it benches the key that
    got it and returns headers carrying the next free key, or None when there is none —
    then the 429 is handled exactly as without rotation. A switch to another key does not
    use up an attempt; the pool is finite because every switch benches a key."""
    attempt, switches = 0, 0
    while attempt < retries:
        try:
            r = requests.post(url, json=body, headers=headers, timeout=_TIMEOUT)
            if r.status_code == 429 and rotate is not None and switches < _MAX_KEY_SWITCHES:
                nh = rotate(r.headers.get("Retry-After"), r.text)
                if nh:
                    switches += 1
                    # keys are named by nothing at all here: the log line must not identify one
                    print(f"   ↻ {label} HTTP 429 — trying the next API key")
                    headers = nh
                    continue
            if r.status_code in _RETRYABLE:
                ra = r.headers.get("Retry-After")
                if r.status_code == 429 and _hopeless(ra, r.text):
                    # a spent daily quota or an oversized request: waiting a minute cannot
                    # help, and the next model or provider in the chain can answer now
                    print(f"   ⚠️ {label} HTTP 429 (quota or size limit) — trying the next one")
                    return None
                wait = min(60, int(ra)) if (ra and ra.isdigit()) else min(45, (2 ** attempt) * 5)
                time.sleep(wait)
                attempt += 1
                continue
            if r.status_code >= 400:
                # r.text is the provider's error body; the URL and key are never printed
                print(f"   ⚠️ {label} HTTP {r.status_code}: {r.text[:200]}")
                return None
            return r.json()
        except requests.RequestException as exc:
            # requests quotes the URL in its message: print the class only
            print(f"   ⚠️ {label} {type(exc).__name__}")
            time.sleep(min(30, (2 ** attempt) * 3))
            attempt += 1
        except Exception:
            return None
    return None


def _openai_once(provider: str, prompt: str, model: str, temperature: float,
                 max_tokens: int, retries: int) -> str | None:
    base, key_env, _ = OPENAI_COMPAT[provider]
    if provider == globals()["provider"]():
        # a channel may re-point ITS provider (e.g. a proxy); a fallback keeps its defaults
        base = str(fv.setting("llm_base_url", "") or base)
        key_env = str(fv.setting("llm_key_env", "") or key_env)
    base = base.rstrip("/")
    # `<key_env>S` (GROQ_API_KEYS) may hold several keys; with only `<key_env>` set this is
    # that key, every time — the single-key behaviour is unchanged (factverse/keyring.py)
    key = keyring.next_key(key_env, model)
    if not key:
        return None

    def _rotate(retry_after, text):
        # an oversized request is too large for every key: no switch, today's path
        nonlocal key
        if "Request too large" in str(text or ""):
            return None
        keyring.cool(key_env, key, model, keyring.cool_seconds(retry_after, text))
        nxt = keyring.next_free(key_env, model)
        if not nxt or nxt == key:
            return None
        key = nxt
        return {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}

    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature, "max_tokens": max_tokens}
    # reasoning models (gpt-oss, qwen3) think before answering; a channel may cap it
    # ("low" for gpt-oss on Groq, "none" for qwen) — unset = the provider's default
    effort = str(fv.setting("llm_reasoning_effort", "") or "").strip()
    if effort and provider == globals()["provider"]():
        body["reasoning_effort"] = effort
    d = _post(f"{base}/chat/completions", body,
              {"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
              retries, f"{provider} {model}",
              rotate=_rotate if keyring.size(key_env) > 1 else None)
    try:
        return _clean_text(d["choices"][0]["message"]["content"]) if d else None
    except (KeyError, IndexError, TypeError):
        return None


def _ollama_once(prompt: str, model: str, temperature: float, max_tokens: int,
                 retries: int) -> str | None:
    url = os.environ.get(OLLAMA_URL_ENV, "").strip().rstrip("/")
    if not url.startswith("http"):
        return None
    key = os.environ.get(OLLAMA_KEY_ENV, "").strip()
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    # think=False: the qwen3.8 build reasons by default, which costs minutes per script
    body = {"model": model, "stream": False, "think": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": temperature, "num_predict": max_tokens,
                        "num_ctx": 16384}}
    d = _post(f"{url}/api/chat", body, headers, retries, f"ollama {model}")
    try:
        return _clean_text(d["message"]["content"]) if d else None
    except (KeyError, TypeError):
        return None


def provider() -> str:
    return str(fv.setting("llm_provider", "gemini") or "gemini").strip().lower()


def _chain() -> list[str]:
    """The channel's provider first, then its optional `llm_fallback` providers."""
    out = [provider()]
    extra = fv.setting("llm_fallback", [])
    if isinstance(extra, str):
        extra = [x for x in extra.split(",")]
    for p in extra if isinstance(extra, list) else []:
        p = str(p).strip().lower()
        if p and p not in out:
            out.append(p)
    return out


def _models_for(prov: str, model: str | None) -> list[str]:
    """Callers name Gemini models (gates use flash-lite); another provider ignores those
    and uses its own list — `llm_models` from the channel config, else the defaults."""
    if prov == "gemini":
        ms = [model] if model else []
        return ms + [m for m in _FALLBACK_MODELS if m not in ms]
    cfg = fv.setting("llm_models", None) if prov == provider() else None
    if isinstance(cfg, str):
        cfg = [m.strip() for m in cfg.split(",") if m.strip()]
    own = list(cfg) if isinstance(cfg, list) and cfg else list(
        OLLAMA_MODELS if prov == "ollama" else OPENAI_COMPAT.get(prov, ("", "", ()))[2])
    if model and not model.startswith("gemini") and model not in own:
        own.insert(0, model)
    return [m for m in own if m]


def _once(prov: str, prompt: str, model: str, temperature: float, max_tokens: int,
          retries: int) -> str | None:
    if prov == "gemini":
        return _gemini_once(prompt, model, temperature, max_tokens, retries)
    if prov == "ollama":
        return _ollama_once(prompt, model, temperature, max_tokens, retries)
    if prov in OPENAI_COMPAT:
        return _openai_once(prov, prompt, model, temperature, max_tokens, retries)
    return None


def generate(
    prompt: str,
    *,
    model: str | None = None,
    temperature: float = 0.85,
    max_tokens: int = 8192,
    retries: int = 3,
) -> str | None:
    """Return raw text from the configured LLM (with model fallback), or None."""
    for prov in _chain():
        for m in _models_for(prov, model):
            out = _once(prov, prompt, m, temperature, max_tokens, retries)
            if out:
                return out
    return None


def generate_exact(prompt: str, model: str, *, temperature: float = 0.7,
                   max_tokens: int = 1024, retries: int = 2) -> str | None:
    """ONE named model, no fallback chain — for callers that must say which model
    answered (a debate seat's name is on screen; generate() may silently switch)."""
    return _gemini_once(prompt, model, temperature, max_tokens, retries)


def generate_json(prompt: str, **kw):
    """Generate and parse the first JSON object/array found in the response."""
    return _strip_json(generate(prompt, **kw))
