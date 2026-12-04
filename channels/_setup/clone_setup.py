"""Drive a clone channel's one-time setup in its own logged-in Chrome over CDP.

Built from the steps that worked for cl-space (port 9241) and cl-history (port 9242) on
2026-12-04; see docs/CLONES-SETUP-LOG.md. Intended next use: cl-world on port 9243.

    py -3 channels/_setup/clone_setup.py --channel cl-world --port 9243 <step>

steps, in order:
  channel      create the YouTube channel (name + handle from channels/<id>.json; the
               handle falls back to <handle>.<word>/<handle>_<word> when taken)
  description  set the channel description (assembled from the json's own fields)
  branding     upload assets/channels/<id>/brand/banner_2560x1440.* and logo_800.png
  cloud        Cloud ToS + project <id>-yt + enable YouTube Data API v3
  consent      Google Auth Platform branding (External) + Desktop client ->
               channels/<id>/client_secret.json + the channel Gmail as test user
  token        run scripts/factverse_engine.py auth and click the consent in this profile

Rules it keeps: one tab of its own per step, closed at the end without unload prompts
(a Studio tab that is re-attached after a disconnect hangs the whole CDP connection);
stops when free RAM < 1.5 GB; never prints a key or secret; never touches passwords,
billing or "Start free". If Google shows a password / phone / captcha / "verify it's you"
page the step stops and prints what the owner must click.
Requires: playwright (py -3) and, for `token`, google-auth-oauthlib in the Python that
runs the engine.
"""
import argparse, ctypes, json, os, pathlib, re, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
STOP_WORDS = ("Enter your password", "Verify it's you", "verify it’s you", "Confirm you're not a robot",
              "Enter a phone number", "Get a verification code", "captcha")


class _Mem(ctypes.Structure):
    _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                ("avail", ctypes.c_ulonglong), ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong),
                ("c", ctypes.c_ulonglong), ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]


def ram_guard():
    m = _Mem(); m.l = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    if m.avail / 2**30 < 1.5:
        raise SystemExit(f"RAM guard: {m.avail / 2**30:.2f} GB free < 1.5 GB - stopped")


def guard_page(page):
    t = page.inner_text("body")
    hit = [w for w in STOP_WORDS if w.lower() in t.lower()]
    if hit:
        raise SystemExit(f"OWNER NEEDED: Google asks '{hit[0]}' in this Chrome window - "
                         "owner must complete it, then re-run this step")


def vis(page, sel, text):
    return [b for b in page.locator(sel).all() if b.is_visible() and b.inner_text().strip() == text]


def clear_backdrop(page):
    for _ in range(4):
        if page.locator("tp-yt-iron-overlay-backdrop.opened").count() == 0:
            return
        page.keyboard.press("Escape"); time.sleep(1.5)


def ch_cfg(cid):
    return json.loads((ROOT / "channels" / f"{cid}.json").read_text(encoding="utf-8"))


def description(cfg):
    # every word comes from the channel json: tagline, niche, themes, banner promise
    return (f"{cfg['channel_tagline']}.\n\n"
            f"Documentary explainers on {cfg['niche']}: {cfg['niche_themes']}.\n\n"
            f"{cfg['banner_promise'].capitalize()}.")


def channel_id_of(page):
    m = re.search(r"/channel/(UC[\w-]{22})", page.url)
    return m.group(1) if m else ""


# ------------------------------------------------------------------ steps
def step_channel(page, cid, cfg, email):
    page.goto("https://www.youtube.com/account", wait_until="domcontentloaded"); time.sleep(4)
    guard_page(page)
    page.get_by_text("Create a channel", exact=True).first.click(); time.sleep(4)
    ins = [i for i in page.locator("input").all() if i.is_visible()
           and i.get_attribute("type") not in ("checkbox", "radio", "hidden", "file")]
    name, handle = ins[-2], ins[-1]
    name.click(); name.press("Control+a"); name.type(cfg["channel_name"], delay=30)
    base = cfg["channel_handle"]
    words = cfg["niche"].split()[0].strip(",").lower()
    for h in (base, f"{base}.{words}", f"{base}_{words}", base + words, email.split("@")[0]):
        handle.click(); handle.press("Control+a"); handle.type(h, delay=40); time.sleep(4)
        if "isn't available" not in page.inner_text("body"):
            break
    else:
        raise SystemExit("no free handle among the candidates - pick one by hand")
    print("handle:", handle.input_value())
    page.get_by_role("button", name="Create channel").last.click(); time.sleep(10)
    print("channel url:", page.url)


def _studio(page, ucid, tail="editing/profile"):
    page.goto(f"https://studio.youtube.com/channel/{ucid}/{tail}", wait_until="domcontentloaded")
    time.sleep(6); clear_backdrop(page)


def _publish(page):
    """False when there is nothing to publish: a disabled button BEFORE the click means Studio
    never registered the change (it used to read as success on cl-world, 2026-12-04)."""
    pub = page.locator("#publish-button")
    pub.wait_for(timeout=20000)
    if pub.get_attribute("aria-disabled") == "true":
        return False
    pub.click(timeout=10000)
    for _ in range(40):
        time.sleep(2)
        if pub.get_attribute("aria-disabled") == "true":
            return True
    return False


def step_description(page, cid, cfg, email, ucid):
    _studio(page, ucid)
    box = page.locator("[aria-label*='Tell viewers']").first
    box.wait_for(timeout=20000); box.scroll_into_view_if_needed(); box.click()
    page.keyboard.press("Control+a"); page.keyboard.press("Delete")
    for j, line in enumerate(description(cfg).split("\n")):
        if j: page.keyboard.press("Enter")
        if line: page.keyboard.insert_text(line)
    sent = _publish(page)
    _studio(page, ucid)                       # reload: only what Studio shows again was saved
    again = page.locator("[aria-label*='Tell viewers']").first
    again.wait_for(timeout=20000)
    saved = description_saved(description(cfg), again.inner_text())
    print("published:", sent, "| read back after reload:", saved)
    if not saved:
        raise SystemExit("description NOT saved - open Studio > Customisation and check")


def description_saved(wanted: str, shown: str) -> bool:
    """PURE: every line we typed is on the reloaded page."""
    have = " ".join(str(shown).split())
    lines = [" ".join(x.split()) for x in str(wanted).splitlines() if x.strip()]
    return bool(lines) and all(x in have for x in lines)


def _dialogs(page):
    return page.evaluate(r"""() => [...document.querySelectorAll('tp-yt-paper-dialog, ytcp-dialog, [role=dialog]')].filter(d=>d.offsetParent||getComputedStyle(d).display!='none').map(d=>(d.innerText||'').trim().replace(/\s+/g,' ').slice(0,120)).filter(Boolean)""")


def _btns(page):
    return [(b, b.inner_text().strip()) for b in page.locator("ytcp-button").all()
            if b.is_visible() and b.inner_text().strip() in ("Upload", "Change", "Remove")]


def _upload(page, btn, path, want):
    with page.expect_file_chooser(timeout=15000) as fc:
        btn.click()
    fc.value.set_files(str(path))
    d = []
    for _ in range(15):
        time.sleep(1); d = _dialogs(page)
        if any("Done" in x for x in d): break
    # the page has THREE image slots (banner, picture, video watermark): check the dialog
    if not any(want in x.lower() for x in d):
        raise SystemExit(f"wrong upload dialog for {want}: {d[:1]}")
    [b for b in page.locator("#done-button").all() if b.is_visible()][-1].click(); time.sleep(5)


def step_branding(page, cid, cfg, email, ucid):
    brand = ROOT / "assets" / "channels" / cid / "brand"
    banner = next(iter(sorted(brand.glob("banner_2560x1440.*"))), ROOT / "assets" / "channels" / cid / "banner_youtube.png")
    logo = brand / "logo_800.png"
    if not logo.exists():
        raise SystemExit(f"no {logo} - ask the brand chat for it")
    _studio(page, ucid)
    b0 = _btns(page)
    _upload(page, b0[0][0], banner, "banner")
    b1 = _btns(page)
    i = [k for k, (_, t) in enumerate(b1) if t == "Remove"][0]   # the button after the banner's Remove
    _upload(page, b1[i + 1][0], logo, "picture")
    sent = _publish(page)
    _studio(page, ucid)                       # reload: an unsaved image is gone after this
    for _ in range(10):
        kept = sum(1 for _, t in _btns(page) if t == "Remove")
        if kept >= 2:                         # banner and picture both hold an image
            break
        time.sleep(2)
    print("published:", sent, "| image slots filled after reload:", kept,
          "| banner:", banner.name, "| picture:", logo.name)
    if not sent or kept < 2:
        raise SystemExit("branding NOT saved - open Studio > Customisation and check")


def step_cloud(page, cid, cfg, email):
    pid = f"{cid}-yt"
    page.goto("https://console.cloud.google.com/projectcreate", wait_until="domcontentloaded"); time.sleep(10)
    guard_page(page)
    agree = page.get_by_role("button", name=re.compile("Agree and continue", re.I))
    if agree.count():
        [c for c in page.locator("input[type=checkbox]").all() if c.is_visible()][0].check()
        agree.click(); time.sleep(6)
    page.get_by_label(re.compile("Project name", re.I)).first.fill(pid); time.sleep(3)
    m = re.search(r"Project ID: ([a-z0-9\-]+)", page.inner_text("body"))
    print("project id:", m.group(1) if m else "?")
    [b for b in page.get_by_role("button", name=re.compile(r"^\s*Create\s*$")).all() if b.is_visible()][0].click()
    time.sleep(25)
    page.goto(f"https://console.cloud.google.com/apis/library/youtube.googleapis.com?project={pid}",
              wait_until="domcontentloaded"); time.sleep(14)
    en = vis(page, "button", "Enable")
    if en:
        en[0].click(); time.sleep(25)
    print("api enabled:", "Disable API" in page.inner_text("body"))


def step_consent(page, cid, cfg, email):
    pid = f"{cid}-yt"
    page.goto(f"https://console.cloud.google.com/auth/overview/create?project={pid}", wait_until="domcontentloaded")
    time.sleep(12)
    got = vis(page, "button", "Got it")
    if got: got[0].click(); time.sleep(1)
    page.get_by_label(re.compile("App name", re.I)).first.fill(cfg["channel_name"]); time.sleep(1)
    page.get_by_label(re.compile("User support email", re.I)).first.click(); time.sleep(2)
    page.get_by_role("option", name=re.compile(re.escape(email))).first.click(); time.sleep(1)
    vis(page, "button", "Next")[0].click(); time.sleep(3)
    page.get_by_text("External", exact=True).first.click(); time.sleep(1)
    vis(page, "button", "Next")[0].click(); time.sleep(3)
    em = [i for i in page.locator("input[aria-label='Text field for emails']").all() if i.is_visible()][-1]
    em.click(); em.type(email, delay=20); em.press("Enter"); time.sleep(1)
    vis(page, "button", "Next")[0].click(); time.sleep(3)
    [c for c in page.locator("input[type=checkbox]").all() if c.is_visible()][-1].check(); time.sleep(1)
    c = vis(page, "button", "Continue")
    if c: c[0].click(); time.sleep(2)
    vis(page, "button", "Create")[0].click(); time.sleep(15)
    # Desktop OAuth client; the secret is read from the one-time dialog and written, never printed
    page.goto(f"https://console.cloud.google.com/auth/clients/create?project={pid}", wait_until="domcontentloaded")
    time.sleep(12)
    page.get_by_label(re.compile("Application type", re.I)).first.click(); time.sleep(2)
    page.get_by_role("option", name=re.compile("Desktop app", re.I)).first.click(); time.sleep(2)
    page.get_by_label(re.compile(r"^Name", re.I)).first.fill(f"{cid} desktop"); time.sleep(1)
    vis(page, "button", "Create")[0].click(); time.sleep(10)
    ds = page.locator("mat-dialog-container, [role=dialog]")
    blob = ds.nth(ds.count() - 1).inner_text()
    cids = set(re.findall(r"\d+-[a-z0-9]+\.apps\.googleusercontent\.com", blob))
    secs = set(re.findall(r"GOCSPX-[\w\-]+", blob))
    if len(cids) != 1 or len(secs) != 1:
        raise SystemExit("could not read the client id/secret from the dialog - download the JSON by hand")
    out = ROOT / "channels" / cid / "client_secret.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"installed": {
        "client_id": cids.pop(), "project_id": pid,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": "https://oauth2.googleapis.com/token",
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        "client_secret": secs.pop(), "redirect_uris": ["http://localhost"]}}), encoding="utf-8")
    print("wrote", out.relative_to(ROOT))
    ok = vis(page, "button", "OK")
    if ok: ok[0].click(); time.sleep(2)
    # test user (the app stays in Testing until a privacy-policy URL exists - see the log)
    page.goto(f"https://console.cloud.google.com/auth/audience?project={pid}", wait_until="domcontentloaded")
    time.sleep(12)
    [b for b in page.locator("button").all() if b.is_visible() and "Add users" in b.inner_text()][0].click()
    time.sleep(3)
    em = page.locator("input[aria-label='Text field for emails']").last
    em.click(); em.type(email, delay=20); time.sleep(1); em.press("Enter"); time.sleep(2); em.press("Tab"); time.sleep(1)
    vis(page, "button", "Save")[0].click(); time.sleep(12)
    m = re.search(r"\d+ users? \(\d+ test, \d+ other\)", page.inner_text("body"))
    print("test users:", m.group(0) if m else "?")


def step_token(page, cid, cfg, email, py):
    urlfile = ROOT / "temp" / f"_auth_url_{cid}.txt"
    urlfile.unlink(missing_ok=True)
    wrap = pathlib.Path(__file__).with_name("auth_wrap.py")
    env = dict(os.environ, FV_CHANNEL=cid, PYTHONIOENCODING="utf-8")
    proc = subprocess.Popen([py, str(wrap), str(urlfile)], cwd=str(ROOT), env=env)
    for _ in range(60):
        if urlfile.exists(): break
        time.sleep(1)
    page.goto(urlfile.read_text().strip(), wait_until="domcontentloaded"); time.sleep(8)
    guard_page(page)
    page.get_by_text(email).first.click(timeout=10000); time.sleep(8)
    page.get_by_role("button", name=re.compile("^Continue$")).first.click(timeout=10000); time.sleep(8)
    page.get_by_text("Select all", exact=True).first.click(timeout=10000); time.sleep(1)
    page.get_by_role("button", name=re.compile("^Continue$")).first.click(timeout=10000); time.sleep(10)
    proc.wait(timeout=60)
    urlfile.unlink(missing_ok=True)
    print("token:", (ROOT / "channels" / cid / "youtube_token.pickle").exists())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--port", required=True, type=int)
    ap.add_argument("--email", required=True, help="the Gmail signed in to that Chrome profile")
    ap.add_argument("--ucid", default="", help="UC... channel id (steps description/branding)")
    ap.add_argument("--python", default=sys.executable, help="Python with google-auth-oauthlib (token)")
    ap.add_argument("step", choices=["channel", "description", "branding", "cloud", "consent", "token"])
    a = ap.parse_args()
    ram_guard()
    cfg = ch_cfg(a.channel)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{a.port}")
        page = b.contexts[0].new_page()
        try:
            if a.step == "channel":
                step_channel(page, a.channel, cfg, a.email)
            elif a.step in ("description", "branding"):
                if not a.ucid:
                    raise SystemExit("--ucid UC... is required (printed by the channel step)")
                (step_description if a.step == "description" else step_branding)(page, a.channel, cfg, a.email, a.ucid)
            elif a.step == "cloud":
                step_cloud(page, a.channel, cfg, a.email)
            elif a.step == "consent":
                step_consent(page, a.channel, cfg, a.email)
            elif a.step == "token":
                step_token(page, a.channel, cfg, a.email, a.python)
        finally:
            page.close(run_before_unload=False)


if __name__ == "__main__":
    main()
