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
from pathlib import Path

import requests

MODEL = "qwen3.8:27b"
SECRETS = Path.home() / ".claude-os" / "secrets" / "aaziko-ollama.env"
TIMEOUT_S = 150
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


def ask(prompt: str, image: str | None = None, retries: int = 2) -> dict | None:
    """One JSON answer, or None."""
    url, key = _settings()
    if not url.startswith("http"):
        return None
    msg = {"role": "user", "content": prompt}
    if image is not None:
        b64 = _encode(image)
        if b64 is None:
            return None
        msg["images"] = [b64]
    body = {"model": MODEL, "stream": False, "think": False, "format": "json", "messages": [msg],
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


def judge_still(path: str, subject: str, narration: str = "", asker=None) -> dict | None:
    """Before a still is used: does it belong, and is it a picture of text?"""
    d = (asker or ask)(
        f"A documentary about: {subject}.\nThe narrator says here: \"{narration[:400]}\"\n"
        "Would a careful editor put this picture on screen? 'relevant' is true only if it shows the "
        "subject, or a place, object, person or process that this narration or subject is about. A "
        "generic landscape, plant, unrelated map, other era or other topic is false.\n"
        "'text_heavy' is true if it is a diagram, chart, labelled map, document, poster or screenshot "
        "where words must be read to understand it.\n"
        'Return ONLY JSON {"shows":"<max 8 words>","relevant":true|false,"text_heavy":true|false}',
        path)
    if not d or not isinstance(d.get("relevant"), bool):
        return None
    return {"relevant": d["relevant"], "text_heavy": d.get("text_heavy") is True,
            "shows": str(d.get("shows", ""))[:80]}


def judge_frame(path: str, subject: str, asker=None) -> dict | None:
    """After the render: one frame of the finished video."""
    d = (asker or ask)(
        f"This is one frame of a finished documentary video about: {subject}.\n"
        "The subtitles near the bottom, a small channel name and a small source label are intended "
        "overlays.\n"
        "'card' is true if the frame is the channel's own title or logo card.\n"
        "'on_topic' is true if the picture behind the overlays shows the subject or something plainly "
        "connected to it.\n"
        "'cut_text' is true only if some written words or numbers are cut off by the edge of the frame "
        "so they cannot be read in full.\n"
        'Return ONLY JSON {"shows":"<max 8 words>","card":true|false,"on_topic":true|false,'
        '"cut_text":true|false}', path)
    if not d or not isinstance(d.get("on_topic"), bool) or not isinstance(d.get("cut_text"), bool):
        return None
    return {"card": d.get("card") is True, "on_topic": d["on_topic"], "cut_text": d["cut_text"],
            "shows": str(d.get("shows", ""))[:80]}
