"""One-line KPI: total PUBLIC lifetime views across the four channels.

Reads each channel's public About data (`viewCountText`) by CHANNEL ID, never by handle:
the handles written in the clone channel files (`starwardexplained`, `worldmechanisms`,
`chroniclelane`) belong to other people's channels - the real handles got a dot or suffix.
No OAuth, no API key. Usage (from the repo root):  python scripts/kpi_views.py
Last field of the printed line is the total, so a scheduler can parse it with split()[-1].
"""
import re
import sys
import time

import requests

CHANNELS = (
    ("tooldojo", "UC6rwZ3q7b7wjFqZbk1dzkXg"),
    ("space", "UCj3pMK8M2gXRshETkmWAgmg"),
    ("history", "UCMiT1MkgcrsA0dPSnZFbIaA"),
    ("world", "UCkOr1BfYUqdM45g-wtH-ZNQ"),
)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}


def parse_views(html: str):
    """'26,390 views' / '1 view' / 'No views' -> int; None when the page has no count."""
    m = re.search(r'"viewCountText":"([^"]*)"', html)
    if not m:
        # A channel with no public views has an About panel but YouTube omits the field
        # (verified 2026-12-05 on all three clone channels). No panel = page not read.
        return 0 if '"aboutChannelViewModel"' in html else None
    digits = re.sub(r"[^0-9]", "", m.group(1))
    return int(digits) if digits else 0


def channel_views(cid: str):
    for attempt in range(3):
        try:
            r = requests.get(f"https://www.youtube.com/channel/{cid}/about", headers=UA, timeout=20)
            v = parse_views(r.text)
            if v is not None:
                return v
        except requests.RequestException:
            pass
        time.sleep(2 * (attempt + 1))
    return None


def main():
    parts, total, missing = [], 0, 0
    for name, cid in CHANNELS:
        v = channel_views(cid)
        if v is None:
            missing += 1
            parts.append(f"{name}=?")
        else:
            total += v
            parts.append(f"{name}={v}")
    note = f" (incomplete: {missing} channel(s) unread)" if missing else ""
    print(f"{time.strftime('%Y-%m-%d %H:%M')} {' '.join(parts)}{note} TOTAL_VIEWS {total}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
