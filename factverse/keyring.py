"""
API-key rotation for providers whose free tier is a per-key quota (Groq: 200K tokens/day).

`<NAME>S` (e.g. GROQ_API_KEYS) is a comma- or whitespace-separated list of keys; the single
`<NAME>` (GROQ_API_KEY) still works and joins the pool when it is not already in the list —
the same semantics as Sitara's Groq pool (SiteBlitz bots/sitara/groq.mjs, C1 2026-12-05).
With only `<NAME>` set the pool is that one key and every caller behaves exactly as before.

Each call starts at the next key (round-robin). A 429 cools that key for that MODEL only —
Groq's limits are per model, so a spent gpt-oss quota must not bench qwen on the same key.
When every key is cooling, `next_key` still hands one out (the one that frees first) so the
caller does what it always did on a 429; `next_free` answers "" instead.

Keys are never logged and never stored: the state holds a hash prefix, and nothing here
prints. Every function is fail-soft (CLAUDE.md: a raise costs the unattended day).
The pool is for keys the owner legally holds (e.g. separate projects); several free
accounts made only to dodge a provider's limits can break its terms.
"""
from __future__ import annotations

import hashlib
import os
import re
import threading
import time

DEFAULT_COOL_S = 60.0           # a 429 with no Retry-After (task brief)
DAILY_MIN_COOL_S = 600.0        # a daily-quota 429: at least 10 min (Sitara coolMsOf)
MAX_COOL_S = 24 * 3600.0        # never bench a key longer than a day (task brief)

_DAILY = re.compile(r"per day|\(TPD\)|\(RPD\)|daily", re.I)
_TRY_AGAIN = re.compile(r"try again in\s+((?:[\d.]+(?:ms|h|m|s))+)", re.I)
_UNIT = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0}

_lock = threading.Lock()
_cursor: dict[str, int] = {}                     # env name -> next start position
_cool: dict[tuple[str, str, str], float] = {}    # (env, scope, key hash) -> monotonic until


def reset() -> None:
    """Forget every cursor and cooldown (tests)."""
    with _lock:
        _cursor.clear()
        _cool.clear()


def _fp(key: str) -> str:
    # a hash prefix, so the module state never holds a usable key
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def keys(env_name: str) -> list[str]:
    """The pool for `env_name`: `<env_name>S` first, then `<env_name>` if not in it. No dupes."""
    try:
        raw = os.environ.get(f"{env_name}S", "") or ""
        out = []
        for k in re.split(r"[,\s]+", raw):
            if k and k not in out:
                out.append(k)
        one = (os.environ.get(env_name, "") or "").strip()
        if one and one not in out:
            out.append(one)
        return out
    except Exception:  # noqa: BLE001
        return []


def _until(env_name: str, scope: str, key: str) -> float:
    return _cool.get((env_name, scope, _fp(key)), 0.0)


def _pick(env_name: str, scope: str, free_only: bool) -> str:
    try:
        ks = keys(env_name)
        if not ks:
            return ""
        now = time.monotonic()
        with _lock:
            start = _cursor.get(env_name, 0) % len(ks)
            _cursor[env_name] = start + 1
            order = ks[start:] + ks[:start]
            for k in order:
                if _until(env_name, scope, k) <= now:
                    return k
            if free_only:
                return ""
            # all cooling: the one that frees first, and the caller takes today's 429 path
            return min(order, key=lambda k: _until(env_name, scope, k))
    except Exception:  # noqa: BLE001
        return ""


def next_key(env_name: str, scope: str = "") -> str:
    """The key for this call, round-robin, skipping keys cooling for `scope`. "" = no key."""
    return _pick(env_name, scope, free_only=False)


def next_free(env_name: str, scope: str = "") -> str:
    """Like next_key, but "" when every key is cooling for `scope`."""
    return _pick(env_name, scope, free_only=True)


def cool_seconds(retry_after, text) -> float:
    """PURE. How long a 429 benches a key: Retry-After, else the body's "try again in 7m12s",
    else DEFAULT_COOL_S; a daily quota at least DAILY_MIN_COOL_S; never more than MAX_COOL_S."""
    try:
        msg = str(text or "")
        ra = str(retry_after or "").strip()
        secs = 0.0
        if ra.isdigit():
            secs = float(int(ra))
        else:
            m = _TRY_AGAIN.search(msg)
            if m:
                secs = sum(float(n) * _UNIT[u]
                           for n, u in re.findall(r"([\d.]+)(ms|h|m|s)", m.group(1)))
        if secs <= 0:
            secs = DEFAULT_COOL_S
        if _DAILY.search(msg):
            secs = max(secs, DAILY_MIN_COOL_S)
        return min(secs, MAX_COOL_S)
    except Exception:  # noqa: BLE001
        return DEFAULT_COOL_S


def cool(env_name: str, key: str, scope: str = "", seconds: float = DEFAULT_COOL_S) -> None:
    """Bench `key` for `scope` (a model name; "" = all calls) for `seconds`."""
    try:
        if not key:
            return
        secs = min(max(float(seconds), 0.0), MAX_COOL_S)
        with _lock:
            _cool[(env_name, scope, _fp(key))] = time.monotonic() + secs
    except Exception:  # noqa: BLE001
        return


def size(env_name: str) -> int:
    return len(keys(env_name))
