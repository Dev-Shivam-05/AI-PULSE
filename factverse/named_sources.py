"""Order 0101-YTNEWS: a news script names who said what, when and with which number.

Three jobs, all pure code (no network, no LLM):
  * `record` / `stamp`: source name, URL and date of the FETCHED page, put on every news scene.
    The model never writes them: a planted URL or date is overwritten.
  * `refused` / `enforce`: a sentence with a name, date, number or quote that the fetched material does
    not hold is taken out. gates.fact_check still reads the script afterwards; this is the floor below it.
  * `lint`: the opening and the numbered points the writer was ordered to produce. Advice for the
    repair passes, never a reason to block a day (spec v3-R D8: only truth, rights and render block).
"""
from __future__ import annotations

import datetime as _dt
import html
import json
import re
from urllib.parse import urlparse

from factverse import config as fv

WPS = 2.5               # ai_pipeline.BUDGET_WPS: the slowest narrator, so a word limit here is a safe time limit
FIRST_15_S = 37         # words: 15 s * 2.5
FIRST_35_S = 87         # words: 35 s * 2.5
FIRST_3_MIN = 450       # words: 180 s * 2.5
NAMED_MIN = 8           # sentences of the first 3 minutes that name a findable source (the order's figure)
POINTS_MIN = 3          # numbered points in a 4-6 minute video
COPY_RUN = 6            # words in a row the writer may share with the source outside quotation marks
QUOTE_WORDS = 3         # a shorter quoted phrase is a term, not a quotation

MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december")
_MONTH = {m: i for i, m in enumerate(MONTHS, 1)} | {m[:3]: i for i, m in enumerate(MONTHS, 1)} | {"sept": 9}
_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_SCALE = {"hundred": 1e2, "thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12,
          "k": 1e3, "m": 1e6, "b": 1e9}
_ORDINAL = {w: i for i, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "
    "fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1)} | {"thirtieth": 30}

# Words that count the script's own parts, not something in the world.
_PARTS = ("things?|points?|reasons?|questions?|parts?|sides?|ways?|facts?|numbers?|stories|story|takeaways?|"
          "ideas?|steps?|lessons?|problems?|answers?|pieces?|claims?|views?|camps?|more|of (?:them|these|those)")
# Capitalised, but nobody's name.
_GENERIC = {"ai", "a.i", "i", "ceo", "cto", "cfo", "api", "apis", "url", "llm", "llms", "gpu", "gpus", "cpu",
            "cpus", "ml", "it", "pc", "pcs", "ui", "ok", "tv", "faq", "id", "q", "a", "b", "youtube", "internet"}
# Names a viewer knows: refused wherever they stand, also as the first word of a sentence.
_KNOWN = {"google", "microsoft", "meta", "apple", "amazon", "nvidia", "openai", "anthropic", "tesla", "samsung",
          "intel", "amd", "ibm", "oracle", "deepmind", "deepseek", "mistral", "perplexity", "xai", "grok",
          "gemini", "claude", "chatgpt", "gpt", "copilot", "llama", "qwen", "alibaba", "baidu", "tencent",
          "bytedance", "tiktok", "facebook", "instagram", "twitter", "reddit", "github", "reuters", "bloomberg",
          "techcrunch", "wired", "forbes", "cnbc", "bbc", "altman", "musk", "zuckerberg", "nadella", "pichai",
          "amodei", "huang", "stanford", "harvard", "mit", "nasa", "fbi", "ftc"}
# First words of a sentence that are never a name.
_OPENERS = set("""a about above according after again against all almost already also although always among an and
another any anyone anything are around as at away back be because been before behind below beside besides between
both but by can case could critics despite did do does during each early either else enough even ever every everyone
everything except few finally first for former forget from further given had has have he hence her here hers his how
however i if imagine in indeed inside instead into is it its just last late later least less let like long look
many maybe me meanwhile might mine more moreover most much must my neither never nevertheless next no nobody none
nor not nothing now of off often on once one only or other others otherwise our out outside over part perhaps point
put rather read remember right same say second see seen several shall she should since so some someone something
sometimes soon still such take than that the their them then there therefore these they think third this those
though three through thus to today together too toward two under unless unlike until up upon us very was watch we
were what whatever when whenever where whereas whether which while who whoever whole whom whose why will with within
without would yes yesterday yet you your""".split())
_SAYS = (r"said|says|wrote|writes|posted|announced|told|reported|reports|argues|argued|warned|warns|claims|claimed|"
         r"found|noted|published|released|launched|confirmed|denied|explained|believes?")
_CONTRACTED = {"it's", "that's", "here's", "what's", "there's", "let's", "who's", "he's", "she's", "where's",
               "how's", "when's", "one's", "everyone's", "nobody's", "someone's"}


def _plain(text) -> str:
    t = str(text or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    t = t.replace("\xa0", " ").replace("\u202f", " ")           # "$5&nbsp;billion"
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = re.sub(r"(?<=\d) ?(bn|mn|tn)\b", lambda m: {"bn": " billion", "mn": " million", "tn": " trillion"}[m.group(1)], t)
    return re.sub(r"\bper ?cent\b", "%", t, flags=re.I)


_ABBR = re.compile(r"\b(?:Dr|Mr|Mrs|Ms|Prof|Inc|Corp|Ltd|Co|vs|St|No|Jr|Sr|[A-Z]|U\.S|U\.K|a\.m|p\.m)\.$")


def sentences(text: str) -> list[str]:
    """Sentences as written. An abbreviation ("Dr. Chen", "U.S. agencies") does not end one."""
    out: list[str] = []
    for part in re.split(r"(?<=[.?!])[\"'”’)]*\s+|\n+", str(text or "").strip()):
        if out and _ABBR.search(out[-1]):
            out[-1] += " " + part
        elif part:
            out.append(part)
    return out


# --------------------------------------------------------------- the fetched page's own record
# Publishers of our own feeds (intelligence/sources.py AI_FEEDS) whose pages may not name themselves.
PUBLISHERS = {"huggingface.co": "Hugging Face", "openai.com": "OpenAI", "anthropic.com": "Anthropic",
              "blog.google": "Google", "bair.berkeley.edu": "Berkeley AI Research", "theverge.com": "The Verge",
              "venturebeat.com": "VentureBeat", "techcrunch.com": "TechCrunch", "arxiv.org": "arXiv"}
# Anybody publishes here, so the platform itself reported nothing.
PLATFORMS = ("github.com", "github.io", "medium.com", "substack.com", "youtube.com", "youtu.be", "x.com", "twitter.com",
             "reddit.com", "news.ycombinator.com", "linkedin.com", "facebook.com", "wordpress.com", "blogspot.com")
_POST = "a post on "


def publisher(url: str, site: str = "") -> str:
    """Who published `url`, as the narrator says it. A page writes its own og:site_name, so "Reuters" on a random
    blog and orders to the writer both came through it (review YTNEWSREV B5). It counts only when all its letters
    stand in the registered domain ("The Verge", theverge.com); else the host is the name."""
    host = re.sub(r"[^a-z0-9.-]", "", (urlparse(str(url)).hostname or "").lower()).removeprefix("www.")
    if host in PUBLISHERS:
        return PUBLISHERS[host]
    platform = next((p for p in PLATFORMS if host == p or host.endswith("." + p)), "")
    if platform:
        return _POST + platform
    labels = host.split(".")[:-1]                       # without the top level domain, "co.uk" included
    if len(labels) > 1 and labels[-1] in ("co", "com", "org", "net", "ac", "gov", "edu"):
        labels.pop()
    letters = "".join(re.findall(r"\w", str(site).lower()))
    for own in (letters, letters.removeprefix("the")):
        if len(own) >= 3 and labels and own in labels[-1].replace("-", ""):
            return re.sub(r"[^\w .&'-]", "", str(site)).strip()[:60]
    return host[:60]


def page_meta(page: str) -> dict:
    """{"site", "title", "date"} of an HTML page: who publishes it, its own headline and its day, "" when it
    does not say."""
    def meta(*names) -> str:
        for n in names:
            for tag in re.findall(r"(?is)<meta\b[^>]*>", page):
                if re.search(rf"""(?i)\b(?:property|name|itemprop)\s*=\s*["']{re.escape(n)}["']""", tag):
                    m = re.search(r"""(?is)\bcontent\s*=\s*(?:"([^"]*)"|'([^']*)')""", tag)
                    if m and (m.group(1) or m.group(2)):
                        return html.unescape(m.group(1) or m.group(2)).strip()
        return ""
    page = str(page or "")
    day = meta("article:published_time", "datePublished", "og:published_time", "publish-date", "date")
    if not _iso_day(day):
        # JSON-LD counts only when the whole page agrees on one day: a related article carries its own, and a
        # <time> tag may belong to a sidebar (review YTNEWSREV B6). A wrong day spoken is worse than none.
        found = {d[:10] for d in re.findall(r'"datePublished"\s*:\s*"([^"]+)"', page)}
        day = found.pop() if len(found) == 1 else ""
    return {"site": re.sub(r"\s+", " ", meta("og:site_name", "application-name"))[:60],
            "title": re.sub(r"\s+", " ", meta("og:title"))[:200], "date": _iso_day(day)}


def _today() -> _dt.date:
    return _dt.datetime.now(_dt.timezone.utc).date()


def _iso_day(value) -> str:
    """The day of an ISO stamp, "" when it is none or lies after today."""
    m = re.match(r"\s*(\d{4})-(\d{2})-(\d{2})", str(value or ""))
    try:
        day = _dt.date(*map(int, m.groups())) if m else None
        return day.isoformat() if day and day <= _today() else ""
    except ValueError:
        return ""


def record(item: dict, meta: dict | None = None) -> dict:
    """The story's source: {"name", "url", "date", "headline"}. Every value comes from the fetched page
    or its publisher's own feed. On Hacker News and Reddit the title is typed by whoever SUBMITTED the link
    and the date is the day they did, so neither is used: the headline is then the page's own og:title
    (review YTNEWSREV B3: a typed "buys it for $9 billion" had become a source). Unknown stays ""."""
    meta = meta or {}
    url = str(item.get("url") or "")
    day = str(meta.get("date") or "")
    own_feed = str(item.get("source") or "").startswith(("blog/", "news/", "arxiv"))
    if not day and own_feed:
        from factverse.intelligence import signal_engine
        when = signal_engine._parse_dt(str(item.get("published") or ""))
        day = _iso_day(when.date().isoformat()) if when else ""
    return {"name": publisher(url, meta.get("site") or ""), "url": url, "date": day,
            "headline": str((item if own_feed else meta).get("title") or "")[:200], "feed": str(item.get("source") or "")[:60]}


def spoken_day(iso: str) -> str:
    """"2026-12-23" -> "December 23, 2026"."""
    try:
        d = _dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    return f"{MONTHS[d.month - 1].title()} {d.day}, {d.year}"


def source_lines(rec) -> str:
    """The record as the fact check reads it. The writer is ordered to say the date, and a page's date is
    often only in its markup, so without this line the checker would block a true date."""
    if not isinstance(rec, dict) or not rec.get("name"):
        return ""
    day = spoken_day(rec.get("date", ""))
    return (f"- publisher: {rec['name']}" + (f"\n- headline: {rec['headline']}" if rec.get("headline") else "")
            + (f"\n- published on: {day}" if day else ""))


def stamp(script: dict) -> dict:
    """Put the story's source on every scene. Called after each pass that rebuilds the scenes."""
    rec = script.get("story_source")
    if isinstance(rec, dict):
        for sc in script.get("scenes") or []:
            sc["source_name"], sc["source_url"], sc["source_date"] = rec["name"], rec["url"], rec["date"]
    return script


# --------------------------------------------------------------- dates and numbers
_M = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_D = (r"(?:\d{1,2}(?:st|nd|rd|th)?|(?:twenty|thirty)[- ](?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)|"
      + "|".join(_ORDINAL) + ")")
_DATES = re.compile(
    rf"\b(?P<m1>{_M})\.? (?:the )?(?P<d1>{_D})\b(?!\s?%)(?:,? (?P<y1>(?:19|20)\d\d)\b)?"
    rf"|\b(?:the )?(?P<d2>{_D}) (?:of )?(?P<m2>{_M})\b(?:,? (?P<y2>(?:19|20)\d\d)\b)?"
    rf"|\b(?P<m3>{_M})\.? (?:of )?(?P<y3>(?:19|20)\d\d)\b"
    rf"|\b(?P<y4>(?:19|20)\d\d)-(?P<m4>\d\d)-(?P<d4>\d\d)"
    rf"|(?<![\w.$-])(?P<y5>(?:19|20)\d\d)(?![\w%]|\.\d)"
    rf"|\b(?:in|since|last|this|early|late|mid|until|by|from|of|through) (?P<m6>{_M})\b", re.I)
_RELATIVE = re.compile(r"\b(?:yesterday|last night|this morning|earlier today|"
                       r"(?:last|this|next) (?:week|month|year|spring|summer|autumn|fall|winter)|"
                       r"(?:" + "|".join(_DAYS) + r"))\b", re.I)


def _day_no(raw) -> int:
    raw = str(raw or "").lower()
    if raw[:1].isdigit():
        return int(re.match(r"\d+", raw).group())
    tens, _, unit = raw.replace("-", " ").partition(" ")
    return _TENS[tens] + _ORDINAL[unit] if unit else _ORDINAL.get(raw, 0)


def _month_no(raw) -> int:
    raw = str(raw or "").lower()
    return int(raw) if raw.isdigit() else _MONTH.get(raw, 0) or _MONTH.get(raw[:3], 0)


def dates(text: str) -> list[tuple]:
    """[(year, month, day, raw, start, end)], 0 for a part that is not said."""
    out = []
    for m in _DATES.finditer(text):
        g = m.groupdict()
        y = next((int(g[k]) for k in ("y1", "y2", "y3", "y4", "y5") if g[k]), 0)
        mo = next((_month_no(g[k]) for k in ("m1", "m2", "m3", "m4", "m6") if g[k]), 0)
        d = next((_day_no(g[k]) for k in ("d1", "d2", "d4") if g[k]), 0)
        out.append((y, mo, d, m.group(0), m.start(), m.end()))
    return out


_NW = "|".join([*_UNITS, *_TENS, "hundred", "thousand", "million", "billion", "trillion"])
_NUMBERS = re.compile(
    r"(?<![\w.-])(?P<cur>[$€£] ?)?(?P<dig>\d+(?:\.\d+)?)(?:\s?(?P<suf>[KMB])\b|[- ](?P<sc>hundred|thousand|million|billion|trillion)\b)?"
    rf"|\b(?P<words>(?:half a (?=million|billion|trillion)|an? (?=hundred|thousand|million|billion|trillion))?(?:{_NW})(?:(?:[- ]| and )(?:{_NW}))*)\b", re.I)
_TAIL = re.compile(r"\s?(?:(?P<pct>%)|(?P<usd>dollars?|euros?|pounds?)\b)", re.I)


def _word_value(raw: str) -> float:
    total = cur = 0.0
    for w in re.split(r"[\s-]+", raw.lower()):
        if w in ("a", "an"):
            cur = cur or 1
        elif w == "half":
            cur = 0.5
        elif w in _UNITS:
            cur += _UNITS[w]
        elif w in _TENS:
            cur += _TENS[w]
        elif w == "hundred":
            cur = (cur or 1) * 100
        elif w in _SCALE:
            total += (cur or 1) * _SCALE[w]
            cur = 0
    return total + cur


def numbers(text: str) -> list[tuple]:
    """[(value, kind, raw, start, spelled)]; kind is "%", "$" or ""."""
    out = []
    for m in _NUMBERS.finditer(text):
        spelled = bool(m.group("words"))
        if spelled:
            value = _word_value(m.group("words"))
        else:
            value = float(m.group("dig")) * _SCALE.get((m.group("suf") or m.group("sc") or "").lower(), 1)
        tail = _TAIL.match(text, m.end())
        kind = "%" if tail and tail.group("pct") else "$" if m.group("cur") or (tail and tail.group("usd")) else ""
        out.append((value, kind, m.group(0).strip() + (tail.group(0) if tail else ""), m.start(), spelled))
    return out


_FRACTION = re.compile(r"\b(?:half|(?:a|one|two)[- ]thirds?|(?:a|one|three)[- ]quarters?) of\b|"
                       r"\b(?:twice|doubled?|tripled?|quadrupled?|tenfold)\b|"
                       r"\b(?:dozens|hundreds|thousands|millions|billions|trillions)\b", re.I)


# --------------------------------------------------------------- the material a script may speak from
class Material:
    """Everything the fetched page, its feed entry and its record say, ready to be looked up."""

    def __init__(self, grounding: str, rec: dict | None = None):
        rec = rec if isinstance(rec, dict) else {}
        day = spoken_day(rec.get("date", ""))
        self.text = _plain("\n".join([rec.get("name", ""), rec.get("headline", ""), day, str(grounding or "")]))
        self.low = self.text.lower()
        self.words = {w for w in re.findall(r"[a-z0-9][\w.'+-]*", self.low)}
        self.words |= {w.rstrip(".'-") for w in self.words} | {w.split("'")[0] for w in self.words}
        self.words |= {p for w in self.words for p in re.split(r"[-./]", w) if p}
        self.flat = " ".join(re.findall(r"[a-z0-9]+", self.low))
        if re.search(r"\bunited states\b|\bu\.s\b", self.low) or re.search(r"\bUS\b", self.text):
            self.words |= {"us", "u.s", "united", "states"}
            self.flat += " united states"
        self.dates = dates(self.text)
        self.weekday = _dt.date.fromisoformat(rec["date"]).strftime("%A").lower() if day else ""
        self.numbers = {(v, k) for v, k, *_ in numbers(self.text)}
        self.values = {v for v, _ in self.numbers}
        # the first word of a sentence is a name only when the page never writes it small
        small = set(re.findall(r"(?<![\w'-])[a-z][\w-]*", self.text))
        self.names = {t for s in sentences(self.text) for t, first in _caps(s)
                      if t.lower() not in _GENERIC | _OPENERS | set(MONTHS) and not (first and t.lower() in small)}
        if not rec.get("name", "").startswith(_POST):
            self.names |= {w for w in rec.get("name", "").split() if w.lower() not in _OPENERS}
        self.names -= {""}

    def has_word(self, tok: str) -> bool:
        low = tok.lower()
        if low in self.words or low.rstrip("s") in self.words:
            return True
        parts = [p for p in re.split(r"[-/]", tok) if p]
        # "METR-led" stands on METR; "GPT-9" is not supported by "GPT"
        return len(parts) > 1 and not re.search(r"\d", tok) and all(
            p.lower() in self.words or not re.search(r"[A-Z]", p) for p in parts)


def _caps(sentence: str) -> list[tuple]:
    """[(token, is_first)] for the capitalised tokens; the first word after a colon, dash or opening quote
    is a first word too."""
    out = []
    for m in re.finditer(r"(?<!\w)[A-Za-z][\w'+./&-]*", sentence):       # not the D of "3D"
        tok = re.sub(r"(?:'s|'|[./&-]+)$", "", m.group(0))
        if re.search(r"[A-Z]", tok):
            out.append((tok, not re.search(r"\w", re.split(r"[:;\"(]|\s[-–—]\s|—|\.\.\.|…", sentence[:m.start()])[-1])))
    return out


def _shaped_like_a_name(tok: str) -> bool:
    return bool(re.search(r"\d", tok) or re.search(r"[a-z][A-Z]", tok) or (len(tok) > 1 and tok.isupper()))


def _bad_names(sentence: str, mat: Material, loose: bool) -> list[str]:
    own = {w.lower() for w in re.findall(r"\w+", fv.CHANNEL_NAME)} | {fv.CHANNEL_NAME.lower().replace(" ", "")}
    bad, caps = [], _caps(sentence)
    for tok, first in caps:
        low = tok.lower()
        if (low in _GENERIC or low in own or low in _MONTH or low in _DAYS or low.split("'")[0] in _GENERIC
                or low in MONTHS or mat.has_word(tok)):
            continue
        if low in _KNOWN or _shaped_like_a_name(tok):
            bad.append(tok)
        elif loose:                     # Title Case: a capital says nothing there
            continue
        elif not first:
            bad.append(tok)
        elif low not in _OPENERS and not re.search(r"(?:ly|ing)$", low):
            at = sentence.find(tok) + len(tok)
            nxt = sentence[at:at + 30]
            if (re.match(r" [A-Z][a-z]", nxt) or re.match(rf" (?:{_SAYS})\b", nxt)
                    or (nxt.startswith("'s") and low + "'s" not in _CONTRACTED)):
                bad.append(tok)
    if loose:
        return bad
    # a first name from one person and a surname from another is an invented person
    for m in re.finditer(r"(?<![\w'-])(?=([A-Z][a-z]+) ([A-Z][a-z]+)\b)", sentence):
        a, b = m.group(1).lower(), m.group(2).lower()
        skip = _GENERIC | own | _KNOWN | set(_MONTH) | set(MONTHS) | set(_DAYS) | _OPENERS
        if a in skip or b in skip or m.group(1) in bad or m.group(2) in bad:
            continue
        if f"{a} {b}" not in mat.flat:
            bad.append(f"{m.group(1)} {m.group(2)}")
    return bad


def _bad_dates(text: str, mat: Material) -> tuple[list[str], str]:
    """(dates the material does not hold, the text without its dates)."""
    bad, rest = [], text
    for y, mo, d, raw, a, b in dates(text):
        ok = any((not y or y == Y) and (not mo or mo == M) and (not d or d == D) for Y, M, D, *_ in mat.dates)
        if not ok:
            bad.append(raw)
        rest = rest[:a] + " " * (b - a) + rest[b:]
    for m in _RELATIVE.finditer(rest):
        low = m.group(0).lower()
        if low not in mat.low and low != mat.weekday:
            bad.append(m.group(0))
    return bad, rest


def _bad_numbers(text: str, mat: Material) -> list[str]:
    bad = []
    for value, kind, raw, at, spelled in numbers(text):
        before, after = text[:at].lower(), text[at + len(raw):].lower()
        if value <= 10 and not kind:
            if re.search(r"\b(?:point|number|part|step|no\.)\s+(?:number\s+)?#?$", before) or before.endswith("#"):
                continue
            if spelled and (re.match(rf"\s+(?:\w+\s+)?(?:{_PARTS})\b", after) or raw.lower() == "one"
                            or re.search(r"\b(?:the|these|those|all|or|and)\s+$", before)):
                continue
        if not value and not kind and re.search(r"\b(?:none|no|nothing|nobody|zero)\b", mat.low):
            continue
        if ((value, kind) not in mat.numbers) if kind else (value not in mat.values):
            bad.append(raw)
    return bad + [m.group(0) for m in _FRACTION.finditer(text)
                  if m.group(0).lower() not in mat.low]


def _bad_quotes(text: str, mat: Material) -> list[str]:
    return [q for q in re.findall(r'"([^"]+)"', text)
            if len(re.findall(r"\w+", q)) >= QUOTE_WORDS
            and " ".join(re.findall(r"[a-z0-9]+", q.lower())) not in mat.flat]


def refused(sentence: str, mat: Material, loose: bool = False) -> list[str]:
    """The names, dates, numbers and quotes in `sentence` that the material does not hold. `loose` is for
    a title, where every word has a capital."""
    text = _plain(sentence)
    bad_dates, rest = _bad_dates(text, mat)
    return _bad_names(text, mat, loose) + bad_dates + _bad_numbers(rest, mat) + _bad_quotes(text, mat)


def material(script: dict) -> Material:
    return Material(script.get("grounding", ""), script.get("story_source"))


# --------------------------------------------------------------- numbered points
_ORDER = [w for w in _UNITS][1:11]
_POINT = re.compile(r"\bpoint number (" + "|".join(_ORDER) + r"|\d+)\b", re.I)


def _renumber(scenes: list) -> None:
    n = 0

    def sub(m):
        nonlocal n
        n += 1
        return m.group(0)[:-len(m.group(1))] + (_ORDER[n - 1] if n <= len(_ORDER) else str(n))
    for sc in scenes:
        sc["narration"] = _POINT.sub(sub, sc["narration"])


# --------------------------------------------------------------- enforcement
def enforce(script: dict) -> list[str]:
    """Take every sentence out that names something the material does not hold. Mutates the script and
    returns what was refused. A numbered point that loses its announcing sentence keeps a plain one, so
    the count the opening promised stays true. Only for a script with a `story_source`."""
    if not isinstance(script.get("story_source"), dict):
        return []
    _say_the_name(script)
    mat, out, scenes = material(script), [], []
    for sc in script.get("scenes") or []:
        keep = []
        for s in sentences(sc["narration"]):
            bad = refused(s, mat)
            if not bad:
                keep.append(s)
                continue
            out += bad
            m = _POINT.search(s)
            if m:
                keep.append(f"That brings us to {m.group(0).lower()}.")
        if len(" ".join(keep).split()) >= 5:
            sc["narration"] = " ".join(keep)
            scenes.append(sc)
    _renumber(scenes)
    for n, sc in enumerate(scenes, 1):
        sc["scene_num"] = n
    script["scenes"] = scenes
    # packaging: an alternate the same model wrote, else the source's own headline
    if refused(script.get("title", ""), mat, loose=True):
        out += refused(script["title"], mat, loose=True)
        script["title"] = next((t for t in script.get("titles") or [] if not refused(t, mat, loose=True)),
                               re.sub(r"[<>*`]", "", script["story_source"]["headline"])[:95].strip()
                               or f"The story from {script['story_source']['name']}"[:95])
    if refused(script.get("thumb_text", ""), mat, loose=True) and not _all_caps_words_only(script, mat):
        out.append(script["thumb_text"])
        script["thumb_text"] = ""
    script["description"] = "\n".join(_clean_line(l, mat, out) for l in str(script.get("description", "")).split("\n"))
    return out


def _say_the_name(script: dict) -> None:
    """Our own feed label is not a publisher: the first sample script said "news/techcrunch reported"."""
    rec = script["story_source"]
    if "/" not in rec.get("feed", "") or not rec.get("name"):
        return
    label = re.compile(re.escape(rec["feed"]), re.I)
    for holder, key in [(script, "title"), (script, "description")] + [(sc, "narration") for sc in script["scenes"]]:
        if holder.get(key):
            holder[key] = label.sub(lambda m: rec["name"], str(holder[key]))


def _all_caps_words_only(script: dict, mat: Material) -> bool:
    """A thumbnail is written in capitals, so only its numbers, dates and known names can be judged."""
    text = _plain(script.get("thumb_text", "")).lower()
    bad_dates, rest = _bad_dates(text, mat)
    return not (bad_dates or _bad_numbers(rest, mat)
                or [w for w in re.findall(r"[a-z]+", text) if w in _KNOWN and not mat.has_word(w)])


def _clean_line(line: str, mat: Material, out: list) -> str:
    """One description line, sentence by sentence: the model writes the whole description as ONE line, so a
    line that was skipped for its link or its "subscribe" took a false "97 percent" with it (review
    YTNEWSREV B4). Only the link and the hashtags themselves are not judged."""
    if not line.strip():
        return line
    keep = []
    for s in sentences(line):
        bad = refused(re.sub(r"https?://\S+|#\w+", " ", s), mat)
        out += bad
        if not bad:
            keep.append(s)
    return " ".join(keep)


# --------------------------------------------------------------- what the writer was ordered to produce
_GENERIC_OPENING = re.compile(
    r"\b(?:you(?:'ve| have) (?:probably |already |all )?(?:seen|heard|noticed)|(?:ai|a\.i\.) is everywhere|imagine|"
    r"picture this|have you ever|in a world|in today's|what if i told you|n things happened|let's dive|"
    r"everyone is talking|welcome)\b", re.I)
_PREVIEW = re.compile(r"\b(?:by the end|coming up|in the next|ahead|we'll|we will|you'll|you will|here are|"
                      r"(?:two|three|four|five|six) (?:\w+ )?(?:things|points|facts|reasons|answers|parts))\b", re.I)
_STOCK = re.compile(r"\b(?:and |so |now )?(?:that|this|which) (?:brings|leads|takes) us (?:directly )?to\b", re.I)
_CONTENT = re.compile(r"[a-z]{4,}")
_STOP = {"that", "this", "what", "when", "where", "which", "with", "will", "would", "could", "should", "have",
         "been", "being", "does", "they", "them", "their", "there", "these", "those", "than", "then", "from",
         "into", "about", "actually", "really", "just", "more", "most", "very", "your", "still", "even"}


def _stems(text: str) -> set:
    return {w[:6].rstrip("s") for w in _CONTENT.findall(text.lower()) if w not in _STOP}


def _narration(script: dict) -> str:
    return " ".join(sc["narration"] for sc in script.get("scenes") or [])


def _head(text: str, words: int) -> str:
    return " ".join(text.split()[:words])


def named_sentences(script: dict, words: int = FIRST_3_MIN) -> list[str]:
    """The sentences that begin inside the first `words` words and name something the material names."""
    mat = material(script)
    names = {n.lower() for n in mat.names if len(n) > 1}
    out, at = [], 0
    for s in sentences(_narration(script)):
        if at >= words:
            break
        at += len(s.split())
        if any(tok.lower() in names for tok, _ in _caps(_plain(s))):
            out.append(s)
    return out


def opening_question(script: dict) -> str:
    """The first question that is finished before 0:35, or ""."""
    at = 0
    for s in sentences(_narration(script)):
        at += len(s.split())
        if at > FIRST_35_S:
            return ""
        if s.rstrip("\"'”’)").endswith("?"):
            return s
    return ""


def lint(script: dict) -> list[str]:
    """Codes of what the order asks and the script lacks. [] = everything is there."""
    mat, text, bad = material(script), _plain(_narration(script)), []
    first = _head(text, FIRST_15_S)
    _, undated = _bad_dates(first, mat)
    names = {n.lower() for n in mat.names if len(n) > 1}
    if not any(t.lower() in names for t, _ in _caps(first)):
        bad.append("opening_name")
    if mat.dates and not any(mo or y for y, mo, *_ in dates(first)):
        bad.append("opening_date")
    if not any(v > 10 or k or not w for v, k, _, _, w in numbers(undated)):
        bad.append("opening_number")
    if _GENERIC_OPENING.search(_head(text, FIRST_35_S)):
        bad.append("opening_generic")
    question = opening_question(script)
    if not question:
        bad.append("open_question")
    if not _PREVIEW.search(_head(text, FIRST_35_S + FIRST_15_S)):
        bad.append("preview")
    said = sentences(text)
    marks = [i for i, s in enumerate(said) if _POINT.search(s)]
    if len(marks) < POINTS_MIN:
        bad.append("points")
    # a bridge is a question just before the point, or the point's own sentence says what it follows from;
    # "That brings us to point number three" alone links nothing
    if any(not said[i - 1].endswith("?")
           and len(_STOCK.sub("", said[i][:_POINT.search(said[i]).start()]).split()) < 3 for i in marks[1:]):
        bad.append("bridge")
    tail = " ".join(sc["narration"] for sc in (script.get("scenes") or [])[-2:])
    if question and len(_stems(question) & _stems(tail)) < 2:
        bad.append("callback")
    if len(named_sentences(script)) < NAMED_MIN:
        bad.append("named_sentences")
    return bad


FIXES = {
    "copied": "RETELL the scenes named below: they repeat the source word for word. New sentence order, new verbs, shorter "
              f"sentences, never more than {COPY_RUN} words in a row from the source outside quotation marks. Keep names, "
              "figures, dates, the numbered points and the questions.",
    "opening_name": "The first two sentences must name the person, company or publisher, exactly as the source writes it.",
    "opening_date": "Say the day it was published or happened in the first two sentences.",
    "opening_number": "Rewrite sentence one around the most surprising number of the source: \"On <month day>, "
                      "<publisher> reported that <who> <did or found what> <number>\". It replaces the old sentence one.",
    "opening_generic": "Cut the generic opening. Sentence one is the dated fact itself.",
    "open_question": "Ask the one open question within the first 80 words.",
    "preview": "Right after the question, say in one sentence which points follow.",
    "points": "Number the main points aloud: \"point number one\", \"point number two\", \"point number three\".",
    "bridge": "Enter each later point with a short question or remark that follows from the point before, then "
              "\"That brings us to point number two:\" and what the point is.",
    "callback": "In the last scene repeat the opening question in its own words and answer it from the points.",
    "named_sentences": "More sentences of the first three minutes must say who said, wrote, found or published it, by name.",
}


def figures(mat: Material, most: int = 25) -> list[str]:
    """The numbers of the source worth saying, as bare figures. Whole source sentences stood here once: the
    writer read them out, and the copy gate blocked both samples (review YTNEWSREV B1)."""
    out = [raw for s in sentences(mat.text) if len(s.split()) >= 8
           for v, k, raw, _, w in numbers(_bad_dates(s, mat)[1]) if v > 10 or k or not w]
    return list(dict.fromkeys(out))[:most]


def copied_scenes(script: dict, run: int = COPY_RUN) -> list[int]:
    """Numbers of the scenes with more than `run` words in a row from the source, quotations left out."""
    source = f" {' '.join(re.findall(r'[a-z0-9]+', _plain(script.get('grounding', '')).lower()))} "
    out = []
    for n, sc in enumerate(script.get("scenes") or [], 1):
        for part in re.split(r'"[^"]*"', _plain(sc["narration"]).lower()):
            w = re.findall(r"[a-z0-9]+", part)
            if any(f" {' '.join(w[i:i + run + 1])} " in source for i in range(len(w) - run)):
                out.append(n)
                break
    return out


def writer_block(mat: Material, rec: dict) -> str:
    """The news writer's orders. They come last in the prompt and override the general rules."""
    day = spoken_day(rec.get("date", ""))
    facts = figures(mat)
    when = (f'The source is {rec["name"]}, published {day}. Say that day ("{day.split(",")[0]}"), never "today", '
            f'"yesterday" or "this week".' if day else
            f'The source is {rec["name"]}. Its date is not known: give no date unless the excerpt states one.')
    if rec["name"].startswith(_POST):
        when += (f' Anybody can publish there, so say "{rec["name"]} says" or name its author from the excerpt; never '
                 f'"{rec["name"].removeprefix(_POST)} reported".')
    return f"""
NEWS ORDERS (they override every rule above where the two differ):
- {when}
- WHO SAID IT: every scene that states a fact says who said, wrote, found or published it, by the full name the
  excerpt uses, with their role at first mention, and when if the excerpt says so. At least 12 sentences in the
  first half name such a person, company, report or product. "Experts", "researchers" or "the company" alone is not a name.
  A finding belongs to whoever made it, not to the journalist who wrote it down.
- ONLY WHAT THE EXCERPT HOLDS: a name, date, number or quote that is not in the excerpt is deleted by code together with
  its sentence. No outside examples, no comparison with another company, no rounding, no "half" or "twice".
- NUMBERS in the excerpt: {"; ".join(facts) or "none"}. Use most of them. Look each one up in the excerpt and say
  who it belongs to and exactly what it counts, also in the title and the thumbnail text.
- RETELL, NEVER COPY: read the excerpt, look away, and tell it to a friend. Never more than {COPY_RUN} words in a row from
  the excerpt outside quotation marks: new sentence order, new verbs, shorter sentences. Names, figures and dates stay
  exact. A script that copies is not published. At most two short quotes (up to 12 words), word for word, in double
  quotation marks.
- OPENING: sentence one is the most surprising of those numbers, as an exact figure, with its day and its owner, about 20 words, built
  like "On <month day>, <publisher> reported that <who> <did or found what> <number>". "X published a report" is not a fact.
  Then why it is strange, in one sentence. Then ONE open question, finished within the first 80 words. Then one
  sentence that previews the points. Never open with "imagine", "you've seen AI everywhere", "N things happened" or a scene.
  Any hook structure or opening-line idea above only shapes sentence two.
- POINTS: 3 to 5 numbered points, said aloud: "point number one", "point number two" and so on. The preview says
  exactly how many. Each later point is entered by a bridge: a short question or remark that follows from the point
  before, then "That brings us to point number two:" and what the point is, in plain words.
- WHY IT MATTERS belongs inside each point, one or two sentences, marked as our reading ("our reading is ...").
- LAST SCENE: come back to the opening question in its own words, answer it from the points or say honestly that
  nobody knows yet, then one question to the viewer and the subscribe line.
"""


def fix_prompt(script: dict, codes: list[str], bad: list[str]) -> str:
    rec = script["story_source"]
    todo = [FIXES[c] + (f" Scenes: {', '.join(map(str, copied_scenes(script)))}." if c == "copied" else "")
            for c in codes if c in FIXES]
    if bad:
        todo.append("These are not in the source; remove them or replace them with what the source says: "
                    + "; ".join(dict.fromkeys(bad)))
    keep = {k: script[k] for k in ("titles", "title", "thumb_text", "description", "tags", "synthesis_claim", "scenes")
            if k in script}
    return f"""Repair this news video script. Change only what the list asks; keep every other sentence, the JSON
schema, the order of the scenes and the visual_query values.

REPAIRS:
- {chr(10).join("- " + t for t in todo)[2:]}

SOURCE ({rec['name']}, {spoken_day(rec['date']) or 'date unknown'}); use no name, date, number or quote from anywhere else:
{script.get('grounding', '')}

SCRIPT:
{json.dumps(keep, ensure_ascii=False)}

Return ONLY the full corrected JSON (same schema)."""
