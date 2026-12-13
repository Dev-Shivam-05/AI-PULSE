"""Written narration -> the words a person would SAY (owner 2026-12-10: voices must sound human).

The method is the one the owner accepted for the Sitara voice on 2026-12-08
(SiteBlitz bots/sitara/spoken.mjs + knowledge/voice/HUMAN-SPEECH.md), ported to narration:
short uneven breaths, fillers used sparingly, numbers spoken in words with no pause inside
them, Hindi typed in Latin letters turned into their own script for the voice.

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
# Sitara keeps two tags; a narrator has no use for a chuckle either.
ALLOWED_TAGS = ("<short pause>", "<breath>")
_TAG = re.compile(r"</?(?:short pause|long pause|breath|chuckle|chuckles|sigh|laugh)>", re.I)
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0000FE0F\U0000200D]")


# the pipeline joins scenes with " . . . "; the scene's own full stop before it is kept
_JOINER = r"\s+\.\s+\.\s+\.(?:\s+|$)"


def strip_tags(text: str) -> str:
    """The words alone (captions and scene timing never see a tag)."""
    return re.sub(r"[ \t]{2,}", " ", _TAG.sub(" ", str(text or ""))).strip()


def clean(text: str) -> str:
    """What is never said aloud: links, hashtags, emojis, markdown, brackets. The pipeline's
    scene joiner " . . . " becomes a paragraph break."""
    s = str(text or "")
    s = re.sub(_JOINER, "\n\n", s)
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
_RANGE = {"hi": ("ऀ", "ॿ")}


def native_share(text: str, lang: str) -> float:
    """Share of letters (marks included) written in the language's own script."""
    lo, hi = _RANGE.get(lang, ("", ""))
    if not lo:
        return 1.0
    chars = [c for c in re.sub(r"<[^>]*>", "", text) if c.isalpha() or lo <= c <= hi]
    return sum(lo <= c <= hi for c in chars) / len(chars) if chars else 0.0


# --------------------------------------------------------- model rewrite ----
_WHO = {
    "en": "a tech YouTuber, in relaxed everyday English",
    "hi": ("a tech YouTuber, in everyday Hinglish: Hindi words in Devanagari letters (है, नहीं, आप), "
           "English words (AI, website, GPU, download) in Latin letters"),
}


def rewrite_prompt(text: str, lang: str) -> str:
    """Sitara's rewrite (bots/sitara/spoken.mjs rewritePrompt), turned from a voice note to a
    client into narration to one friend. Two additions only a video needs: the paragraphs map
    1:1 to scenes (scene timing and caption spelling read them), and a two-voice script keeps
    its speaker labels."""
    n = len([p for p in text.split("\n\n") if p.strip()])
    labels = re.search(r"(?m)^[AB]:", text)
    return f"""Rewrite the narration below as the exact words {_WHO.get(lang, _WHO["en"])} would SAY out loud, explaining it to one friend sitting next to them.
Rules:
- Same meaning and facts, same order. Add no new fact, claim, number, name, opinion or call to action. Drop nothing that matters.
- Keep every number, price, version and date exactly as written, in digits. Names of products, people and companies stay exactly as written.
- Talk, do not write: uneven sentence lengths, mostly short, loose spoken grammar, contractions. Talk to "you".
- At most one small filler in a paragraph (like "so", "okay", "yeah", "honestly"{', "तो", "मतलब"' if lang == "hi" else ""}). Use "..." for one hesitation now and then.
- At most one <short pause> before the thing that matters most, and at most one <breath> between two thoughts, in each paragraph. No other tags.
- Never read a list as a list: fold the items into one sentence.
- No links, emojis, lists, headings or brackets.
- Keep exactly {n} paragraph{'s' if n != 1 else ''}, one for each paragraph below, in the same order, separated by one blank line.{' Every paragraph keeps its speaker label ("A:" or "B:") at the start.' if labels else ''}
- About the same length as the narration, never longer than it by more than a few words.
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


def _paras(text: str) -> list:
    return [p.strip() for p in str(text or "").split("\n\n") if p.strip()]


def rewrite_problem(out: str, source: str, lang: str = "en") -> str | None:
    """Why a model's script cannot be used, or None."""
    if not out or not any(c.isalpha() for c in out):
        return "empty"
    if re.search(r"\{|\}|\[|\]|https?:|www\.|(?m:^#)", out):
        return "link, bracket or heading"
    if len(_paras(out)) != len(_paras(source)):
        return f"paragraphs {len(_paras(out))} for {len(_paras(source))}"
    label = re.compile(r"^([AB]):")
    if [bool(label.match(p)) and label.match(p).group(1) for p in _paras(out)] != \
            [bool(label.match(p)) and label.match(p).group(1) for p in _paras(source)]:
        return "speaker labels changed"
    bare = strip_tags(re.sub(r"<[^>]*>", " ", out))
    src_words, out_words = len(source.split()), len(bare.split())
    low, high = (0.85, 1.2) if lang == "en" else (0.6, 1.8)
    if not low * src_words <= out_words <= high * src_words + 6:
        return f"length {out_words} words for {src_words}"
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
    gives the plain-code version. Paragraphs (scenes) and speaker labels always survive."""
    source = clean(text)
    if not source:
        return "", "empty"

    def plain(why: str) -> tuple:
        s = contract(source) if lang == "en" else source
        return say_numbers(s, lang), f"code ({why})"

    if ask is None:
        return plain("no model")
    prompt = rewrite_prompt(source, lang)
    problem = "no answer"
    # one second try, only when a Hindi answer stayed in Latin letters
    for again in ("", "\nYour whole answer must be written in that language's own script."):
        try:
            out = str(ask(prompt + again) or "")
        except Exception as exc:  # noqa: BLE001 - the plain rewrite is always available
            return plain(type(exc).__name__)
        out = re.sub(r"^```\w*\s*|\s*```$", "", out.strip()).strip("\"“” \n")
        out = re.sub(r"\n\s*\n\s*", "\n\n", out)
        problem = rewrite_problem(out, source, lang)
        if problem != "not in the language's own script":
            break
    if problem:
        return plain(problem)
    out = re.sub(r"<[^>\n]{0,30}>", lambda m: m.group(0) if m.group(0) in ALLOWED_TAGS else "", out)
    out = re.sub(r"[*_`#]", "", _EMOJI.sub("", out))
    return say_numbers(re.sub(r"[ \t]{2,}", " ", out).strip(), lang), "model"


# ---------------------------------------------------------------- chunks ----
def pack(pieces: list, max_chars: int) -> list:
    """Paragraphs packed, in order, into chunks of up to `max_chars`."""
    out: list[str] = []
    for p in pieces:
        if out and len(out[-1]) + len(p) + 2 <= max_chars:
            out[-1] += "\n\n" + p
        else:
            out.append(p)
    return out


def chunks(text: str, max_chars: int) -> list:
    """Paragraphs (then sentences) packed up to `max_chars`. A split only ever falls after a
    sentence end followed by a space, so never inside a number."""
    pieces: list[str] = []
    for para in re.split(r"\n\s*\n|" + _JOINER, str(text or "")):
        para = para.strip()
        if not para:
            continue
        if len(para) <= max_chars:
            pieces.append(para)
        else:
            pieces.extend(p for p in re.split(r"(?<=[.!?।])\s+", para) if p)
    return pack(pieces, max_chars)
