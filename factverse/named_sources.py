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
    blog and orders to the writer both came through it (review YTNEWSREV B5). It counts only when its letters
    ARE the registered domain's own label ("The Verge", theverge.com), not when they stand somewhere in it: anybody can
    register reuters-news.example (C2). Else the host is the name."""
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
        if len(own) >= 3 and labels and own == labels[-1].replace("-", ""):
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
        self.headline = _plain(rec.get("headline", ""))
        self.subject: set = set()           # extra words that name what the page is about (the tool's name)
        self.text = _plain("\n".join([rec.get("name", ""), rec.get("headline", ""), day,
                                       # hard-wrapped HTML: a line that goes on in small letters is one sentence
                                       re.sub(r"(?<=[\w,;%])\n(?=[a-z])", " ", str(grounding or ""))]))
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


# An opening that leans on a sentence before it, or ends in the air.
_LEANS = re.compile(r"(?:this|that|these|those|it|they|he|she|his|her|their|its|but|and|so|or|because|which|however|still|"
                    r"then|also|yet|instead|meanwhile|both)\b", re.I)
# the word before a number that ends a sentence, when the number belongs there: "blocked only 85%", "rose 40 percent"
_BEFORE_NUMBER = set("""by to at of is was are were than hit only just about nearly almost over under from in or and below above
around roughly some another up down as last next version number level phase scores score reaches reach grew grows rose rises fell
falls cut cuts got gets won wins lost loses costs cost takes took uses needs equals exceeds point step top between averages
totals hits saw sees be been per until since before after for with through""".split())


def _number_hangs(t: str) -> bool:
    """"... 861 escape attempts by AI agents 85%.": a number put behind a finished clause, with no verb of its own."""
    m = re.search(r"(?<![\w'])([a-z][a-z'-]*) \$?\d[\d.,]*(?: ?%| percent)?[.!]$", t)
    return bool(m) and not m.group(1).endswith("ed") and m.group(1) not in _BEFORE_NUMBER


def _is_broken(s: str) -> bool:
    """No sentence a video can open with: "... 861 escape attempts by AI agents 85%.", "Point number one:", "N things
    happened."."""
    t = _plain(s).strip()
    return (len(t.split()) < 4 or not re.search(r"[.?!][\"')]*$", t) or t.count('"') % 2 == 1
            or t.count("(") != t.count(")") or bool(re.search(r"(?<!\.)\.\.(?!\.)|,[.,]|^(?:\S+ ){,4}\S+\.\.\.$|\(\s*\)|\b[NX] (?:things|points|facts|percent|people)\b", t))
            or (t[:1].islower() and not _shaped_like_a_name(t.split()[0])) or _number_hangs(t)
            or bool(re.search(r"\b(?:the|a|an|of|to|by|and|with|for|that)[.?!]$", t)))


def _real_opening(script: dict, out: list) -> None:
    """The first complete sentence opens the video. A broken one goes, and so does one that only makes sense after it
    ("That number ..."). A script with no opening in its first two scenes keeps no scenes: _news_floor refuses it."""
    scenes, removed = script.get("scenes") or [], False
    for i, sc in enumerate(scenes[:2]):
        said = sentences(sc["narration"])
        while said and (_is_broken(said[0]) or (removed and (_LEANS.match(said[0]) or re.search(r"\b(?:this|that)[.]$", said[0])))):
            out.append(f"opening: {said.pop(0)[:60]}")
            removed = True
        if said:
            if removed:
                sc["narration"] = " ".join(said)
                script["scenes"] = scenes[i:]
                for n, rest in enumerate(script["scenes"], 1):
                    rest["scene_num"] = n
            return
    script["scenes"] = []


_COUNT = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|[2-9]|10)((?: [a-z-]+)? (?:points?|things|facts|reasons|"
                    r"answers|parts|lessons|takeaways|questions|steps|ideas|challenges|problems|issues|risks|findings|"
                    r"insights|claims|numbers|stories|topics|sections|ways|truths|surprises|warnings|signs))\b", re.I)
# Only the video's own announcements. A single "all", "we" or "those" once stood here, and the source's own "two risks" in
# the opening became the number of our points (review YTNEWSREV C1).
_ANNOUNCES = re.compile(r"\b(?:this video|let us|let's|we'll|we will|you'll|you will|here are|coming up|ahead|"
                        r"we (?:look|cover|break|walk|go|explore|unpack))\b", re.I)


def _true_count(text: str, points: int, out: list) -> str:
    """A sentence that announces N points says how many really follow, or goes when none do. Only a sentence in the
    video's own voice: "the report lists three reasons" is the source's count and stays."""
    keep = []
    for s in sentences(text):
        m = _COUNT.search(s)
        if m and not _POINT.search(s) and _ANNOUNCES.search(s) and int(_word_value(m.group(1)) or 0) != points:
            out.append(m.group(0))
            if points < 2:
                continue
            word = str(points) if m.group(1).isdigit() or points > 10 else _ORDER[points - 1]
            s = s[:m.start()] + (word.capitalize() if m.group(1)[0].isupper() else word) + s[m.end(1):]
        keep.append(s)
    return " ".join(keep)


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
    points = len(_POINT.findall(" ".join(sc["narration"] for sc in scenes)))
    for sc in scenes:
        sc["narration"] = _true_count(sc["narration"], points, out)
    scenes = [sc for sc in scenes if sc["narration"]]
    for n, sc in enumerate(scenes, 1):
        sc["scene_num"] = n
    script["scenes"] = scenes
    _real_opening(script, out)
    out += packaging(script)
    script["description"] = "\n".join(_true_count(_clean_line(l, mat, out), points, out) for l in str(script.get("description", "")).split("\n"))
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


# --------------------------------------------------------------- packaging: a number keeps what it counts
# Order 0101-YTNEWS, second repair. The first sample said "10x Faster" where the page says ten times LARGER, and
# "100 MILLION TOKENS" where it says $100 million worth of them. Both numbers are on the page, and the fact check
# passed both. So a number in a title or thumbnail is compared with its own source clause: unit, thing, negation.
_SAME = [s.split() for s in (
    "people person human humans man men", "direction directions order orders instruction instructions command commands",
    "develop developed build built make made create created", "respondent respondents user users participant participants",
    "cost costs spend spent burn burned bill worth price prices pay paid budget equivalent",
    "post posted send sent write wrote written exchange exchanged", "ask asked survey surveyed poll polled question questioned",
    "want wants wanted demand demands", "attempt attempts try tries tried", "block blocked stop stopped caught catch",
    "feel feels feeling felt", "message messages", "country countries", "escape escapes escaped", "come comes came",
    "company companies firm firms", "token tokens", "train trained", "agent agents bot bots")]
_SAME = {w: g[0] for g in _SAME for w in g}
# A comparison stands only on itself or on one of these, in the same source sentence.
_COMPARE = {
    "faster": "faster quicker", "quicker": "faster quicker", "slower": "slower", "cheaper": "cheaper",
    "larger": "larger bigger greater", "bigger": "larger bigger greater", "greater": "larger bigger greater",
    "more": "more larger bigger greater higher", "higher": "higher greater", "less": "less fewer lower smaller",
    "fewer": "fewer less", "lower": "lower less", "smaller": "smaller less", "better": "better improved", "worse": "worse",
    "safer": "safer safely", "smarter": "smarter", "stronger": "stronger", "longer": "longer", "harder": "harder",
    "best": "best", "worst": "worst", "first": "first", "most": "most", "least": "least fewest", "top": "top",
    "biggest": "biggest largest greatest", "largest": "biggest largest greatest", "greatest": "biggest largest greatest",
    "smallest": "smallest", "fastest": "fastest quickest", "quickest": "fastest quickest", "cheapest": "cheapest",
    "slowest": "slowest", "smartest": "smartest", "strongest": "strongest", "safest": "safest", "highest": "highest",
    "lowest": "lowest", "newest": "newest latest", "latest": "newest latest"}
_NEGATION = re.compile(r"\b(?:not|no|none|never|nobody|nothing|without|cannot|neither|nor)\b|n't\b", re.I)
# says nothing that could be wrong about the number: grammar, and how a headline presents a finding
_LIGHT = set("""a about all also an and any are as at be been by can did do does for from had has have he her here his how i
in inside into is it its just may not of on only or our out own same she so some such than that the their them then there
these they this those to too up us was we were what when where which who why will with would you your ai now new says said
say report reports reported found finds find study survey data show shows reveal reveals number numbers no none never
cannot claimed without nobody nothing neither nor respectively""".split())
_PHRASE_END = set("about across and are as at by came come for from given had has have in is of on or per said says than that "
                  "the to was were when which while who whom will with worth".split())
_CLAUSE = re.compile(r"[:;,|?!()\[\]]+|\s[-–—]+\s|[—…]+|\.(?=\s|$)|\b(?:while|whereas|versus|vs|but|followed by)\b"
                     r"|\band\b(?=\s+(?:just |only )?[$€£]?\d)", re.I)
_TIMES = re.compile(r"(?<![\w.$-])(\d+(?:\.\d+)?|" + "|".join([*_UNITS, *_TENS, "hundred"]) + r")(?:\s?[x×](?![\w])|[- ]?fold\b| times\b)", re.I)


def _stem(word: str) -> str:
    w = re.sub(r"'s?$", "", word.lower())
    if w in _SAME:
        return _SAME[w]
    for end in ("ing", "ed", "es", "s", "ly"):
        if w.endswith(end) and len(w) - len(end) >= 4:
            w = w[:-len(end)]
            break
    return w[:7]


def _clauses(text: str) -> list[str]:
    return [c.strip() for c in _CLAUSE.split(text) if c and c.strip()]


def _measures(clause: str) -> list[dict]:
    """The numbers of one clause: value, unit ("$", "%", "x" or ""), the words it counts, the comparison beside it."""
    out, times = [], {m.start(1): m for m in _TIMES.finditer(clause)}
    for value, kind, raw, at, _ in numbers(clause):
        m = times.get(at)
        end = m.end() if m else at + len(raw)
        unit = "x" if m else kind
        after = re.findall(r"[a-z][a-z']*", clause[end:].lower().replace("-", " "))
        phrase = []
        for w in after[:6]:
            if w in _PHRASE_END and phrase:
                break
            if w not in _LIGHT:
                phrase.append(_stem(w))
        out.append({"value": value, "unit": unit, "raw": clause[at:end].strip(), "span": (at, end), "phrase": phrase,
                    "base": _base(after), "compare": next((w for w in after[:2] if w in _COMPARE), "")})
    return out


def _base(after: list[str]) -> set:
    """What a share is a share OF: "3% of the directions given ..." -> directions."""
    if after[:1] != ["of"]:
        return set()
    out = set()
    for w in after[1:5]:
        if w in _PHRASE_END and out:
            break
        if w not in _LIGHT:
            out.add(_stem(w))
    return out


def _content(clause: str, measures: list[dict]) -> list[str]:
    """The words of a clause that claim something, without its numbers."""
    for m in sorted(measures, key=lambda m: -m["span"][0]):
        clause = clause[:m["span"][0]] + " " + clause[m["span"][1]:]
    return [w for w in re.findall(r"[a-z][a-z']*", clause.lower().replace("-", " "))
            if re.sub(r"'s?$", "", w) not in _LIGHT and len(w) > 1]


class _Source:
    """One source sentence, cut into clauses, each number with the words that belong to it."""

    def __init__(self, sentence: str):
        self.low = sentence.lower()
        self.words = {_stem(w) for w in re.findall(r"[a-z][a-z']*", self.low)}
        self.plain = set(re.findall(r"[a-z]+", self.low))
        parts = [(c, _measures(c)) for c in _clauses(sentence)]
        self.found, bases, before = [], set(), []       # `before`: the clauses since the last one with a number
        for i, (clause, measures) in enumerate(parts):
            own = _content(clause, measures)
            # "what they want ... develop AI more safely (32% of respondents)": the clauses before say what is
            # counted. One with a number of its own lends its words only to a clause that says almost nothing
            # itself ("and 85% were not blocked").
            zone = own + before + (_content(*parts[i - 1]) if i and parts[i - 1][1] and len(set(own)) < 2 else [])
            before = [] if measures else before + own
            for m in measures:
                self.found.append({**m, "allowed": {_stem(w) for w in zone} | bases, "zone": set(zone),
                                   "negated": bool(_NEGATION.search(clause))})
                bases |= m["base"] | (set(m["phrase"]) if m["unit"] == "" else set())


def _part_of_a_name(clause: str, m: dict, mat: Material) -> bool:
    """"Nemotron 3.5": the page writes the same word right before the same number."""
    before = re.search(r"([A-Za-z][\w'-]*) $", clause[:m["span"][0]])
    return bool(before and before.group(1).lower() not in _LIGHT
                and f"{before.group(1)} {m['raw']}".lower() in mat.low)


_LISTED = re.compile(r"\b([A-Za-z][\w-]*) (\d+(?:(?:\s?[,/&|]\s?| and )\d+)+)(?![\d%]|\s?[,/]\s?\d)", re.I)


def _without_listed_models(text: str, mat: Material) -> str:
    """"RTX 20/30/40" names three things when the page writes the same word before each of the numbers."""
    def known(m):
        row = re.findall(r"\d+", m.group(2))
        page = " ".join([mat.low] + [f"{r.group(1)} {n}" for r in _LISTED.finditer(mat.low) for n in re.findall(r"\d+", r.group(2))])
        return all(re.search(rf"\b{re.escape(m.group(1).lower())} {n}\b", page) for n in row)
    return _LISTED.sub(lambda m: m.group(1) if known(m) else m.group(0), text)


def unbacked(text: str, mat: Material, points: int = 0) -> list[str]:
    """What a title or thumbnail text claims with a number, a comparison or a superlative and the page does not:
    the number with its unit and the thing it counts must stand together in ONE source sentence. [] = it stands."""
    text = re.sub(r"[\"“”]", "", _plain(text))
    _, text_undated = _bad_dates(text, mat)
    text_undated = _without_listed_models(text_undated, mat)
    sources = [_Source(s) for s in sentences(mat.text)]
    subject = mat.subject | {_stem(w) for w in re.findall(r"[a-z][a-z']*", mat.headline.lower())} & {
        _stem(n) for n in mat.names if n.isalpha()}         # whom the whole story is about
    bad = []
    for clause in _clauses(text_undated):
        measures = [m for m in _measures(clause) if not _part_of_a_name(clause, m, mat) and m["raw"].lower() != "one"]
        words = _content(clause, measures)
        compared = [w for w in words if w in _COMPARE]
        claims = [_stem(w) for w in words if w not in _COMPARE]
        negated = bool(_NEGATION.search(clause))
        for m in measures:
            if not m["unit"] and re.search(rf"^\s*(?:\w+ )?(?:{_PARTS})\b", clause[m["span"][1]:], re.I) and m["value"] <= 10:
                if m["value"] != points:
                    bad.append(m["raw"])            # "5 Lessons" counts the video's own points
                continue
            if not any(_backs(f, m, claims, compared, negated, subject) for src in sources for f in src.found):
                bad.append(m["raw"])
        if not measures:
            for w in compared:
                near = set(claims) - subject
                if not any(src.plain & set(_COMPARE[w].split()) and (src.words & (near or set(claims))) for src in sources):
                    bad.append(w)
    return bad


def _backs(f: dict, m: dict, claims: list, compared: list, negated: bool, subject: set) -> bool:
    """Does the number `f` of a source sentence say what the number `m` of the title says?"""
    if f["value"] != m["value"] or f["unit"] != m["unit"] or f["negated"] != negated:
        return False
    if not claims or any(c not in f["allowed"] | subject for c in claims):
        return False                                        # a word the source does not tie to this number
    if not set(claims) & f["allowed"]:
        return False
    if m["unit"] == "" and not set(m["phrase"]) & set(f["phrase"]):
        return False                                        # 861 attempts are not 861 agents
    if m["compare"] and (m["unit"] == "x" or f["compare"]) and f["compare"] not in _COMPARE[m["compare"]].split():
        return False                                        # ten times larger is not ten times faster
    return all(f["zone"] & set(_COMPARE[w].split()) for w in compared)


def _without_numbers(text: str, mat: Material) -> str:
    """`text` with its unbacked numbers taken out, or "" when what is left is no claim of the page. A share or a sum
    is never only taken out: "45% of directions came from people" would leave "directions came from people". Nor is a
    number in a comparison: "A 3x Faster Than B" would leave "A Faster Than B" where the page may say the opposite."""
    plain = _plain(text)
    if re.search(r"\b\w+er than\b", plain, re.I) or any(w in _RANKING for w in re.findall(r"[a-z]+", plain.lower())):
        return ""
    if any(m["unit"] in ("%", "$") for m in _measures(plain)):
        return ""
    for m in sorted((m for m in _measures(plain)), key=lambda m: -m["span"][0]):
        if not _part_of_a_name(plain, m, mat):
            plain = plain[:m["span"][0]] + re.sub(r"^\s*of\b", "", plain[m["span"][1]:])
    plain = re.sub(r"\s+([:;,.!?])", r"\1", re.sub(r"\s{2,}", " ", plain)).strip(" :;,-–—")
    for clause in _clauses(plain):
        words = {_stem(w) for w in _content(clause, []) if w not in _COMPARE}
        if not any(words <= src.words and bool(_NEGATION.search(clause)) == bool(_NEGATION.search(src.low))
                   for src in map(_Source, sentences(mat.text))):
            return ""
    return "" if unbacked(plain, mat) else plain


TITLE_MAX, THUMB_MAX = 95, 26       # _validate_script's own caps
TITLE_WORDS = 4                     # below this a title ("Anthropic") says nothing


def _cut(text: str, most: int) -> str:
    """`text` cut at a word, so that it fits. The dots say that it was cut."""
    text = re.sub(r"\s+", " ", re.sub(r"[<>*`]", "", str(text))).strip()
    if len(text) <= most:
        return text
    return text[:most - 1].rsplit(" ", 1)[0].rstrip(" ,;:-–—") + "…"


def _upper_first(text: str) -> str:
    return text[:1].upper() + text[1:]


def packaging(script: dict) -> list[str]:
    """Title, alternates and thumbnail text say only what can be shown, lane by lane. Called before the fact check
    and once more after the later title steps of run(), which may promote an alternate or cut a number. Returns
    what was refused. Roundup and debate are not touched."""
    if isinstance(script.get("story_source"), dict):        # only the news lane has one
        return _news_packaging(script)
    if script.get("format") == "tool":
        return _tool_packaging(script)
    if script.get("format") == "evergreen":
        return _evergreen_packaging(script)
    return []


# ---- news: the model writes no title. A false one without any number ("... Completely Destroyed Human Control")
# passed every check, so the title is the page's own headline, said by its publisher.
def news_title(rec: dict) -> str:
    name = _upper_first(str(rec.get("name") or ""))
    head = re.sub(rf"\s+[|–—-]\s+{re.escape(rec.get('name') or ' ')}\s*$", "", str(rec.get("headline") or "").strip(), flags=re.I)
    if not head:
        return _cut(f"The story from {rec.get('name')}", TITLE_MAX)
    return _cut(head if head.lower().startswith(name.lower()) else f"{name}: {head}", TITLE_MAX)


def _headline_name(mat: Material, rec: dict) -> str:
    """The company or product the headline names, else the publisher. Never a claim."""
    head = str(rec.get("headline") or "")
    found = [t for t, _ in _caps(_plain(head)) if t.lower() not in _GENERIC and (t.lower() in _KNOWN or _shaped_like_a_name(t))]
    if not found and len(re.findall(r"\b[a-z]{4,}\b", head)) >= 2:       # not In Title Case: a capital is a name
        found = [n for n in re.findall(r"(?<=\w )[A-Z][\w-]+(?: [A-Z][\w-]+)*", _plain(head))
                 if not {w.lower() for w in n.split()} & (_GENERIC | _OPENERS | set(MONTHS) | set(_DAYS))]
    return _cut(re.sub(r"'s?$", "", found[0]) if found else _upper_first(rec["name"]), THUMB_MAX)


def _news_packaging(script: dict) -> list[str]:
    mat, rec, out = material(script), script["story_source"], []
    script["title"], script["titles"] = news_title(rec), []
    thumb = str(script.get("thumb_text") or "")
    points = len(_POINT.findall(_narration(script)))
    # every part of it must be a number the page backs: "85% NOT BLOCKED. AI WINS" is not
    numbered = bool(thumb) and all(_measures(c) for c in _clauses(_plain(thumb)))
    if not numbered or unbacked(thumb, mat, points) or not _all_caps_words_only(script, mat):
        if thumb:
            out.append(thumb)
        script["thumb_text"] = _headline_name(mat, rec)
    return out


# ---- tool: the repository page is the source. gates.packaging_payoff compares bare figures without their unit.
def _tool_material(script: dict) -> tuple[Material, str]:
    path = [p for p in urlparse(str(script.get("source_url") or "")).path.split("/") if p]
    name = (re.sub(r"\.git$", "", path[-1]) if path else
            str(script.get("signal_title") or "This tool").split(":")[0].split("/")[-1].strip())
    facts = script.get("verified_facts") if isinstance(script.get("verified_facts"), dict) else {}
    # the page shows them as counters: "21,587 stars"
    lines = [f"The project has {v} {str(k).replace('_', ' ')}." for k, v in facts.items()
             if isinstance(v, int) and not isinstance(v, bool)]
    mat = Material("\n".join([str(script.get("grounding") or ""), *lines]), {"name": name})
    mat.subject = {_stem(w) for w in re.findall(r"[a-z][a-z']*", name.lower())}
    return mat, name


def _tool_packaging(script: dict) -> list[str]:
    (mat, name), out = _tool_material(script), []
    points = 0                      # a tool video has no numbered points
    from factverse import gates     # here, because gates reads this module too
    # a gain in words ("Double Your AI Speed") has no number to check. gates.substantiate_claims attributes it in the
    # title; as an alternate it came back unattributed
    script["titles"] = [t for t in script.get("titles") or [] if not unbacked(t, mat, points) and not [
        c for c in gates.outcome_claims(t)
        if not re.search(r"\d", c["text"]) and not gates.claim_observed(c["text"], script.get("evidence"))]]
    title = str(script.get("title") or "")
    bad = unbacked(title, mat, points)
    if bad:
        out += bad
        bare = _without_numbers(title, mat)
        script["title"] = ((script["titles"] or [""])[0] or (bare if len(bare.split()) >= TITLE_WORDS else "")
                           or _cut(f"{name}: What It Is and How to Set It Up", TITLE_MAX))
    thumb = str(script.get("thumb_text") or "")
    # the word FREE beside a number is a claim of its own, and stands on the page's own "free" or "open source"
    judged = re.sub(r"\bfree\b", " ", thumb, flags=re.I) if re.search(r"\bfree\b|\bopen[- ]source", mat.low) else thumb
    if thumb and unbacked(judged, mat, points):
        out.append(thumb)
        script["thumb_text"] = _cut(name, THUMB_MAX)
    return out


# ---- evergreen: no source text at all, so nothing that would need one may stand on the packaging
_COMPANIES = _KNOWN | set("""spacex netflix spotify adobe salesforce disney sony qualcomm tsmc uber huggingface midjourney sora
codex siri alexa walmart nokia""".split())
_RANKING = set(_COMPARE) | set("""only ever ultimate richest poorest deadliest hottest coolest easiest hardest weakest longest
shortest oldest youngest deepest win wins winning winner beat beats beating superior unbeatable outperform outperforms vs versus""".split())


def unsourced(text: str) -> list[str]:
    """What an evergreen title or thumbnail may not say: a number, a comparison or superlative, a company or
    product by name."""
    plain = _plain(text)
    bad = [raw for _, _, raw, at, _ in numbers(plain) if raw.lower() != "one"
           and not re.match(r"[dg]\b", plain[at + len(raw):], re.I)]                 # "3D" and "5G" are words
    bad += [m.group(0) for m in _FRACTION.finditer(plain)]
    bad += re.findall(r"\b\w+er than\b|\b\w{3,}iest\b|\bhugging face\b", plain, re.I)
    for w in re.findall(r"[A-Za-z][\w'.+-]*", plain):
        bare = re.sub(r"'s?$|\.$", "", w)
        if bare.lower() in _RANKING or any(p.lower() in _COMPANIES for p in [bare, *re.split(r"[-.]", bare)]) \
                or re.search(r"[a-z]{2}[A-Z]|[A-Za-z]-?\d", bare):
            bad.append(bare)
    return bad


def _topic_question(script: dict) -> str:
    """The plain question the topic was chosen for. It names a company only when it asks what that is or how it works:
    "why is X losing" already claims something. Without a usable question: what the topic is about, and nothing more."""
    for raw in (script.get("topic_question"), script.get("signal_title")):
        q = re.sub(r"[<>*`\"]", "", str(raw or ""))
        q = _upper_first(re.sub(r"\s+", " ", re.sub(r"\s+in 20\d\d\b", "", q)).strip())
        if q and q[-1] not in ".?!" and re.match(r"(?:how|what|why|who|when|where|can|do|does|is|are|will)\b", q, re.I):
            q += "?"
        plain_ask = re.match(r"(?:what (?:is|are)(?: [\w.+-]+){1,4}|how (?:do|does)(?: [\w.+-]+){1,4} work)\?$", q, re.I)
        bad = [b for b in unsourced(q) if not plain_ask or b.lower() in _RANKING or b[:1].isdigit()]
        if q.endswith("?"):                 # "X vs Y: what is the difference?" asks, it does not rank
            bad = [b for b in bad if b.lower() not in ("vs", "versus")]
        if not bad and "?" in q and TITLE_WORDS <= len(q.split()) and len(q) <= TITLE_MAX:
            return q
    for raw in (script.get("title"), script.get("signal_title")):       # the subject stands before the colon
        part = re.split(r"[:?!]|\s[-–—]\s", re.sub(r"[<>*`\"]", "", str(raw or "")))[0].strip()
        bad = {b.lower() for b in unsourced(part)}
        if not 2 <= len(part.split()) <= 8 or bad - _COMPANIES - {"vs", "versus"} or re.search(r"\bexplained$", part, re.I):
            continue
        if bad & _COMPANIES:                # the names alone: "Google Has Shut Down Gemini, Explained" keeps the claim
            names = dict.fromkeys(w for w in re.findall(r"[\w.+-]+", part) if w.lower() in _COMPANIES)
            return f"{' and '.join(list(names)[:2])}, Explained"
        if bad:
            return f"{_upper_first(part)}: What Is the Difference?"
        return _upper_first(part) + (
            "?" if re.match(r"(?:how|what|why|who)\b", part, re.I) else ", Explained")
    return "How Does AI Work, in Plain Words?"


def _evergreen_packaging(script: dict) -> list[str]:
    out, question = [], _topic_question(script)
    script["titles"] = [t for t in script.get("titles") or [] if not unsourced(t)]
    title = str(script.get("title") or "")
    if title != question and (bad := unsourced(title)):
        out += bad
        script["title"] = question
    thumb = str(script.get("thumb_text") or "")
    if unsourced(thumb):
        out.append(thumb)
        script["thumb_text"] = ""           # the composers then draw the title
    return out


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
  who it belongs to and exactly what it counts, also in the thumbnail text.
- TITLE: write "" for title and [] for titles. The code sets the page's own headline. THUMB_TEXT: one exact number with
  the unit and the thing it has in the excerpt, 2 to 4 words ("$100 million worth of tokens" is not "100 million
  tokens", "ten times larger" is not "10x faster"), or "". No other claim. Code checks it.
- SENTENCE ONE is complete: read it aloud. A number never hangs at its end without its verb ("... and 85% were not blocked").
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
  exactly how many: count them before you write the number. Each later point is entered by a bridge: a short question or remark that follows from the point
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
    keep = {k: script[k] for k in ("thumb_text", "description", "tags", "synthesis_claim", "scenes")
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
