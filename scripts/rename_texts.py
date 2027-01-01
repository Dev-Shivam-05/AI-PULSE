"""Replace the channel's old name in the texts of videos and playlists that are already on YouTube.

    python scripts/rename_texts.py                          # dry run: read, print, write nothing
    python scripts/rename_texts.py --apply                  # change, each item read back
    python scripts/rename_texts.py --offline before.json    # dry run on saved texts, no login

Runs in .github/workflows/rename_texts.yml (the Tool Dojo login exists only in Actions secrets).
Only the name inside title, description, tags and translations changes. The whole snippet is read
and sent back (videos.update clears what is left out); status, schedule, thumbnail and category are
never sent or never changed. The first item is a trial: it must read back with only the name
different, or nothing else is touched. Every later item is checked the same way.

Tags alone may come back late or in other upper / lower case. They are read again for about a
minute; if only the name is still missing, the item is TAGS LATE and the run goes on. It is read
once more at the end. A lost tag, or five items that stay TAGS LATE, stops the run.

Left alone on purpose: every web address (the site and the repo still live at /AI-PULSE) and
"AI pulse" / "ai pulse" in running text, which is ordinary language.

Quota: 50 units per update. --max-units stops a run early; the next run finds what is left,
because a changed text no longer holds the old name. Any 401, 403 or 429 ends the run.

The repository is public, and so are its logs and artifacts. An item that is not public is changed
like the others but only counted in the output: no id, no title, and in Actions no text in the file.
A video without defaultAudioLanguage is skipped: YouTube would set its language to en-US.

If every run stops at the same item: open it in YouTube Studio, replace the old name there by hand
and run again. If the log names no id, search Studio's private and unlisted items for the old name.
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import re
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
KEEP = ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage")
STATUS_KEEP = ("privacyStatus", "publishAt", "license", "embeddable", "publicStatsViewable",
               "madeForKids", "selfDeclaredMadeForKids", "containsSyntheticMedia")
TAGS_MAX = 500                # YouTube's limit, counted as tags_len does
UPDATE_UNITS = 50
MAX_UNITS = 4900
TRIES, WAIT_S = 4, 3          # a fresh update can read back stale for a moment
MAX_FAILED = 3
TAG_WAITS = (2, 4, 8, 16, 30)  # seconds between reads while only the tags differ: 60 together
LATE = "TAGS LATE"
LATE_STOP = 5                 # so many still late: the cause is not a delay
# most reads one more item can cost: one before the update, the read-backs of `settle`, and
# reading the late items again twice (at LATE_STOP of them, and at the end)
ITEM_READS = 1 + (TRIES - 2) + (len(TAG_WAITS) + 1) + 2 * LATE_STOP

URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w.-]+\.(?:io|com|org|net|dev)/\S*", re.I)
ANY_OLD = re.compile(r"ai[\s\-_]*pulse", re.I)
RULES = (
    (re.compile(r"#ai_?pulse\b", re.I), "#ToolDojo"),
    (re.compile(r"@ai_?pulse\b", re.I), "@tooldojo"),
    (re.compile(r"\bAI[ \u00a0]PULSE\b"), "TOOL DOJO"),
    (re.compile(r"\bA[Ii][ \u00a0]Pulse\b"), "Tool Dojo"),
    (re.compile(r"\bAI[ -]?Pulse\b"), "Tool Dojo"),
)
TAG = re.compile(r"\bai[\s\-_]?pulse\b", re.I)


# ------------------------------------------------------------------ pure
def new_text(text: str) -> str:
    """The text with the name replaced everywhere except inside a web address."""
    def swap(part: str) -> str:
        for rx, to in RULES:
            part = rx.sub(to, part)
        return part
    out, at = [], 0
    for m in URL.finditer(text or ""):
        out += [swap(text[at:m.start()]), m.group(0)]
        at = m.end()
    return "".join(out) + swap((text or "")[at:])


def tags_len(tags: list) -> int:
    """YouTube's own count: separators count, and a tag with a space counts its two quotes."""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(0, len(tags) - 1)


def new_tags(tags: list) -> list:
    """A tag is a search word, so any spelling of it is the name. No duplicate is added, and a
    list that would pass the limit is returned unchanged (YouTube would refuse the update)."""
    out = []
    for t in tags or []:
        n = TAG.sub("tool dojo" if t == t.lower() else "Tool Dojo", t)
        if n != t and n.lower() in {x.lower() for x in out + list(tags)}:
            continue
        out.append(n)
    return out if tags_len(out) <= TAGS_MAX else list(tags or [])


def leftovers(item: dict) -> list:
    """Old spellings that stay in an item after the change, with the text around them."""
    sn = item.get("snippet") or {}
    texts = [sn.get("title", ""), sn.get("description", ""), *(sn.get("tags") or [])]
    texts += [x for lo in (item.get("localizations") or {}).values()
              for x in (lo.get("title", ""), lo.get("description", ""))]
    return [t[max(0, m.start() - 30):m.end() + 20].replace("\n", " ")
            for t in texts for m in ANY_OLD.finditer(t)]


def new_item(item: dict) -> dict:
    """The item as it must read back after the change."""
    sn = dict(item["snippet"])
    for k in ("title", "description"):
        if k in sn:
            sn[k] = new_text(sn[k])
    if sn.get("tags"):
        sn["tags"] = new_tags(sn["tags"])
    out = {**item, "snippet": sn}
    if item.get("localizations"):
        out["localizations"] = {
            lang: {k: new_text(v) for k, v in lo.items()}
            for lang, lo in item["localizations"].items()}
    return out


def body_for(item: dict, new: dict) -> tuple[dict, str] | None:
    """(body, parts) for the update, or None when nothing changes. Translations are sent only
    when one of them changes beyond the default language, which mirrors the snippet."""
    sn, nsn = item["snippet"], new["snippet"]
    lang = sn.get("defaultLanguage")
    old_locs, new_locs = item.get("localizations") or {}, new.get("localizations") or {}
    locs_changed = any(new_locs[k] != old_locs[k] for k in old_locs if k != lang)
    if not locs_changed and all(nsn.get(k) == sn.get(k) for k in KEEP):
        return None
    body = {"id": item["id"], "snippet": {k: nsn[k] for k in KEEP if k in nsn}}
    if locs_changed or (old_locs and item.get("kind") == "youtube#playlist"):
        return {**body, "localizations": new_locs}, "snippet,localizations"
    return body, "snippet"


def tag_key(tag: str) -> str:
    return " ".join(tag.split()).casefold()


def tags_gap(before: dict, new: dict, got: dict) -> tuple[list, list, list]:
    """(missing, extra, lost): tags that should be there, tags that should not, and those of the
    missing ones that were there before the change and are not the name."""
    old, want, have = ({tag_key(t): t for t in x["snippet"].get("tags") or []}
                       for x in (before, new, got))
    missing = [t for k, t in want.items() if k not in have]
    extra = [t for k, t in have.items() if k not in want]
    return missing, extra, [t for t in missing if tag_key(t) in old]


def view(item: dict, exact_tags: bool = False) -> dict:
    """What a read-back is compared on. Tag order, case and spacing are not ours to keep."""
    sn, st = item.get("snippet") or {}, item.get("status") or {}
    out = {k: sn.get(k) for k in KEEP if k != "tags"}
    tags = sn.get("tags") or []
    out["tags"] = sorted(tags) if exact_tags else sorted({tag_key(t) for t in tags})
    out["thumbnails"] = sorted(sn.get("thumbnails") or {})
    out["localizations"] = item.get("localizations") or {}
    out.update({"status." + k: st.get(k) for k in STATUS_KEEP})
    return out


def differences(want: dict, got: dict, exact_tags: bool = False) -> list:
    a, b = view(want, exact_tags), view(got, exact_tags)
    return [k for k in a if a[k] != b[k]]


def is_public(item: dict) -> bool:
    return (item.get("status") or {}).get("privacyStatus") == "public"


def language_unset(kind: str, item: dict) -> bool:
    """videos.update resets a missing defaultAudioLanguage to en-US, so such a video is skipped."""
    return kind == "video" and not item["snippet"].get("defaultAudioLanguage")


def plan(playlists: list, videos: list) -> list:
    """(kind, item, new, body, parts). The trial is a video; then playlists and videos with a
    visible text to change; then videos where only a tag changes."""
    shown, hidden = [], []
    for kind, items in (("playlist", playlists), ("video", videos)):
        for it in items:
            if language_unset(kind, it):
                continue
            new = new_item(it)
            upd = body_for(it, new)
            if not upd:
                continue
            visible = kind == "playlist" or any(
                new["snippet"].get(k) != it["snippet"].get(k) for k in ("title", "description")
            ) or upd[1] != "snippet"
            (shown if visible else hidden).append((kind, it, new, *upd))
    trial = next((x for x in shown + hidden if x[0] == "video"), None)
    return ([trial] if trial else []) + [x for x in shown + hidden if x is not trial]


# ------------------------------------------------------------------ YouTube
class Client:
    """The few calls needed, with their quota counted."""

    def __init__(self, yt):
        self.yt, self.units = yt, 0

    def _call(self, req, units=1):
        self.units += units
        return req.execute()

    def _pages(self, res, **kw):
        token = None
        while True:
            r = self._call(res.list(maxResults=50, **kw, **({"pageToken": token} if token else {})))
            yield from r.get("items", [])
            token = r.get("nextPageToken")
            if not token:
                return

    def everything(self) -> tuple[dict, list, list]:
        ch = self._call(self.yt.channels().list(part="snippet,contentDetails", mine=True))["items"][0]
        uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        ids = [i["contentDetails"]["videoId"] for i in
               self._pages(self.yt.playlistItems(), part="contentDetails", playlistId=uploads)]
        videos = []
        for k in range(0, len(ids), 50):
            videos += self._call(self.yt.videos().list(
                part="snippet,status,localizations", id=",".join(ids[k:k + 50]))).get("items", [])
        return ch, list(self._pages(self.yt.playlists(), part="snippet,status,localizations",
                                    mine=True)), videos

    def _res(self, kind):
        return self.yt.videos() if kind == "video" else self.yt.playlists()

    def read(self, kind, item_id):
        r = self._call(self._res(kind).list(part="snippet,status,localizations", id=item_id))
        return (r.get("items") or [{}])[0]

    def update(self, kind, body, parts):
        self._call(self._res(kind).update(part=parts, body=body), UPDATE_UNITS)


def login():
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    creds = pickle.loads((BASE / "youtube_token.pickle").read_bytes())   # our own secret
    if not creds.valid and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def for_file(result: dict) -> dict:
    """What may be written to disk. In Actions the file becomes a public artifact, so an item
    that was not public at any read is left out and only counted."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return result
    shown = [r for r in result["items"] if r["public"]]
    return {**result, "items": shown, "items_not_public": len(result["items"]) - len(shown),
            "stays": [x for x in result["stays"] if x["public"]],
            "stays_not_public": sum(not x["public"] for x in result["stays"])}


def http_status(e: Exception) -> int:
    return int(getattr(getattr(e, "resp", None), "status", 0) or 0)


def label(row: dict) -> str:
    return f"{row['kind']} {row['id']}" if row["public"] else "an item that is not public"


def read_back(client: Client, kind: str, new: dict, row: dict) -> None:
    row["after"] = client.read(kind, row["id"])
    row["public"] = row["public"] and is_public(row["after"])
    row["differs"] = differences(new, row["after"])


def settle(client: Client, kind: str, new: dict, row: dict, sleep) -> None:
    """Read back until it is right. Only tags differ: TAG_WAITS. Anything else: TRIES - 1 reads."""
    waits, other = iter(TAG_WAITS), 0
    while True:
        read_back(client, kind, new, row)
        if not row["differs"]:
            return
        if row["differs"] == ["tags"]:
            wait = next(waits, None)
        else:
            other += 1
            wait = WAIT_S if other < TRIES - 1 else None
        if wait is None:
            return
        sleep(wait)


def judge(row: dict, new: dict) -> bool:
    """Set the state from the last read-back. False = real damage, the run must stop."""
    row["state"] = "FAILED"
    if row["differs"] and row["differs"] != ["tags"]:
        print(f"  {label(row)} READS BACK DIFFERENT in {row['differs']}\nSTOP")
        return False
    row["missing"], row["extra"], lost = tags_gap(row["before"], new, row["after"])
    if lost:
        print(f"  {label(row)} LOST TAGS {lost if row['public'] else len(lost)}\nSTOP")
        return False
    row["state"] = LATE if row["differs"] else "CHANGED"
    return True


def recheck(client: Client, late: list, result: dict) -> bool:
    """Read the TAGS LATE items once more; the ones that are right now leave `late`."""
    for entry in list(late):
        kind, row, new = entry
        try:
            read_back(client, kind, new, row)
        except Exception as e:  # noqa: BLE001: not read means still late
            row["error"] = f"{type(e).__name__} {http_status(e)}"
            print(f"  {label(row)} still {LATE}, reading it FAILED {row['error']}")
            if http_status(e) in (401, 403, 429):
                print("STOP: nothing else is touched")
                return False
            continue
        if not judge(row, new):
            return False
        if row["state"] == "CHANGED":
            late.remove(entry)
            result["changed"] += 1
            print(f"  {label(row)} tags are right now")
    return True


def apply(client: Client, todo: list, result: dict, max_units: int, limit: int = 0,
          sleep=time.sleep, save=lambda: None) -> bool:
    """Change `todo` in order. True = every item tried is right. Stops at the unit limit.
    `save` runs before each update too, so the old text is on disk before it is replaced."""
    failed, late = 0, []
    for n, (kind, item, new, body, parts) in enumerate(todo):
        if (limit and n >= limit) or client.units + UPDATE_UNITS + ITEM_READS > max_units:
            break
        row = {"kind": kind, "id": item["id"], "public": is_public(item), "before": item,
               "state": "FAILED"}
        result["items"].append(row)
        try:
            # the text may have been edited since the list was read: never send an old copy back
            fresh = client.read(kind, item["id"])
            row["public"] = row["public"] and is_public(fresh)
            if differences(item, fresh, exact_tags=True):
                row["state"] = "SKIPPED: changed since it was read"
                print(f"  {label(row)} {row['state']}")
                continue
            save()
            client.update(kind, body, parts)
            settle(client, kind, new, row, sleep)
        except Exception as e:  # noqa: BLE001: reported, and the run decides below
            row["error"] = f"{type(e).__name__} {http_status(e)}"
            print(f"  {label(row)} FAILED {row['error']}")
            failed += 1
            if http_status(e) in (401, 403, 429) or n == 0 or failed >= MAX_FAILED:
                print("STOP: nothing else is touched")
                return False
            continue
        if not judge(row, new):
            return False
        if row["state"] == LATE:
            late.append((kind, row, new))
            save()
            tags = f": missing {row['missing']}, extra {row['extra']}" if row["public"] else ""
            print(f"  {label(row)} {LATE}{tags}")
            if len(late) >= LATE_STOP:
                if not recheck(client, late, result):
                    return False
                if len(late) >= LATE_STOP:
                    print(f"STOP: {len(late)} items are still {LATE}, so the cause is not a delay")
                    return False
            continue
        result["changed"] += 1
        save()
        print(f"  {label(row)} changed, read back: only the name differs")
    return recheck(client, late, result) and not failed


def main(argv=None, client=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--offline", help="saved texts to plan on, no login")
    ap.add_argument("--limit", type=int, default=0, help="change at most N items")
    ap.add_argument("--max-units", type=int, default=MAX_UNITS)
    ap.add_argument("--out", default="rename_result.json")
    a = ap.parse_args(argv)
    if a.offline:
        if a.apply:
            ap.error("--offline is a dry run")
        saved = json.loads(Path(a.offline).read_text(encoding="utf-8"))["channels"][0]
        channel, playlists, videos = saved["channel"], saved["playlists"], saved["videos"]
    else:
        client = client or Client(login())
        try:
            channel, playlists, videos = client.everything()
        except Exception as e:  # noqa: BLE001: its text quotes the request, ids included
            print(f"reading the channel FAILED {type(e).__name__} {http_status(e)}")
            return 1
    todo = plan(playlists, videos)
    print(f"{channel['snippet']['title']}: {len(videos)} videos, {len(playlists)} playlists, "
          f"{len(todo)} to change ({len(todo) * UPDATE_UNITS} units)")
    for kind, item, new, body, parts in todo:
        what = [k for k in KEEP if new["snippet"].get(k) != item["snippet"].get(k)]
        what += ["translations"] if parts != "snippet" else []
        if is_public(item):
            print(f"  {kind} {item['id']} {'+'.join(what):<18} {item['snippet']['title'][:60]}")
    print(f"  {sum(not is_public(t[1]) for t in todo)} items that are not public")
    skipped = [v for v in videos if language_unset("video", v) and body_for(v, new_item(v))]
    print(f"skipped: {len(skipped)} videos without defaultAudioLanguage")
    stay = [{"id": it["id"], "public": is_public(it), "text": t}
            for kind, items in (("playlist", playlists), ("video", videos)) for it in items
            for t in leftovers(it if language_unset(kind, it) else new_item(it))]
    names = [x for x in stay if "github" not in x["text"].lower()]
    print(f"stays: {len(stay)} places, {len(names)} of them not in a web address "
          f"{sorted({x['id'] for x in names if x['public']})}")
    result = {"applied": a.apply, "to_change": len(todo), "changed": 0,
              "skipped_no_audio_language": len(skipped), "items": [], "stays": stay}
    ok = True

    def save():
        Path(a.out).write_text(json.dumps(for_file(result), ensure_ascii=False, indent=1), encoding="utf-8")

    if a.apply:
        ok = apply(client, todo, result, a.max_units, a.limit, save=save)
        print(f"changed {result['changed']} of {len(todo)}, left {len(todo) - result['changed']}, "
              f"{client.units} units used")
        late = sum(row["state"] == LATE for row in result["items"])
        if late:
            print(f"{late} items are still {LATE}")
        if ok and result["changed"] < len(todo):
            print("Run it again tomorrow for the rest (the daily quota is new at midnight Pacific).")
    else:
        result["items"] = [{"kind": k, "id": i["id"], "public": is_public(i), "before": i, "state": "DRY RUN",
                            "would_send": b} for k, i, _, b, _ in todo]
        print("dry run: nothing was changed")
    save()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
