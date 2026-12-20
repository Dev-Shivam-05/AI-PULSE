"""IndexNow submit for the GitHub Pages site (Bing, Yandex and others read it; Google does not).

The key file lives at docs/<key>.txt and is public by design (that is how IndexNow proves we
own the host). It only covers URLs under /AI-PULSE/, which is every page we publish.

  py -3 scripts/indexnow.py            # dry run: print what would be sent
  py -3 scripts/indexnow.py --submit   # POST to api.indexnow.org (key file must be live first)

Fail soft: never raises, exit 0 unless --submit was asked and the API refused.
"""
import json
import re
import sys
from pathlib import Path

import requests

DOCS = Path(__file__).resolve().parent.parent / "docs"
API = "https://api.indexnow.org/indexnow"
KEY_RE = re.compile(r"[0-9a-f]{32}")


def find_key(docs: Path = DOCS) -> str:
    """The one docs/<32 hex>.txt whose body equals its own name; '' when absent."""
    for p in sorted(docs.glob("*.txt")):
        if KEY_RE.fullmatch(p.stem) and p.read_text(encoding="utf-8").strip() == p.stem:
            return p.stem
    return ""


def sitemap_urls(xml: str) -> list[str]:
    return re.findall(r"<loc>([^<]+)</loc>", xml)


def build_payload(key: str, urls: list[str]) -> dict | None:
    """Host and keyLocation come from the first URL; None when nothing can be sent.
    Every URL must share that host and sit under the key file's folder."""
    if not key or not urls:
        return None
    m = re.match(r"(https://[^/]+)(/.*/)", urls[0])
    if not m:
        return None
    host, folder = m.group(1), m.group(2)
    keep = [u for u in urls if u.startswith(host + folder)]
    return {"host": host[len("https://"):], "key": key,
            "keyLocation": f"{host}{folder}{key}.txt", "urlList": keep[:10000]}


def main(argv: list[str]) -> int:
    key = find_key()
    sm = DOCS / "sitemap.xml"
    payload = build_payload(key, sitemap_urls(sm.read_text(encoding="utf-8")) if sm.exists() else [])
    if not payload:
        print("indexnow: no key file or no sitemap urls - nothing to send")
        return 0
    print(f"indexnow: {len(payload['urlList'])} urls, keyLocation {payload['keyLocation']}")
    if "--submit" not in argv:
        return 0
    try:
        r = requests.post(API, data=json.dumps(payload), timeout=20,
                          headers={"Content-Type": "application/json; charset=utf-8"})
        print("indexnow: HTTP", r.status_code)
        return 0 if r.status_code in (200, 202) else 1
    except requests.RequestException as e:
        print("indexnow: request failed:", type(e).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
