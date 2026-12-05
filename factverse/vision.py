"""v3-CL.6: the clone channels' second opinion, from the shared Ollama server (qwen3.8:27b).

It checks two things the writer must not mark for itself: whether a sentence is in the source
(clone_gate), and whether a picture belongs in the video (sources, clone_gate). Every function
fails soft to None, and None never counts as a pass: the release gate keeps the video private.

The URL and key come from the environment, else from the machine's shared secrets file.
They are never printed.
"""
from __future__ import annotations

import base64
import io
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

MODEL = "qwen3.8:27b"
# The server reloads the model for a lone request (~65 s measured 2026-12-05), so pictures
# travel several to a call and calls overlap: 24 frames took 66 s this way, 9 min one by one.
BATCH = 6
WORKERS = 4
SECRETS = Path.home() / ".claude-os" / "secrets" / "aaziko-ollama.env"
TIMEOUT_S = 240
KEEP_ALIVE = "15m"
SEND_PX = 768          # long side sent to the model: enough to read a label, small to upload


def _settings() -> tuple:
    url = os.environ.get("AAZIKO_OLLAMA_URL", "").strip()
    key = os.environ.get("AAZIKO_OLLAMA_API_KEY", "").strip()
    if not url:
        try:
            for line in SECRETS.read_text(encoding="utf-8-sig").splitlines():
                k, _, v = line.partition("=")
                v = v.strip().strip('"').strip("'")
                if k.strip() == "AAZIKO_OLLAMA_URL":
                    url = v
                elif k.strip() == "AAZIKO_OLLAMA_API_KEY":
                    key = v
        except OSError:
            pass
    return url.rstrip("/"), key


def _encode(path: str) -> str | None:
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGB")
            im.thumbnail((SEND_PX, SEND_PX))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode()
    except Exception:  # noqa: BLE001
        return None


def parse_json(text) -> dict | None:
    t = str(text or "")
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        d = json.loads(t[a:b + 1])
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def ask(prompt: str, images: list | None = None, retries: int = 2) -> dict | None:
    """One JSON answer, or None."""
    url, key = _settings()
    if not url.startswith("http"):
        return None
    msg = {"role": "user", "content": prompt}
    if images:
        coded = [_encode(p) for p in images]
        if any(c is None for c in coded):
            return None
        msg["images"] = coded
    body = {"model": MODEL, "stream": False, "think": False, "format": "json", "messages": [msg],
            "keep_alive": KEEP_ALIVE,        # a cold load was most of a 70 s answer
            "options": {"temperature": 0, "num_ctx": 16384}}
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    for _ in range(max(1, retries)):
        try:
            r = requests.post(f"{url}/api/chat", json=body, headers=headers, timeout=TIMEOUT_S)
            if r.status_code == 200:
                d = parse_json(r.json()["message"]["content"])
                if d is not None:
                    return d
        except Exception:  # noqa: BLE001 — the message would carry the server address
            pass
    return None


def _numbered(d: dict | None, n: int) -> list:
    """{"frames": [{"n": 1, ...}]} -> [row or None] * n, matched by number."""
    rows = [None] * n
    for r in (d or {}).get("frames") or []:
        try:
            i = int(r["n"]) - 1
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= i < n:
            rows[i] = r
    return rows


def _in_batches(items: list, one, batch: int = BATCH, workers: int = WORKERS) -> list:
    chunks = [items[i:i + batch] for i in range(0, len(items), batch)]
    if not chunks:
        return []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return [row for part in pool.map(one, chunks) for row in part]


def judge_stills(items: list, subject: str, asker=None) -> list:
    """Before stills are used. items = [(path, narration)] -> one verdict or None each."""
    def one(chunk):
        said = "\n".join(f'{i}. narrator: "{str(n)[:220]}"' for i, (_, n) in enumerate(chunk, 1))
        d = (asker or ask)(
            f"A documentary about: {subject}.\nYou are given {len(chunk)} candidate pictures, in "
            f"order. What the narrator says while each is on screen:\n{said}\n"
            "Would a careful editor use each picture? 'relevant' is true only if it shows the "
            "subject, or a place, object, person or process that its narration or the subject is "
            "about. A generic landscape or plant, a random street or statue, an unrelated map, "
            "another era or another topic is false. A flat political or flag-coloured country map "
            "is false unless it shows the very region and period of the narration.\n"
            f"{STILL_ERA_RULE}\n"
            "'text_heavy' is true if it is a diagram, chart, labelled map, document, poster or "
            "screenshot where words must be read to understand it.\n"
            'Return ONLY JSON {"frames":[{"n":1,"shows":"<max 8 words>","relevant":true|false,'
            f'"text_heavy":true|false}}]}} with exactly {len(chunk)} entries.',
            [p for p, _ in chunk])
        out = []
        for r in _numbered(d, len(chunk)):
            ok = r is not None and isinstance(r.get("relevant"), bool)
            out.append({"relevant": r["relevant"], "text_heavy": r.get("text_heavy") is True,
                        "shows": str(r.get("shows", ""))[:80]} if ok else None)
        return out
    return _in_batches(list(items), one)


# A present-day photo of a city the narration only names passed the screen for an ancient
# trade route (St Peter's at night, a modern festival crowd; Silk Road re-render, 2026-12-05)
STILL_ERA_RULE = ("When the narration is about the past, a present-day photograph is false "
                  "(modern buildings, traffic, night-time city lights, today's crowds, festivals "
                  "or costumes) unless it shows a surviving site or object the narration names.")


def judge_frames(paths: list, subject: str, asker=None) -> list:
    """After the render: frames of the finished video -> one verdict or None each. Tuned
    2026-12-05 on real frames: a bare "is this on topic" called a nebula video's own nebula
    pictures off topic."""
    def one(chunk):
        d = (asker or ask)(
            f"A YouTube documentary is about: {subject}.\n"
            f"You are given {len(chunk)} frames of it, in order. The subtitles, a channel name and "
            "a small source label are intended overlays.\n"
            "Judge each frame on its own. First say what the picture behind the overlays shows. "
            "Then:\n"
            "'on_topic': would a viewer accept this picture as illustration for THIS documentary? "
            "True for the subject itself, its parts, and things such a documentary naturally "
            "shows: for a space subject, planets, moons, stars, galaxies, nebulae, telescopes and "
            "spacecraft; for a waterway or machine, its ships, structures, water, builders and "
            "maps of that region; for history, places, ruins, art and objects of that people and "
            "period. False when it belongs to a different place, people, period or topic, or is a "
            "generic picture (random street, plant, statue, rubble) a viewer would wonder about.\n"
            "'card': the frame is the channel's own title or logo card.\n"
            "'cut_text': some written words or numbers are cut off by the edge of the frame so "
            "they cannot be read in full. This is about graphics, titles, captions, cards and "
            "diagram labels: ignore signs, shopfronts or ship names that are simply part of a "
            "photograph.\n"
            'Return ONLY JSON {"frames":[{"n":1,"shows":"<max 8 words>","on_topic":true|false,'
            f'"card":true|false,"cut_text":true|false}}]}} with exactly {len(chunk)} entries.',
            list(chunk))
        out = []
        for r in _numbered(d, len(chunk)):
            ok = (r is not None and isinstance(r.get("on_topic"), bool)
                  and isinstance(r.get("cut_text"), bool))
            out.append({"card": r.get("card") is True, "on_topic": r["on_topic"],
                        "cut_text": r["cut_text"], "shows": str(r.get("shows", ""))[:80]}
                       if ok else None)
        return out
    return _in_batches(list(paths), one)
