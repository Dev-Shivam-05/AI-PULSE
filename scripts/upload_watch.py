"""Upload watch: tells the owner on Telegram when a channel has missed an upload.

    py -3 scripts/upload_watch.py --dry-run    # today's truth per channel; sends and writes nothing
    py -3 scripts/upload_watch.py              # the scheduled run: alerts when late or broken
    py -3 scripts/upload_watch.py --test       # one message marked TEST with today's truth

Registered twice a day by scripts/upload_watch.ps1.

A channel is late, long videos and Shorts separately, when its last public or scheduled video is
older than its cadence plus one day of grace. A scheduled video counts only when it publishes
within that same time after the last public one, so a video queued far ahead cannot hide a gap:
after a stop the channel stays late until the next video is public.

The YouTube Data API is the source of truth; state/<channel>/release.jsonl (clones) and
ToolDojo's run ledger only add refusal reasons and are reported when they disagree. Live
streams are not uploads. Private and deleted videos do not count.

Plain code, read calls only: no model, nothing on YouTube or in the repo is changed. The clones'
own tokens are used (refreshed in memory, never written back). ToolDojo's token lives only in
GitHub Actions, so its PUBLIC videos are read with a clone token.

Exit codes: 0 the check ran (late channels are a normal result), 1 the check or a send failed.
"""
import argparse
import datetime as dt
import json
import pickle
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

GRACE_DAYS = 1
# Expected days between uploads = the longest planned gap of the channel's schedule: ToolDojo's
# daily cron; cl-space and cl-world Mon/Tue/Thu/Sat; cl-history Mondays only. Every run makes the
# long video and its Shorts, so both share it. Kept here on purpose: a disabled or edited task
# must not quietly relax what is expected.
CHANNELS = (
    ("tooldojo", "ToolDojo", {"long": 1, "short": 1}),
    ("cl-space", "Starward Explained", {"long": 2, "short": 2}),
    ("cl-world", "World Mechanisms", {"long": 2, "short": 2}),
    ("cl-history", "Chronicle Lane", {"long": 7, "short": 7}),
)
CLONES = ("cl-space", "cl-world", "cl-history")
TOOLDOJO_HANDLE = "@tooldojo"
LABEL = {"long": "long video", "short": "Shorts"}
SHORT_MAX_S = 180               # YouTube's Shorts limit; only for ids no record names
MAX_PAGES = 6                   # 50 uploads a page; live replays can fill the first ones

API = "https://www.googleapis.com/youtube/v3/"
LEDGER_URL = "https://raw.githubusercontent.com/Dev-Shivam-05/AI-PULSE/main/state/runs.jsonl"
ACTIONS_URL = ("https://api.github.com/repos/Dev-Shivam-05/AI-PULSE/actions/workflows/"
               "publish.yml/runs?per_page=1")

# Existing Telegram senders that already reach the owner; no new secret. First one that works.
PIS_ENV = Path("F:/BACKUP-SHIVAM-WORKS/App/.env")
BRIDGE_NOTIFY = Path("E:/House/E/Temp/SHIVAM-BRIDGE/notify.json")
TELEGRAM_LIMIT = 4000

# Time: the task is ended at 10 min. All reading together gets CHECK_BUDGET_S, then whatever was
# not read is reported as a failed check; Telegram adds at most 2 messages x 2 senders x 20 s.
CHECK_BUDGET_S = 200
CHANNEL_CAP_S = 50              # one hanging channel leaves time for the others
DETAIL_CAP_S = 40               # the "Last run" text of one late channel
TELEGRAM_TIMEOUT_S = 20

REASON = re.compile(
    r"FACT-CHECK GATE|[A-Z]+ GATE:|_BLOCKED|NO_SCRIPT|No script produced|not rendering|"
    r"is not ready|already scheduled for|too much of the script|uploadLimitExceeded|"
    r"quotaExceeded|invalid_grant|release step failed|[Uu]pload failed|stays private|"
    r"\b\w*(?:Error|Exception):")


class CheckError(Exception):
    """The check could not learn the truth. Never read this as 'all fine'."""


# ---------------------------------------------------------------- pure helpers

def parse_time(text):
    try:
        t = dt.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def day(t) -> str:
    return t.astimezone(IST).strftime("%d %b %Y") if t else "never"


def days(n: int) -> str:
    return f"{n} day" if n == 1 else f"{n} days"


def duration_s(iso) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", str(iso or ""))
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def counted_time(item: dict, now):
    """When this video counts as an upload, or None: public, or private with a future
    publish time. Live streams and their replays are not uploads."""
    if "liveStreamingDetails" in item:
        return None
    status = item.get("status") or {}
    if status.get("uploadStatus") in ("deleted", "failed", "rejected"):
        return None
    if status.get("privacyStatus") == "public":
        return parse_time((item.get("snippet") or {}).get("publishedAt"))
    at = parse_time(status.get("publishAt")) if status.get("publishAt") else None
    return at if status.get("privacyStatus") == "private" and at and at > now else None


def covers(at, public, every: int) -> bool:
    """A scheduled video counts only if it follows the last public one closely enough."""
    return public is not None and at - public <= dt.timedelta(days=every + GRACE_DAYS)


def latest_uploads(items: list, now, kinds: dict, cadence: dict = None) -> dict:
    """The newest counted upload per kind. With a cadence, a scheduled video counts only when
    it covers the gap since the last public one."""
    public, planned = {"long": None, "short": None}, []
    for item in items:
        at = counted_time(item, now)
        if not at:
            continue
        kind = kinds.get(item.get("id"))
        if kind not in public:
            length = duration_s((item.get("contentDetails") or {}).get("duration"))
            kind = "short" if length <= SHORT_MAX_S else "long"
        if item["status"].get("privacyStatus") != "public":
            planned.append((kind, at))
        elif public[kind] is None or at > public[kind]:
            public[kind] = at
    out = dict(public)
    for kind, at in planned:
        if cadence and not covers(at, public[kind], cadence.get(kind, 0)):
            continue
        if out[kind] is None or at > out[kind]:
            out[kind] = at
    return out


def judge(last, now, every: int):
    """(late, days past the day it was due). Never uploaded is late."""
    if last is None:
        return True, None
    age = now - last
    if age <= dt.timedelta(days=every + GRACE_DAYS):
        return False, 0
    return True, max(1, age.days - every)


def jsonl(text: str) -> list:
    rows = []
    for line in str(text or "").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def video_id(url) -> str:
    return str(url or "").rsplit("v=", 1)[-1].split("&")[0].rsplit("/", 1)[-1]


def release_records(text: str) -> dict:
    """What release.jsonl says: the latest scheduled time per kind, each id's kind, and the
    newest refusal per kind. The last row of a video decides its state."""
    kinds, state, refused = {}, {}, {}
    for row in jsonl(text):
        vid, kind, action = row.get("video_id"), row.get("kind"), row.get("action")
        if not vid or kind not in LABEL:
            continue
        kinds[vid] = kind
        if action == "scheduled":
            state[vid] = parse_time(row.get("publish_at")) if row.get("publish_at") else None
        elif action in ("kept_private", "deleted", "cancelled"):
            state.pop(vid, None)
        reasons = row.get("reasons")
        if action == "kept_private" and isinstance(reasons, list) and reasons:
            refused[kind] = (parse_time(row.get("at")), "; ".join(str(r) for r in reasons))
    latest = {"long": None, "short": None}
    for vid, at in state.items():
        kind = kinds[vid]
        if at and (latest[kind] is None or at > latest[kind]):
            latest[kind] = at
    return {"latest": latest, "kinds": kinds, "refused": refused,
            "times": [at for at in state.values() if at]}


def ledger_records(text: str) -> dict:
    """The same from ToolDojo's run ledger. A Short's time is its slot after the long's."""
    kinds, latest, last_run, times = {}, {"long": None, "short": None}, None, []
    for row in jsonl(text):
        status = str(row.get("status") or "")
        if status and not status.startswith("SKIPPED"):
            last_run = row
        if status != "PUBLISHED":
            continue
        at = parse_time(row.get("publish_at") or row.get("timestamp"))
        if not at:
            continue
        if row.get("youtube_url"):
            kinds[video_id(row["youtube_url"])] = "long"
            latest["long"] = max(latest["long"] or at, at)
            times.append(at)
        for short in row.get("shorts") if isinstance(row.get("shorts"), list) else []:
            if not isinstance(short, dict) or not short.get("url"):
                continue
            kinds[video_id(short["url"])] = "short"
            slot = at
            m = re.fullmatch(r"(\d\d):(\d\d)", str(short.get("slot") or ""))
            if m:
                slot = at.replace(hour=int(m[1]), minute=int(m[2]), second=0)
                if slot < at:
                    slot += dt.timedelta(days=1)
            latest["short"] = max(latest["short"] or slot, slot)
            times.append(slot)
    reason = ""
    if last_run:
        when = parse_time(last_run.get("timestamp"))
        reason = f"ledger {last_run.get('status')} on {when.strftime('%d %b') if when else '?'}"
        check = last_run.get("factcheck")
        if isinstance(check, dict) and check.get("critical_failures"):
            first = check["critical_failures"][0]
            reason += f" ({clean(first.get('text') if isinstance(first, dict) else first, 90)})"
    return {"latest": latest, "kinds": kinds, "refused": {}, "last_run": reason, "times": times}


def decode(data: bytes) -> str:
    """PowerShell 5.1 `*>>` writes UTF-16; other logs are UTF-8."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    if b"\x00" in data[:200]:
        return data.decode("utf-16-le", "replace")
    return data.decode("utf-8-sig", "replace")


def clean(text, limit: int = 140) -> str:
    """One plain ASCII line: no emoji, no mojibake from the PowerShell redirect."""
    s = re.sub(r"\\[ux][0-9a-fA-F]{2,4}", " ", str(text or ""))     # a logged repr() escape
    s = re.sub(r"(?i)(key|token)=[^&\s'\"]+|/bot\d+:[\w-]+", "[redacted]", s)
    s = re.sub(r"\s+", " ", s.encode("ascii", "ignore").decode()).strip(" ?-|:.")
    return s if len(s) <= limit else s[:limit - 3].rstrip() + "..."


def log_reason(text: str) -> str:
    """The last line of a run log that says why nothing (more) was made."""
    found = ""
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(("VIDEO ", "SHORT ")):      # the channel-memory listing, old history
            continue
        if REASON.search(s):
            found = s
    return clean(found)


# ---------------------------------------------------------------- the world outside

def bounded(fn, seconds: float):
    """fn()'s answer within `seconds`, else CheckError. A requests timeout only bounds the gap
    between reads and retries add up, so the wait is on a thread that dies with the process."""
    if seconds <= 0:
        raise CheckError("not read, the time budget of the run is used up")
    box = {}

    def work():
        try:
            box["ok"] = fn()
        except BaseException as e:  # noqa: BLE001 - handed to the caller below
            box["error"] = e

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    if "error" in box:
        raise box["error"]
    if "ok" not in box:
        raise CheckError(f"no answer within {seconds:.0f} s (time budget)")
    return box["ok"]


def read_bytes(path: Path):
    try:
        return path.read_bytes()
    except OSError:
        return None


def newest_log(root: Path, cid: str) -> str:
    try:
        logs = sorted((root / "logs" / cid).glob("run_*.log"), key=lambda p: p.stat().st_mtime)
    except OSError:
        logs = []
    if not logs:
        return "no run log"
    logs = [p for p in logs[-2:] if log_reason(decode(read_bytes(p) or b""))] or logs
    data = read_bytes(logs[-1])
    if data is None:
        return f"{logs[-1].name} not readable"
    when = dt.datetime.fromtimestamp(logs[-1].stat().st_mtime, IST).strftime("%d %b")
    reason = log_reason(decode(data))
    return f"log {when}: {reason}" if reason else f"no refusal line in the {when} log"


def task_info(name: str) -> str:
    script = (f"$ErrorActionPreference='Stop'; $t = Get-ScheduledTask -TaskName '{name}'; "
              "$i = $t | Get-ScheduledTaskInfo; "
              "'{0}|{1}|{2:dd MMM}' -f $t.State, $i.LastTaskResult, $i.LastRunTime")
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, text=True, timeout=60,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        state, result, when = r.stdout.strip().split("|")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return "task not found or not readable"
    if state == "Disabled":
        return f"task DISABLED, last result {result} on {when}"
    if result == "267009":
        return "task is running now"
    return f"task result {result} on {when}"


def http_text(url: str) -> str:
    r = requests.get(url, timeout=30)
    if r.status_code != 200:
        raise CheckError(f"HTTP {r.status_code}")
    r.encoding = "utf-8"
    return r.text


def access_token(root: Path, cid: str) -> str:
    """A fresh access token from the channel's own pickle. The file is not rewritten."""
    path = root / "channels" / cid / "youtube_token.pickle"
    if not path.exists():
        raise CheckError(f"token file of {cid} is missing")
    try:
        from google.auth.transport.requests import Request
        with path.open("rb") as fh:
            creds = pickle.load(fh)                 # our own file, written by the token step
        creds.refresh(Request())
    except Exception as e:  # noqa: BLE001
        raise CheckError(f"token of {cid} refused ({type(e).__name__}: {clean(e, 80)})") from None
    return creds.token


def api_get(token: str, resource: str, params: dict, sleep=time.sleep) -> dict:
    why = ""
    for attempt in range(3):
        try:
            r = requests.get(API + resource, params=params, timeout=30,
                             headers={"Authorization": f"Bearer {token}"})
            if r.status_code == 200:
                return r.json()
            try:
                why = r.json()["error"]["errors"][0]["reason"]
            except (ValueError, KeyError, IndexError, TypeError):
                why = ""
            why = f"YouTube API {resource} HTTP {r.status_code} {why}".strip()
            if r.status_code < 500:
                break
        except (requests.RequestException, ValueError) as e:
            why = f"YouTube API {resource}: {type(e).__name__}"
        if attempt < 2:
            sleep(10)
    raise CheckError(why)


def fetch_uploads(token: str, who: dict, name: str, kinds: dict, need, now) -> list:
    """The channel's newest uploads with status. Refuses a token that answers for another
    channel: its videos would make a stopped channel look fine."""
    answer = api_get(token, "channels", {"part": "snippet,contentDetails", **who})
    try:
        channel = answer["items"][0]
        title = channel["snippet"]["title"]
        playlist = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    except (KeyError, IndexError, TypeError):
        raise CheckError("YouTube returned no channel") from None

    def plain(s):
        return re.sub(r"[^a-z0-9]", "", str(s).lower())

    if plain(title) != plain(name):
        raise CheckError(f"token answers for channel {clean(title, 40)!r}, not {name}")
    items, page = [], None
    for _ in range(MAX_PAGES):
        params = {"part": "contentDetails", "playlistId": playlist, "maxResults": 50}
        if page:
            params["pageToken"] = page
        listed = api_get(token, "playlistItems", params)
        ids = [i["contentDetails"]["videoId"] for i in listed.get("items", [])]
        if ids:
            items += api_get(token, "videos", {
                "part": "snippet,status,contentDetails,liveStreamingDetails",
                "id": ",".join(ids)}).get("items", [])
        page = listed.get("nextPageToken")
        latest = latest_uploads(items, now, kinds, need)
        if not page or all(latest[k] for k in need):
            break
    return items


# ---------------------------------------------------------------- one channel

def channel_config(root: Path, cid: str, name: str, cadence: dict):
    """The channel file may rename the channel or switch a kind off."""
    try:
        cfg = json.loads((root / "channels" / f"{cid}.json").read_text(encoding="utf-8"))
        name = str(cfg.get("youtube_channel_name") or name)
        off = {"long": cfg.get("videos_per_run") == 0, "short": cfg.get("shorts_per_day") == 0}
        cadence = {k: v for k, v in cadence.items() if not off[k]}
    except (OSError, ValueError, AttributeError):
        pass                                        # defaults expect more, never less
    return name, cadence


def blank_result(cid: str, name: str) -> dict:
    return {"cid": cid, "name": name, "error": "", "kinds": {}, "note": "",
            "records": {"latest": {"long": None, "short": None}, "kinds": {}, "refused": {}}}


def check_channel(out: dict, cadence: dict, root: Path, now) -> dict:
    """Fills `out` as it learns, so a run out of time still knows the name and the records."""
    cid, name, records, note = out["cid"], out["name"], out["records"], ""
    if cid in CLONES:
        name, cadence = channel_config(root, cid, name, cadence)
        data = read_bytes(root / "state" / cid / "release.jsonl")
        if data is None:
            note = "no release.jsonl"
        else:
            records = release_records(data.decode("utf-8", "replace"))
    else:
        try:
            records = ledger_records(http_text(LEDGER_URL))
        except Exception as e:  # noqa: BLE001
            note = f"ledger not readable ({type(e).__name__})"
    out.update(name=name, note=note, records=records)
    try:
        if cid in CLONES:
            items = fetch_uploads(access_token(root, cid), {"mine": "true"}, name,
                                  records["kinds"], cadence, now)
        else:
            items, failures = None, []
            for reader in CLONES:                   # any of our tokens can read public data
                try:
                    items = fetch_uploads(access_token(root, reader),
                                          {"forHandle": TOOLDOJO_HANDLE}, name,
                                          records["kinds"], cadence, now)
                    break
                except CheckError as e:
                    failures.append(str(e))
            if items is None:
                raise CheckError(failures[-1])
        truth = latest_uploads(items, now, records["kinds"], cadence)
        furthest = latest_uploads(items, now, records["kinds"])
        public = latest_uploads([i for i in items
                                 if (i.get("status") or {}).get("privacyStatus") == "public"],
                                now, records["kinds"])
        ours = records["latest"]
        for kind, every in cadence.items():
            last = truth[kind]
            ahead = furthest[kind] if furthest[kind] != last else None   # queued, not counted
            # ToolDojo's scheduled long is private: another account cannot see it, so the
            # ledger is believed until its publish time, then YouTube is.
            if (cid == "tooldojo" and kind == "long" and ours[kind] and ours[kind] > now
                    and covers(ours[kind], public[kind], every)):
                last = max(last, ours[kind])
            late, behind = judge(last, now, every)
            differ = bool(ours[kind]) and day(ours[kind]) not in (day(last), day(furthest[kind]))
            out["kinds"][kind] = {"last": last, "every": every, "late": late, "behind": behind,
                                  "records": ours[kind] if differ else None, "ahead": ahead}
    except CheckError as e:
        out["error"] = str(e)
    except Exception as e:  # noqa: BLE001 - an unreadable answer is a broken check, not "fine"
        out["error"] = f"{type(e).__name__}: {clean(e, 100)}"
    return out


def last_run(result: dict, root: Path) -> str:
    cid = result["cid"]
    if cid in CLONES:
        return f"{task_info(f'AI-PULSE Clone {cid}')}; {newest_log(root, cid)}"
    parts = []
    try:
        run = json.loads(http_text(ACTIONS_URL))["workflow_runs"][0]
        parts.append(f"publish.yml {run.get('conclusion') or run.get('status')} on "
                     f"{parse_time(run.get('created_at')).strftime('%d %b')}")
    except Exception:  # noqa: BLE001 - extra detail only
        parts.append("publish.yml result not readable")
    parts.append(result["records"].get("last_run") or result["note"] or "no ledger row")
    return "; ".join(parts)


# ---------------------------------------------------------------- messages

def late_lines(result: dict, root: Path, detail: bool = True,
               seconds: float = DETAIL_CAP_S) -> list:
    late = {k: v for k, v in result["kinds"].items() if v["late"]}
    if not late:
        return []
    try:
        run = bounded(lambda: last_run(result, root), seconds) if detail else ""
    except CheckError as e:
        run = str(e)
    lines = []
    for kind, v in late.items():
        behind = "never uploaded" if v["behind"] is None else f"{days(v['behind'])} late"
        line = (f"Upload missed: {result['name']} ({LABEL[kind]}) - last public or scheduled "
                f"video {day(v['last'])}, expected every {days(v['every'])}, {behind}. "
                f"Last run: {run.rstrip('.')}.")
        if v["ahead"]:
            line += (f" A video scheduled for {day(v['ahead'])} does not count until it is "
                     f"public (gap before it over {days(v['every'] + GRACE_DAYS)}).")
        refused = result["records"]["refused"].get(kind)
        if refused and refused[0] and (v["last"] is None or refused[0] > v["last"]):
            line += (f" Newest {kind} kept private on {day(refused[0])}: "
                     f"{clean(refused[1], 110)}.")
        if v["records"]:
            line += (f" Records say {day(v['records'])}, YouTube says {day(v['last'])} "
                     f"(YouTube counted).")
        if result["note"]:
            line += f" Note: {result['note']}."
        lines.append(line)
    return lines


def failed_line(result: dict, now) -> str:
    known = [t for t in result["records"].get("times", []) if t <= now]
    said = f" Records alone say last public upload {day(max(known))}." if known else ""
    return f"Upload check FAILED (not an all-clear): {result['name']} - {result['error']}.{said}"


def truth_line(result: dict) -> str:
    head = f"{result['cid']:<10} {result['name']}"
    if result["error"]:
        return f"{head} | CHECK FAILED: {result['error']}"
    parts = []
    for kind, v in result["kinds"].items():
        when = v["last"].astimezone(IST).strftime("%d %b %Y %H:%M") if v["last"] else "never"
        late = "no" if not v["late"] else (
            "YES (never uploaded)" if v["behind"] is None else f"YES ({days(v['behind'])} late)")
        extra = f", records say {day(v['records'])}" if v["records"] else ""
        if v["ahead"]:
            extra += f", scheduled {day(v['ahead'])} does not count until public"
        parts.append(f"{LABEL[kind]}: last {when}, every {days(v['every'])}, late {late}{extra}")
    return f"{head} | " + " | ".join(parts)


# ---------------------------------------------------------------- Telegram

def telegram_targets() -> list:
    """(label, token, chat id) of every sender that is set up."""
    out = []
    data = read_bytes(PIS_ENV)
    if data:
        env = {}
        for raw in data.decode("utf-8-sig", "replace").splitlines():
            key, sep, value = raw.strip().partition("=")
            if sep:
                env[key.strip()] = value.strip().strip('"').strip("'")
        if env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_ID"):
            out.append(("PIS bot", env["TELEGRAM_BOT_TOKEN"], env["TELEGRAM_CHAT_ID"]))
    try:
        t = json.loads(BRIDGE_NOTIFY.read_text(encoding="utf-8-sig"))["telegram"]
        if t.get("token") and t.get("chatId"):
            out.append(("Shivam Bridge bot", t["token"], t["chatId"]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return out


def send(text: str, say) -> bool:
    targets = telegram_targets()
    if not targets:
        say("telegram: no sender is set up")
    for label, token, chat in targets:
        try:
            r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              timeout=TELEGRAM_TIMEOUT_S,
                              data={"chat_id": chat, "text": text[:TELEGRAM_LIMIT],
                                    "disable_web_page_preview": "true"})
            body = r.json()
            if r.status_code == 200 and body.get("ok") is True:
                say(f"telegram: ok=true message_id={body['result']['message_id']} via {label}")
                return True
            say(f"telegram: {label} refused: HTTP {r.status_code} "
                f"{clean(body.get('description'), 80)}")
        except Exception as e:  # noqa: BLE001 - requests quotes the URL, which holds the token
            say(f"telegram: {label} failed: {type(e).__name__}")
    return False


# ---------------------------------------------------------------- run

def load_state(path: Path) -> dict:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(state.get("alerted"), dict) and isinstance(state.get("failed"), dict):
            return state
    except (OSError, ValueError, AttributeError):
        pass
    return {"alerted": {}, "failed": {}, "all_clear": ""}


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
    tmp.replace(path)


def run(root: Path, now, say, dry: bool = False, test: bool = False) -> int:
    end = time.monotonic() + CHECK_BUDGET_S

    def left(cap):
        return min(cap, end - time.monotonic())

    results = []
    for cid, name, cadence in CHANNELS:
        out = blank_result(cid, name)
        try:
            bounded(lambda: check_channel(out, cadence, root, now), left(CHANNEL_CAP_S))
        except CheckError as e:
            out = dict(out, error=str(e), kinds={})     # a copy: the thread may still write
        results.append(out)
    for r in results:
        say(truth_line(r))
    today = now.astimezone(IST).strftime("%Y-%m-%d")
    state_path = root / "logs" / "upload_watch" / "state.json"
    state = load_state(state_path)
    if dry or test:
        state = {"alerted": {}, "failed": {}, "all_clear": ""}

    broken = [r for r in results if r["error"]]
    late = [r for r in results if not r["error"] and any(v["late"] for v in r["kinds"].values())]
    new_late = [r for r in late if state["alerted"].get(r["cid"]) != today]
    new_broken = [r for r in broken if state["failed"].get(r["cid"]) != today]

    messages = []                                   # (text, state update on success)
    if new_late:
        text = "\n".join(line for r in new_late
                         for line in late_lines(r, root, seconds=left(DETAIL_CAP_S)))
        if len(text) > TELEGRAM_LIMIT:
            text = "\n".join(line for r in new_late for line in late_lines(r, root, detail=False))
        messages.append((text, lambda: state["alerted"].update({r["cid"]: today for r in new_late})))
    if new_broken:
        messages.append(("\n".join(failed_line(r, now) for r in new_broken),
                         lambda: state["failed"].update({r["cid"]: today for r in new_broken})))
    monday = now.astimezone(IST).weekday() == 0
    if monday and not late and not broken and state["all_clear"] != today:
        off = ", ".join(f"{r['name']} {LABEL[k]}" for r in results for k in LABEL
                        if k not in r["kinds"])
        messages.append((f"Upload watch: all channels on schedule ({len(results)} checked, "
                         f"{now.astimezone(IST).strftime('%d %b')})."
                         + (f" Not watched: {off}." if off else ""),
                         lambda: state.update(all_clear=today)))

    if test:
        body = "\n".join(text for text, _ in messages) or "All channels on schedule."
        sent = send(f"TEST - upload watch setup, today's real status:\n{body}", say)
        return 0 if sent and not broken else 1
    ok = True
    for text, mark in messages:
        if dry:
            say("WOULD SEND:\n" + text)
        elif send(text, say):
            mark()
            save_state(state_path, state)
        else:
            ok = False
    if not messages:
        say("nothing to send")
    return 0 if ok and not broken else 1


def main(argv=None, root: Path = ROOT, now=None) -> int:
    ap = argparse.ArgumentParser(description="alert when a channel missed an upload")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--log", type=Path, default=None)
    a = ap.parse_args(argv)
    now = now or dt.datetime.now(dt.timezone.utc)
    log = (root / a.log) if a.log else None

    def say(line: str) -> None:
        if sys.stdout:                              # pythonw has none
            try:
                print(line.encode("ascii", "replace").decode(), flush=True)
            except OSError:                         # a closed pipe must not stop the alert
                pass
        if log:
            try:
                log.parent.mkdir(parents=True, exist_ok=True)
                with log.open("a", encoding="utf-8") as fh:
                    fh.write(f"{now.astimezone(IST):%Y-%m-%d %H:%M} {line}\n")
            except OSError:
                pass

    say(f"upload watch {now.astimezone(IST):%d %b %Y %H:%M} IST"
        f"{' (dry run)' if a.dry_run else ' (test)' if a.test else ''}")
    try:
        code = run(root, now, say, dry=a.dry_run, test=a.test)
    except Exception as e:  # noqa: BLE001 - a crashed check must not look like silence
        text = (f"Upload check FAILED (not an all-clear): the check itself crashed - "
                f"{type(e).__name__}: {clean(e, 120)}.")
        say(text)
        if not a.dry_run:
            send(text, say)
        code = 1
    say(f"exit {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
