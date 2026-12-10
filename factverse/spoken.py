"""Written narration -> the words a person would SAY (owner 2026-12-10: voices must sound human).

The method is the one the owner accepted for the Sitara voice on 2026-12-08
(SiteBlitz bots/sitara/spoken.mjs + knowledge/voice/HUMAN-SPEECH.md), ported to narration:
short uneven breaths, fillers used sparingly, numbers spoken in words with no pause inside
them, Hindi/Gujarati typed in Latin letters turned into their own script for the voice.

Two layers. A model rewrite (more natural) that is used only if it passes `rewrite_problem`,
and a plain-code rewrite that always works. Facts are fact-gated BEFORE this step, so the
rewrite may change delivery only: every figure must survive and no new one may appear.

Pure module: no network, no config. The caller passes `ask(prompt) -> text`.
"""
from __future__ import annotations

import re

# --------------------------------------------------------------- numbers ----
_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
         "fifteen sixteen seventeen eighteen nineteen").split()
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_HI = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
    "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस "
    "छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस "
    "उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ "
    "छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी "
    "अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे "
    "पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे").split()


def number_words(n: int, lang: str = "en") -> str:
    """1258 -> 'one thousand two hundred and fifty-eight'. Hindi counts in lakh and crore.
    Anything outside 0..<1e12 comes back as digits."""
    if n < 0 or n >= 10 ** 12:
        return str(n)
    hindi = lang == "hi"
    if n == 0:
        return _HI[0] if hindi else _ONES[0]
    parts: list[str] = []
    steps = (((10 ** 7, "करोड़"), (10 ** 5, "लाख"), (1000, "हज़ार"), (100, "सौ")) if hindi else
             ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"), (100, "hundred")))
    for size, word in steps:
        if n >= size:
            parts.append(f"{number_words(n // size, lang)} {word}")
            n %= size
    if n:
        if hindi:
            parts.append(_HI[n])
        else:
            tail = _ONES[n] if n < 20 else _TENS[n // 10] + (f"-{_ONES[n % 10]}" if n % 10 else "")
            parts.append(f"and {tail}" if parts else tail)
    return " ".join(parts)


def _spoken_value(digits: str, lang: str) -> str:
    """'1.5' -> 'one point five'; '1,258' -> 'one thousand two hundred and fifty-eight'."""
    whole, _, frac = digits.replace(",", "").partition(".")
    out = number_words(int(whole), lang)
    if frac:
        point = "दशमलव" if lang == "hi" else "point"
        names = _HI if lang == "hi" else _ONES
        out += f" {point} " + " ".join(names[int(c)] for c in frac)
    return out


_NUM = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_MAGNITUDE = {"k": "thousand", "m": "million", "b": "billion", "bn": "billion",
              "thousand": "thousand", "million": "million", "billion": "billion",
              "trillion": "trillion", "lakh": "lakh", "crore": "crore"}
_HI_MAGNITUDE = {"thousand": "हज़ार", "million": "मिलियन", "billion": "बिलियन",
                 "trillion": "ट्रिलियन", "lakh": "लाख", "crore": "करोड़"}
_MONEY = re.compile(
    r"(₹|US\$|\$|€|£|\b[Rr]s\.?\s?)\s?(" + _NUM + r")"
    r"(?:\s?(thousand|million|billion|trillion|lakh|crore|bn|[KMBkmb])(?![A-Za-z]))?")
_PERCENT = re.compile(r"(?<![\w.])(" + _NUM + r")\s?(?:%|per ?cent\b)")
# only numbers that read badly as digits: comma-grouped, or five digits and more. Years, small
# counts, versions and model names ("2026", "7", "3.5", "RTX 4090") are said right by the voice.
_BIG = re.compile(r"(?<![\w.\-/:#])((?:\d{1,2}(?:,\d{2})+,\d{3}|\d{1,3}(?:,\d{3})+|\d{5,})(?:\.\d+)?)(?![\w\-/:]|[.,]\d)")
_UNIT = {"$": ("dollars", "डॉलर"), "US$": ("dollars", "डॉलर"), "€": ("euros", "यूरो"),
         "£": ("pounds", "पाउंड"), "₹": ("rupees", "रुपये")}


def say_numbers(text: str, lang: str = "en") -> str:
    """Money, percentages and big figures in words, so the voice never stops inside a number.
    Gujarati figures are left as digits: the model rewrite words them, the voice reads the rest."""
    if lang not in ("en", "hi"):
        return text
    hi = lang == "hi"

    def money(m: re.Match) -> str:
        sign, digits, mag = m.group(1), m.group(2), m.group(3)
        unit = _UNIT.get(sign.strip(), ("rupees", "रुपये"))[1 if hi else 0]
        value = _spoken_value(digits, lang)
        if mag:
            word = _MAGNITUDE[mag.lower()]
            value += f" {_HI_MAGNITUDE[word] if hi else word}"
        elif value in ("one", "एक"):
            unit = unit.rstrip("s") if not hi else unit
        return f"{value} {unit}"

    text = _MONEY.sub(money, text)
    text = _PERCENT.sub(lambda m: f"{_spoken_value(m.group(1), lang)} {'प्रतिशत' if hi else 'percent'}", text)
    return _BIG.sub(lambda m: _spoken_value(m.group(1), lang), text)


# --------------------------------------------------------------- cleaning ----
ALLOWED_TAGS = ("<short pause>", "<breath>", "<chuckle>")
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0000FE0F\U0000200D]")


def clean(text: str) -> str:
    """What is never said aloud: links, hashtags, emojis, markdown, brackets. The pipeline's
    scene joiner " . . . " becomes a paragraph break."""
    s = str(text or "")
    s = re.sub(r"\s*(?:\.\s){2,}\.\s*", "\n\n", s)
    s = re.sub(r"https?://\S+|\bwww\.\S+", "", s)
    s = re.sub(r"(?<!\S)#(?=[A-Za-z])\w+", "", s)
    s = _EMOJI.sub("", s)
    s = re.sub(r"<[^>\n]{0,30}>", "", s)
    s = re.sub(r"[*`|]+|(?<!\S)_+|_+(?!\S)|(?<!\S)~+", "", s)
    s = re.sub(r"(?m)^\s*(?:[-•·]|\d{1,2}[.)])\s+", "", s)
    s = re.sub(r"\s*\(([^)\n]{0,80})\)", r", \1,", s)
    s = re.sub(r"\[[^\]\n]{0,60}\]", "", s)
    s = re.sub(r"\s+[—–]\s+|\s+--\s+", "... ", s)
    s = re.sub(r"\s*;\s*", ". ", s)
    s = re.sub(r",\s*(?=[,.?!।])", "", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"[ \t]+([,!?।]|\.(?!\.))", r"\1", s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    return re.sub(r"\n\s*\n\s*", "\n\n", s).strip()


_CONTRACT = [(r"\bI am\b", "I'm"), (r"\b([Ii]t|[Tt]hat|[Tt]here|[Ww]hat|[Hh]ere) is\b", r"\1's"),
             (r"\b([Yy]ou|[Ww]e|[Tt]hey) are\b", r"\1're"),
             (r"\b([Yy]ou|[Ww]e|[Tt]hey|[Ii]t) will\b", r"\1'll"),
             (r"\b[Dd]o not\b", "don't"), (r"\b[Dd]oes not\b", "doesn't"),
             (r"\b[Cc]annot\b", "can't"), (r"\b[Ww]ill not\b", "won't"),
             (r"\b[Ii]s not\b", "isn't"), (r"\b[Ll]et us\b", "let's")]


def contract(text: str) -> str:
    for pat, to in _CONTRACT:
        text = re.sub(pat, to, text)
    return text


# --------------------------------------------------------------- scripts ----
_RANGE = {"hi": ("ऀ", "ॿ"), "gu": ("઀", "૿")}


def native_share(text: str, lang: str) -> float:
    """Share of letters (marks included) written in the language's own script."""
    lo, hi = _RANGE.get(lang, ("", ""))
    if not lo:
        return 1.0
    chars = [c for c in re.sub(r"<[^>]*>", "", text) if c.isalpha() or lo <= c <= hi]
    return sum(lo <= c <= hi for c in chars) / len(chars) if chars else 0.0


# --------------------------------------------------------- model rewrite ----
_LANG_RULE = {
    "en": "Speak natural everyday English, with contractions.",
    "hi": ("Speak everyday Hindi / Hinglish. Write every Hindi word in Devanagari letters (है, नहीं, आप), "
           "never in Latin letters, even where the script typed Hindi in Latin letters. English words "
           "(AI, website, GPU, download) stay in Latin letters."),
    "gu": ("Speak everyday Gujarati. Write every Gujarati word in Gujarati letters (છે, નથી, તમે), never in "
           "Latin letters, even where the script typed Gujarati in Latin letters. English words (AI, website, "
           "GPU) stay in Latin letters. Write numbers as Gujarati words."),
}


# pure reactions: a free-form aside came back as an invented claim ("this is all growing very fast")
_ASIDES = {
    "en": '"Think about that." "Seriously." "Here\'s the thing." "Stay with me." "Wild, right?"',
    "hi": '"सोचिए ज़रा।" "है ना?" "अब असली बात।" "ध्यान से सुनिए।"',
    "gu": '"વિચારો જરા." "છે ને?" "હવે અસલી વાત." "ધ્યાનથી સાંભળો."',
}


def rewrite_prompt(text: str, lang: str) -> str:
    """v3 (owner 2026-12-10: v2 was "still not like a real human"). Measured against human
    narrators, v2 was slow, chopped (a stop after every short, same-sized sentence) and did not
    talk TO anyone, so this asks for the opposite of those three."""
    figures = ("" if lang == "gu" else
               "- Keep every number, price, version and date exactly as written, in digits.\n")
    return f"""You are a YouTuber explaining this to ONE friend sitting across the table. Say the narration below the way you would really talk, not the way you would read it.
Rules:
- {_LANG_RULE.get(lang, _LANG_RULE["en"])}
- Same facts, same order. Add no new fact, claim, number, name, offer or call to action. Add no explanation, cause or result of your own, not even an obvious one. Drop no fact.
{figures}- Names of products, people and places stay as written.
- Rhythm like real talk: mix sentence lengths a lot. Mostly flowing sentences of 15 to 30 words joined with "and", "so", "because", "which", and in every paragraph one very short sentence of 2 to 5 words.
- Talk to "you". Say "I" or "we" now and then.
- Natural spoken markers, about one every 25 words ("so", "now", "okay", "I mean", "and honestly", "right?" / "तो", "देखिए", "मतलब", "है ना?"), never two together.
- Those short sentences, and about one aside every 75 words, may ONLY be taken word for word from this list: {_ASIDES.get(lang, _ASIDES["en"])}. Never make up a reaction or comment of your own.
- Never read a list as a list: fold the items into one sentence.
- At most one <short pause> before the biggest point and at most one <chuckle> or <breath> in the whole answer. No other tags.
- Group into short paragraphs of one thought each (2 to 3 sentences). No headings, lists, links, emojis or brackets.
Answer with the spoken words only.

NARRATION:
{text}"""


_NUMBER_WORDS = frozenset(_ONES[2:] + _TENS[2:] + ["hundred", "thousand", "million", "billion", "lakh", "crore"])


def _figures(text: str) -> list:
    return sorted(m.replace(",", "") for m in re.findall(r"\d+(?:[.,]\d+)*", text))


def _names(text: str) -> set:
    """Capitalised words that are not just the start of a sentence, plus mixed-case/digit tokens."""
    out = set()
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9.\-]*[A-Za-z0-9]", text):
        w = m.group(0)
        before = text[:m.start()].rstrip()
        starts = not before or before[-1] in ".!?:\"'\n"
        if any(c.isupper() for c in w[1:]) or any(c.isdigit() for c in w) or (w[0].isupper() and not starts):
            out.add(w.lower())
    return out


def rewrite_problem(out: str, source: str, lang: str = "en") -> str | None:
    """Why a model's script cannot be used, or None."""
    if not out or not any(c.isalpha() for c in out):
        return "empty"
    if re.search(r"\{|\}|\[|\]|https?:|www\.|(?m:^#)", out):
        return "link, bracket or heading"
    bare = re.sub(r"<[^>]*>", " ", out)
    src_words, out_words = len(source.split()), len(bare.split())
    low, high = (0.85, 1.5) if lang == "en" else (0.6, 1.8)
    if not low * src_words <= out_words <= high * src_words + 6:
        return f"length {out_words} words for {src_words}"
    if lang != "gu":
        want, got = _figures(source), _figures(bare)
        if want != got:
            return "figures changed"
    if lang == "en":
        had = {w for w in re.findall(r"[a-z]+", source.lower())}
        if any(w in _NUMBER_WORDS and w not in had for w in re.findall(r"[a-z]+", bare.lower())):
            return "new number in words"
        names = _names(source)
        low_out = bare.lower()
        lost = [n for n in names if n not in low_out]
        if len(lost) > max(0, len(names) // 10):
            return f"lost names: {', '.join(sorted(lost)[:3])}"
    elif native_share(bare, lang) < 0.5:
        return "not in the language's own script"
    return None


def spoken(text: str, lang: str = "en", ask=None) -> tuple:
    """(words to say, how). `ask(prompt)` returns the model's text; any failure or doubt
    gives the plain-code version."""
    source = clean(text)
    if not source:
        return "", "empty"

    def plain(why: str) -> tuple:
        s = contract(source) if lang == "en" else source
        return say_numbers(s, lang), f"code ({why})"

    if ask is None:
        return plain("no model")
    prompt = rewrite_prompt(source, lang)
    # one second try, only when a Hindi/Gujarati answer stayed in Latin letters
    for again in ("", "\nYour whole answer must be written in that language's own script."):
        try:
            out = str(ask(prompt + again) or "")
        except Exception as exc:  # noqa: BLE001 - the plain rewrite is always available
            return plain(type(exc).__name__)
        out = re.sub(r"^```\w*\s*|\s*```$", "", out.strip()).strip("\"“” \n")
        problem = rewrite_problem(out, source, lang)
        if problem != "not in the language's own script":
            break
    if problem:
        return plain(problem)
    out = re.sub(r"<[^>\n]{0,30}>", lambda m: m.group(0) if m.group(0) in ALLOWED_TAGS else "", out)
    out = re.sub(r"[*_`#]", "", _EMOJI.sub("", out))
    return say_numbers(re.sub(r"[ \t]{2,}", " ", out).strip(), lang), "model"


# ---------------------------------------------------------------- chunks ----
def chunks(text: str, max_chars: int) -> list:
    """Paragraphs (then sentences) packed up to `max_chars`. A split only ever falls after a
    sentence end followed by a space, so never inside a number."""
    pieces: list[str] = []
    for para in re.split(r"\n\s*\n|(?:\s*\.\s){2,}\.\s*", str(text or "")):
        para = para.strip()
        if not para:
            continue
        if len(para) <= max_chars:
            pieces.append(para)
        else:
            pieces.extend(p for p in re.split(r"(?<=[.!?।])\s+", para) if p)
    out: list[str] = []
    for p in pieces:
        if out and len(out[-1]) + len(p) + 2 <= max_chars:
            out[-1] += "\n\n" + p
        else:
            out.append(p)
    return out
