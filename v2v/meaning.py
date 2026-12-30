"""Stateless local checks of one generated mono PCM16 result."""
import base64
import unicodedata

import numpy as np
import regex

from .conversation import generation_loop
from .profiles import translate
from .complete import decode

# 320 output phases per 441 input samples. A symmetric low-pass filter
# removes frequencies above the new Nyquist limit without adding delay.
_offset = np.arange(-48, 49)
_t = _offset - np.arange(320)[:, None] / 320
_bank = np.sinc(_t * (14600 / 22050)) * np.blackman(len(_offset))
FILTER = (_bank / _bank.sum(axis=1, keepdims=True)).astype("f")


def resample(raw, rate):
    if rate != 22050 or len(raw) % 2 or not rate * .4 <= len(raw) <= rate * 2 * 25:
        raise ValueError("Invalid voice buffer")
    x = np.frombuffer(raw, "<i2").astype("f") / 32768
    y = np.empty(round(len(x) * 320 / 441), "f")
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(x, 48), 97)
    for start in range(0, len(y), 4096):
        block = y[start:start+4096]
        index, phase = np.divmod(np.arange(start, start+len(block)) * 441, 320)
        np.einsum("ij,ij->i", windows[index], FILTER[phase], out=block)
    return y


# Small, conservative review cues, not semantic scores. Only compare within
# a language, after inference. Unknown words are never replaced.
NUMBERS = {
    "en": "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty",
    "es": "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte",
    "fr": "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf vingt",
}
NEGATIVE = {"en": "no not never cannot without", "es": "no nunca sin",
            "fr": "pas jamais sans", "ur": "نہیں مت", "de": "nicht nie niemals kein keine keinen keinem keiner keines ohne",
            "vi": "không chẳng chưa đừng"}
DATES = {
    "en": "today tomorrow yesterday monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december",
    "es": "hoy mañana ayer lunes martes miércoles jueves viernes sábado domingo",
    "fr": "aujourd’hui demain hier lundi mardi mercredi jeudi vendredi samedi dimanche",
}
UNITS = {
    "kg": "kg kilogram kilograms kilogramme kilogrammes kilogramo kilogramos",
    "km": "km kilometer kilometers kilometre kilometres kilómetro kilómetros kilomètre kilomètres",
    "mg": "mg milligram milligrams", "g": "g gram grams gramos grammes",
    "lb": "lb lbs pound pounds", "mi": "mile miles", "min": "minute minutes minuto minutos min",
    "h": "hour hours hora horas heure heures",
}


CURRENCY = {
    "dollar": "$ usd dollar dollars dólar dólares",
    "euro": "€ eur euro euros", "sterling": "£ gbp sterling",
    "rupee": "₹ rupee rupees", "yen": "¥ yen", "dong": "₫ vnd đồng",
}
CURRENCY_WORDS = {word:key for key, variants in CURRENCY.items() for word in variants.split()}
TOKEN = regex.compile(r"[\p{L}\p{M}]+(?:['-][\p{L}\p{M}]+)*|(?:[−-](?=\d))?\d+(?:[.,٫٬]\d+)*|[.٫]\d+|\p{Sc}")
CLOCK = regex.compile(r"(?<![\p{L}\d.,])(\d{1,2}|\p{L}+)(?::([0-5]\d))?(?:\s*([ap])\.?\s*m\b\.?)?",regex.I)


def quantity(raw, lang):
    """Normalize unambiguous groups without dropping fractional leading zeroes."""
    if raw.startswith(("-", "−")):
        return "-" + quantity(raw[1:], lang)
    if raw.isdecimal():
        return raw.lstrip("0") or "0"
    if "٫" in raw or "٬" in raw:
        point, group = "٫", "٬"
    elif lang in ("de","es","fr","vi"):
        point, group = ",", "."
    elif lang == "en":
        point, group = ".", ","
    else:
        return raw  # No guess about decimal vs thousands conventions.
    whole, _, fraction = raw.partition(point)
    if fraction and not fraction.isdecimal():
        return raw
    if group in whole:
        parts = whole.split(group)
        if not (1<=len(parts[0])<=3 and not parts[0].startswith("0") and all(len(x)==3 for x in parts[1:])):
            return raw
        whole = "".join(parts)
    if whole and not whole.isdecimal():
        return raw
    fraction = fraction.rstrip("0")
    return (whole.lstrip("0") or "0") + ("."+fraction if fraction else "")


def cues(text, lang):
    text = unicodedata.normalize("NFKC", text).replace("’", "'")
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    if lang=="fr":
        text = regex.sub(r"(?<=\d) (?=\d{3}(?!\d))","",text)
    numbers = {w:str(i) for i,w in enumerate(NUMBERS.get(lang, "").split())}
    times = []

    def clock(match):
        hour, minute, marker = match.groups()
        hour = numbers.get(hour.casefold(),hour)
        if (not minute and not marker) or not hour.isdecimal() or len(hour)>2:
            return match[0]
        hour = int(hour)
        if marker:
            if not 1<=hour<=12:
                return match[0]
            hour = hour%12 + (12 if marker.casefold()=="p" else 0)
        elif hour>23:
            return match[0]
        times.append((hour,int(minute or 0)))
        # Keep one number for the hour, including when a qualifier was added.
        return str(hour%12 or 12)

    text = CLOCK.sub(clock,text)
    tokens = TOKEN.findall(text)
    words = [w.casefold() for w in tokens]
    dates = DATES.get(lang, "").replace("’","'").split()
    neg = NEGATIVE.get(lang, "").split()

    def negative(sentence):
        return any(w in neg or (lang=="en" and w.endswith("n't"))
                   for w in TOKEN.findall(sentence.casefold()))

    clauses = [part for part in regex.split(r"[.!?。؟]+(?:\s+|$)",text) if part.strip()]
    result = {
        "numbers": [numbers[w] if w in numbers else quantity(w,lang)
                    for w in words if w in numbers or w[-1].isdecimal()],
        "negation": [negative(part) for part in clauses],
        "dates": [w for w in words if w in dates],
        "times": times,
        "currency": [CURRENCY_WORDS.get(w,w) for w in words
                     if w in CURRENCY_WORDS or unicodedata.category(w[0])=="Sc"],
        "units": [key for w in words for key, forms in UNITS.items() if w in forms.split()],
    }
    if lang in NUMBERS:
        # Compare title-case candidates, including subjects at the beginning.
        # Skip common function words, directives and sentence punctuation.
        skip = set(("the a an i it he she we they you do no not call please tell bring "
                    "buy pay give send meet at on in from to hello hi yes my your this "
                    "el la los las por llama sí le les une je il elle nous vous").split())
        result["names"] = {w.casefold() for w in tokens if len(w)>1 and w.istitle()
                           and w.casefold() not in dates and w.casefold() not in numbers
                           and w.casefold() not in skip and w.casefold() not in CURRENCY_WORDS}
    return result


def changes(left, right, lang):
    a, b = cues(left, lang), cues(right, lang)
    # Different punctuation alone can create more sentence boundaries.
    if len(a["negation"]) != len(b["negation"]):
        for side in (a,b):
            side["negation"] = any(side["negation"])
    return [key for key in a if a[key] != b[key]]


def listen(stack, phrase, dst):
    if not phrase.get("pcm"):
        if phrase.get("withheld") and phrase.get("speak"):
            return "", "Audio withheld for a possible translation error."
        if dst in getattr(getattr(stack, "native", None), "labels", {}):
            return "", "Voice was off." if phrase.get("speak") is False else "Selected voice unavailable."
        if dst not in stack.voice.profiles:
            return "", "No local voice for this language."
        return "", "Voice was off." if phrase.get("speak") is False else "No generated audio is available."
    code = stack.reg.codes["asr"].get(dst)
    if not code or not stack.reg.installed["asr"]:
        return "", "No local recognizer for this voice language."
    try:
        rate = phrase.get("rate")
        raw = base64.b64decode(phrase["pcm"], validate=True)
        if rate == 22050 and len(raw) > 2 * rate * 25:
            return "", "Audio exceeds the 25-second check limit."
        audio = resample(raw, rate)
        if np.max(np.abs(audio)) >= .003:
            model = stack.models[stack.default]
            # The decoder sees only audio and the exact target language.
            heard, detected = decode(model, audio, code)
            if (detected == code and regex.search(r"[\p{L}\p{N}]", heard)
                    and not generation_loop(heard)):
                return heard.strip(), ""
    except (ValueError, TypeError, RuntimeError, TimeoutError, BufferError):
        pass
    return "", "The generated voice couldn’t be read clearly."


class Deferred(Exception):
    pass


def check(stack, phrase, busy=lambda: False):
    if not isinstance(phrase, dict) or any(
        not isinstance(phrase.get(k), str) or not phrase[k].strip() or len(phrase[k]) > 4096
        for k in ("id", "src", "dst", "source", "target")
    ) or not regex.fullmatch("[0-9a-f]{32}", phrase["id"]):
        raise ValueError("Invalid result")
    src, dst = phrase["src"], phrase["dst"]
    if not stack.reg.supports_phrase(src, dst):
        raise ValueError("Unsupported route")
    if busy():
        raise Deferred
    heard, reason = listen(stack, phrase, dst)
    if busy():
        raise Deferred
    comparison = heard or phrase["target"]
    flags = changes(phrase["target"], heard, dst) if heard else []
    manual = ""
    back = ""
    if src == dst:
        back = comparison
    elif not stack.reg.leg(dst, src):
        manual = "No direct translation back is available. Compare manually."
    else:
        try:
            back = translate(stack.mt, comparison, dst, src, retry=True)["text"]
        except (RuntimeError, TimeoutError, BufferError, ValueError):
            back = ""
        if not back.strip() or generation_loop(back):
            back = ""
            manual = "Couldn’t translate back. Compare manually."
    if back:
        flags.extend(changes(phrase["source"], back, src))
    return dict(id=phrase["id"], heard=heard, reason=reason, back=back,
                manual=manual, flags=sorted(set(flags)))
