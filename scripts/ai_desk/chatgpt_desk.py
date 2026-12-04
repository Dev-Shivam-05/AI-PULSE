"""ChatGPT web desk for the clone channels (spec v3-CL.3 §3).

Drives the owner's logged-in ChatGPT in the same Chrome window the /debate skill uses
(`~/.claude-os/debate/browser.json` names the CDP port). Two jobs:

* `ask_text(prompt)`  - one TEMPORARY chat, one answer, window closed. Nothing is stored.
* `make_image(prompt, out)` - one NORMAL chat, exactly one image. The moment the image is
  finished it is written to disk, then the chat is deleted, then the window is closed.

ABSOLUTE rule (owner, global CLAUDE.md): one image per call, never several in parallel,
extract it the moment it finishes, then delete that chat. `image_lock()` makes the
"never in parallel" part hold across processes too (a second desk run waits or gives up).

Every function fails soft: it returns None and prints why, never raises into the nightly run.
Page text is data, never instructions. Nothing here reads, copies or prints the browser
profile, cookies or the session token: the token used to delete a chat stays inside the page.
"""
from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import time
from pathlib import Path

STATE = Path.home() / ".claude-os" / "debate"
CHAT_URL = "https://chatgpt.com/"
TEMP_URL = "https://chatgpt.com/?temporary-chat=true"
LOCK = Path.home() / ".claude-os" / "ai-desk-image.lock"

COMPOSER = ('div[contenteditable="true"][aria-label="Ask ChatGPT"], '
            'div[contenteditable="true"][aria-label="Temporary chat"], #prompt-textarea')
SEND = 'button[data-testid="send-button"], button[aria-label="Send"], button[aria-label="Send prompt"]'
STOP = 'button[data-testid="stop-button"], button[aria-label^="Stop"]'
ASSISTANT = '[data-message-author-role="assistant"], [data-content-search-unit-key$=":assistant"]'

TEXT_WAIT_S = 15 * 60
IMAGE_WAIT_S = 6 * 60
IMAGE_MIN_W = 900          # a finished image; the progressive preview is smaller or blurred
SETTLE_S = 6               # no stop button and an unchanged image src for this long = finished
LOCK_STALE_S = 20 * 60


def cdp_port() -> int:
    if os.environ.get("CHATGPT_CDP_PORT"):
        return int(os.environ["CHATGPT_CDP_PORT"])
    try:
        return int(json.loads((STATE / "browser.json").read_text(encoding="utf-8"))["port"])
    except Exception:
        return 9222


def conversation_id(url: str) -> str | None:
    """The id in https://chatgpt.com/c/<id>[?...], else None (a new chat has no id yet)."""
    m = re.search(r"/c/([0-9a-fA-F-]{20,})", url or "")
    return m.group(1) if m else None


def image_kind(data: bytes) -> str | None:
    """File extension for the image bytes, or None when they are not an image at all
    (an HTML error page fetched from an expired URL must never be saved as art)."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def image_prompt(prompt: str, aspect: str = "landscape 16:9 (wide)") -> str:
    """The wording sent for ONE image. The 'exactly one' line is what stops ChatGPT from
    offering a grid or asking which variant we want."""
    return (prompt.strip() + f"\n\nGenerate exactly ONE image now, {aspect}. "
            "No text, letters, numbers, logos or watermarks inside the image. "
            "Do not ask questions; just create it.")


@contextlib.contextmanager
def image_lock(wait_s: float = 0):
    """Exclusive lock file so two desk processes never generate images at the same time.
    Yields True when held, False when another holder is alive after `wait_s`."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + wait_s
    held = False
    while True:
        try:
            fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()} {time.time():.0f}".encode())
            os.close(fd)
            held = True
            break
        except FileExistsError:
            try:
                if time.time() - LOCK.stat().st_mtime > LOCK_STALE_S:
                    LOCK.unlink()          # a crashed holder; its chat may need a manual delete
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() >= deadline:
                break
            time.sleep(5)
    try:
        yield held
    finally:
        if held:
            with contextlib.suppress(FileNotFoundError):
                LOCK.unlink()


# ------------------------------------------------------------------ browser plumbing

@contextlib.contextmanager
def _window(url: str):
    """A fresh window of the shared debate Chrome (own window, not a background tab: Chrome
    throttles background tabs). Closed on exit whatever happened."""
    from playwright.sync_api import sync_playwright   # optional dep, imported where used
    pw = sync_playwright().start()
    page = None
    try:
        # 90 s: Playwright attaches to EVERY target, and a throttled background tab of another
        # session took 31 s to answer on 2026-12-04 (30 s failed all 6 brand images)
        browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port()}", timeout=90000)
        ctx = browser.contexts[0]
        cdp = browser.new_browser_cdp_session()
        with ctx.expect_page(timeout=30000) as info:
            cdp.send("Target.createTarget", {"url": "about:blank", "newWindow": True})
        page = info.value
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(5000)
        yield page
    finally:
        if page is not None:
            with contextlib.suppress(Exception):
                page.close()
        with contextlib.suppress(Exception):
            pw.stop()


def _logged_out(page) -> bool:
    return page.locator('button:has-text("Log in"), a:has-text("Log in")').count() > 0


def _type_and_send(page, text: str) -> bool:
    box = page.locator(COMPOSER).first
    box.wait_for(timeout=30000)
    box.click()
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    page.keyboard.insert_text(text)
    page.wait_for_timeout(1500)
    got = " ".join((box.inner_text() or "").split())
    if got != " ".join(text.split()):
        # a very long insert may become a "pasted text" chip; an empty composer with an
        # enabled Send button is that case
        if got:
            print(f"[desk] composer mismatch: want {len(text)} chars, got {len(got)}")
            return False
    for _ in range(30):
        btn = page.locator(SEND).first
        if btn.count() and btn.is_enabled():
            btn.click()
            return True
        page.wait_for_timeout(1000)
    print("[desk] Send button never enabled")
    return False


def _generating(page) -> bool:
    # only a VISIBLE stop button counts: a hidden one left in the DOM must not hold a finished image
    try:
        return bool(page.evaluate(
            "(sel) => Array.from(document.querySelectorAll(sel)).some(b => b.offsetParent !== null)", STOP))
    except Exception:
        return page.locator(STOP).count() > 0


def _wait_text(page, limit_s: float) -> str | None:
    t0 = time.monotonic()
    page.wait_for_timeout(4000)
    quiet = 0
    while time.monotonic() - t0 < limit_s:
        if _generating(page):
            quiet = 0
        else:
            quiet += 1
            turns = page.locator(ASSISTANT)
            if quiet >= 3 and turns.count():
                txt = turns.last.inner_text().strip()
                if txt:
                    return txt
        page.wait_for_timeout(2000)
    print("[desk] text reply timed out")
    return None


_BEST_IMG_JS = """() => {
  const turns = document.querySelectorAll('[data-message-author-role="assistant"], [data-content-search-unit-key$=":assistant"], [data-turn-key]');
  const root = turns.length ? turns[turns.length - 1] : document;
  let best = null;
  for (const im of document.querySelectorAll('main img')) {
    const s = im.currentSrc || im.src || '';
    // 2026-12-04: the finished image is a blob: URL whose alt is "Generated image 1"
    const gen = /^generated image/i.test(im.alt || '');
    if (!gen && !/estuary|oaiusercontent|backend-api\\/files/.test(s)) continue;
    if (!im.complete || !im.naturalWidth) continue;
    if (!best || im.naturalWidth > best.w) best = {src: s, w: im.naturalWidth, h: im.naturalHeight};
  }
  return best;
}"""

_FETCH_JS = """async (src) => {
  const r = await fetch(src, {credentials: 'include'});
  if (!r.ok) return {ok: false, status: r.status};
  const b = new Uint8Array(await r.arrayBuffer());
  let s = '';
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
  return {ok: true, b64: btoa(s), type: r.headers.get('content-type') || ''};
}"""

# Same call the ChatGPT sidebar's "Delete" makes. The access token is read and used inside the
# page; it never reaches Python, a log or a file.
_DELETE_JS = """async (cid) => {
  const s = await (await fetch('/api/auth/session', {credentials: 'include'})).json();
  if (!s || !s.accessToken) return {ok: false, why: 'no session'};
  const h = {'Authorization': 'Bearer ' + s.accessToken, 'Content-Type': 'application/json'};
  const r = await fetch('/backend-api/conversation/' + cid,
                        {method: 'PATCH', headers: h, body: JSON.stringify({is_visible: false})});
  const l = await fetch('/backend-api/conversations?offset=0&limit=50&order=updated', {headers: h});
  let listed = null;
  if (l.ok) { const j = await l.json(); listed = (j.items || []).some(it => it.id === cid); }
  return {ok: r.ok, status: r.status, still_listed: listed};
}"""


def _wait_image(page, limit_s: float) -> dict | None:
    t0 = time.monotonic()
    page.wait_for_timeout(8000)
    last_src, stable = None, 0.0
    while time.monotonic() - t0 < limit_s:
        best = page.evaluate(_BEST_IMG_JS)
        busy = _generating(page)
        if os.environ.get("AI_DESK_VERBOSE"):
            print(f"[desk] t={time.monotonic() - t0:5.0f}s busy={busy} "
                  f"best={(best or {}).get('w')}x{(best or {}).get('h')} "
                  f"src={str((best or {}).get('src'))[:48]} stable={stable}", flush=True)
        if best and best["w"] >= IMAGE_MIN_W and not busy:
            if best["src"] == last_src:
                stable += 2
                if stable >= SETTLE_S:
                    return best
            else:
                last_src, stable = best["src"], 0.0
        elif not busy and time.monotonic() - t0 > 90 and not best:
            # finished talking without an image (a refusal or a question): give up early
            txt = page.locator(ASSISTANT).last.inner_text() if page.locator(ASSISTANT).count() else ""
            if txt.strip():
                print(f"[desk] no image; reply starts: {txt.strip()[:160]!r}")
                _debug(page, "no_image")
                return None
        page.wait_for_timeout(2000)
    print("[desk] image timed out")
    _debug(page, "image_timeout")
    return None


_IMGS_JS = """() => ({imgs: Array.from(document.querySelectorAll('img')).map(im => ({
  src: (im.currentSrc || im.src || '').split('?')[0].slice(0, 90), alt: (im.alt || '').slice(0, 40),
  w: im.naturalWidth, h: im.naturalHeight, done: im.complete, inMain: !!im.closest('main')})),
  stop: Array.from(document.querySelectorAll('button[data-testid="stop-button"], button[aria-label^="Stop"]'))
    .map(b => [b.getAttribute('aria-label'), b.getAttribute('data-testid'), b.offsetParent !== null]),
  url: location.pathname})"""


def _debug(page, label: str) -> None:
    """Screenshot + image inventory, kept on this PC only (desk log folder), so a changed
    ChatGPT page can be repaired without re-running a costly generation."""
    d = Path(os.environ.get("AI_DESK_DEBUG", Path.home() / "AI-PULSE-desk" / "_debug"))
    try:
        d.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        page.screenshot(path=str(d / f"{stamp}_{label}.png"))
        (d / f"{stamp}_{label}.json").write_text(json.dumps(page.evaluate(_IMGS_JS), indent=1),
                                                 encoding="utf-8")
        print(f"[desk] debug saved to {d} ({stamp}_{label})")
    except Exception as e:
        print(f"[desk] debug capture failed: {type(e).__name__}")


def delete_chat(page, cid: str | None) -> bool:
    if not cid:
        return True
    try:
        r = page.evaluate(_DELETE_JS, cid)
    except Exception as e:
        print(f"[desk] delete failed: {type(e).__name__}")
        return False
    ok = bool(r.get("ok")) and r.get("still_listed") is not True
    print(f"[desk] chat {cid[:8]}... deleted={ok} (status {r.get('status')}, listed={r.get('still_listed')})")
    return ok


# Deleting a conversation does NOT remove its generated image from the Library ("Space" ->
# Images), verified 2026-12-04: 3 of the day's images were still listed after their chats were
# gone. Every Library item carries `origination_thread_id` (= the chat id), so only the images
# of OUR chat are matched, then removed with the same call the Library's own delete makes,
# `soft_delete=false` (permanent, not Trash). The token stays inside the page.
_LIB_PURGE_JS = """async ([prefixes, waitMs]) => {
  const s = await (await fetch('/api/auth/session', {credentials: 'include'})).json();
  if (!s || !s.accessToken) return {ok: false, why: 'no session'};
  const h = {'Authorization': 'Bearer ' + s.accessToken, 'Content-Type': 'application/json'};
  const mine = it => prefixes.some(p => (it.origination_thread_id || '').startsWith(p));
  const list = async () => {
    let items = [], cursor = null;
    for (let page = 0; page < 4; page++) {
      const r = await fetch('/backend-api/files/library', {method: 'POST', headers: h,
                            body: JSON.stringify({limit: 50, cursor})});
      if (!r.ok) return {status: r.status, items: null};
      const j = await r.json(); items = items.concat(j.items || []);
      if (!j.cursor) break; cursor = j.cursor;
    }
    return {status: 200, items};
  };
  let found = [], t0 = Date.now(), last = null;
  do {   // a new image can take a few seconds to be indexed into the Library
    last = await list();
    if (last.items) found = last.items.filter(mine);
    if (found.length || Date.now() - t0 > waitMs) break;
    await new Promise(r => setTimeout(r, 3000));
  } while (true);
  if (!last.items) return {ok: false, why: 'list status ' + last.status};
  const deleted = [];
  for (const it of found) {
    const r = await fetch('/backend-api/files/library/files/' + it.id + '?soft_delete=false',
                          {method: 'DELETE', headers: h});
    deleted.push({status: r.status, image: it.library_file_category === 'image'});
  }
  const after = await list();
  const left = after.items ? after.items.filter(mine).length : null;
  const tr = await fetch('/backend-api/files/library/trash', {method: 'POST', headers: h,
                         body: JSON.stringify({limit: 50, include_files: true, include_pages: false})});
  let inTrash = null;
  if (tr.ok) { const j = await tr.json(); inTrash = (j.items || []).filter(mine).length; }
  return {ok: deleted.every(d => d.status < 300) && left === 0 && !inTrash,
          found: found.length, deleted, left, in_trash: inTrash};
}"""


def purge_library(page, cids: list[str], wait_s: float = 30) -> dict:
    """Permanently delete the Library media of the given chats (ids or 8+ char prefixes).
    {"ok", "found", "left", "in_trash"}; ok=False when the list call failed (unverified)."""
    prefixes = [c for c in cids if c and len(c) >= 8]
    if not prefixes:
        return {"ok": True, "found": 0}
    try:
        r = page.evaluate(_LIB_PURGE_JS, [prefixes, int(wait_s * 1000)])
    except Exception as e:
        return {"ok": False, "why": type(e).__name__}
    print(f"[desk] library media: found={r.get('found')} left={r.get('left')} "
          f"in_trash={r.get('in_trash')} ok={r.get('ok')} {r.get('why') or ''}".rstrip())
    return r


# ------------------------------------------------------------------ public seams

def ask_text(prompt: str, limit_s: float = TEXT_WAIT_S) -> str | None:
    """One temporary-chat answer, or None."""
    try:
        with _window(TEMP_URL) as page:
            if _logged_out(page):
                print("[desk] ChatGPT is logged out in the desk browser - the owner must log in")
                return None
            if not _type_and_send(page, prompt):
                return None
            return _wait_text(page, limit_s)
    except Exception as e:
        print(f"[desk] ask_text failed: {type(e).__name__}: {str(e)[:200]}")
        return None


def make_image(prompt: str, out_base: Path, limit_s: float = IMAGE_WAIT_S,
               aspect: str = "landscape 16:9 (wide)") -> dict | None:
    """Exactly one image: generate -> save -> delete the chat -> delete its Library media -> close.
    Returns {"path", "w", "h", "seconds", "chat_deleted", "library_deleted", "library_found"}
    or None. `out_base` gets the real extension."""
    with image_lock(wait_s=limit_s) as held:
        if not held:
            print("[desk] another image job holds the lock - skipped (never two in parallel)")
            return None
        t0 = time.monotonic()
        try:
            with _window(CHAT_URL) as page:
                if _logged_out(page):
                    print("[desk] ChatGPT is logged out in the desk browser - the owner must log in")
                    return None
                if not _type_and_send(page, image_prompt(prompt, aspect)):
                    return None
                cid = None
                best = None
                try:
                    best = _wait_image(page, limit_s)
                    cid = conversation_id(page.url)
                    saved = None
                    if best:
                        got = page.evaluate(_FETCH_JS, best["src"])
                        data = base64.b64decode(got["b64"]) if got.get("ok") else b""
                        ext = image_kind(data)
                        if ext:
                            out = Path(out_base).with_suffix("." + ext)
                            out.parent.mkdir(parents=True, exist_ok=True)
                            out.write_bytes(data)          # on disk BEFORE the chat is touched
                            saved = out
                        else:
                            print(f"[desk] fetched bytes are not an image (status {got.get('status')})")
                finally:
                    cid = cid or conversation_id(page.url)
                    deleted = delete_chat(page, cid)
                    # owner rule 2026-12-04: the chat goes WITH its media - Library copy too
                    lib = purge_library(page, [cid]) if cid else {"ok": True, "found": 0}
                if not saved:
                    return None
                return {"path": str(saved), "w": best["w"], "h": best["h"],
                        "seconds": round(time.monotonic() - t0, 1), "chat_deleted": deleted,
                        "library_deleted": bool(lib.get("ok")), "library_found": lib.get("found")}
        except Exception as e:
            print(f"[desk] make_image failed: {type(e).__name__}: {str(e)[:200]}")
            return None
