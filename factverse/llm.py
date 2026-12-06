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
import re
import time

import requests

from factverse import config as fv

_RETRYABLE = {429, 500, 502, 503, 504}
# If one model is down/limited, try the next. Order = cheapest/fastest first.
# The 3.5 pair is LAST on purpose: keys created after 2026-10 get a 404 ("no longer
# available to new users") on every 2.x model, while older keys (CI's) still use them.
# A 404 fails fast in _gemini_once, so an old key never reaches these.
# growth C6 2026-12-05: on this PC's (new) key the 3.5 pair was over its daily quota and every
# 2.x model 404s, so Radar Live fell back to template narration all morning; the
# "gemini-flash-latest" alias still answered (separate quota). Last, so it only adds a try.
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
            parts = cands[0].get("content", {}).get("parts", [])
            return parts[0].get("text") if parts else None
        except requests.RequestException:
            time.sleep(min(30, (2 ** attempt) * 3))
        except Exception:
            return None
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
    # provider switch point (only gemini implemented today)
    models: list[str] = []
    if model:
        models.append(model)
    for m in _FALLBACK_MODELS:
        if m not in models:
            models.append(m)
    for m in models:
        out = _gemini_once(prompt, m, temperature, max_tokens, retries)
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


# ------------------------------------------------------------------ Groq (key pool)
# growth C8 2026-12-05: Radar Live's narration asks Groq first because this PC's Gemini key
# answered only on gemini-flash-latest at ~44 s a call, past the live's 20 s "slow" breaker,
# so every session ran on template text. Groq answers in seconds. The key comes from the
# GROQ_API_KEYS pool (factverse/keyring.py): round-robin, and a 429 benches that key for
# THIS model only. The key travels in a header, never the URL, so a requests exception
# message (which quotes the URL) cannot leak it.
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_ENV = "GROQ_API_KEY"


def groq_available() -> bool:
    from factverse import keyring
    return keyring.size(GROQ_ENV) > 0


def groq_generate(prompt: str, model: str, *, temperature: float = 0.4,
                  max_tokens: int = 2048, timeout: float = 20, post=None) -> str | None:
    """ONE Groq model over the key pool: the next free key, and on a 429 the next one after
    benching it. Text, or None (no key, every key cooling, HTTP error, empty answer).
    Fail-soft: never raises."""
    from factverse import keyring
    try:
        send = post or requests.post
        tried: set = set()
        for _ in range(max(1, keyring.size(GROQ_ENV))):
            key = keyring.next_free(GROQ_ENV, model)
            if not key or key in tried:
                return None
            tried.add(key)
            try:
                r = send(GROQ_URL, json={"model": model, "temperature": temperature,
                                         "max_tokens": max_tokens,
                                         "messages": [{"role": "user", "content": prompt}]},
                         headers={"Authorization": f"Bearer {key}",
                                  "Content-Type": "application/json"},
                         timeout=timeout)
            except requests.RequestException:
                return None
            status = getattr(r, "status_code", 0)
            if status == 429:
                keyring.cool(GROQ_ENV, key, model, keyring.cool_seconds(
                    (getattr(r, "headers", None) or {}).get("Retry-After"),
                    getattr(r, "text", "")))
                continue
            if status != 200:
                print(f"   ⚠️ Groq {model} HTTP {status}")
                return None
            msg = ((r.json().get("choices") or [{}])[0] or {}).get("message") or {}
            text = re.sub(r"<think>[\s\S]*?</think>", " ", str(msg.get("content") or ""),
                          flags=re.I).strip()
            return text or None
        return None
    except Exception:  # noqa: BLE001
        return None


def groq_json(prompt: str, model: str, **kw):
    """groq_generate, then the first JSON object/array in the answer (None if none)."""
    return _strip_json(groq_generate(prompt, model, **kw))
