"""Stateless local checks of one generated mono PCM16 result."""
import base64
import unicodedata

import numpy as np
import regex

from .conversation import generation_loop
from .profiles import translate
from .whisper import Whisper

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
            "fr": "pas jamais sans", "ur": "نہیں مت", "de": "nicht nie kein"}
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


def cues(text, lang):
    text = unicodedata.normalize("NFKC", text).replace("’", "'")
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    if lang == "en":
        text = regex.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text)
    # Match a meridiem only after a number so “I am” is not a time.
    numbers = {w:str(i) for i,w in enumerate(NUMBERS.get(lang, "").split())}
    clock = regex.findall(r"\b(\d{1,2}):(\d{2})\b", text)
    times = [(int(h), int(m)) for h,m in clock]
    for number, marker in regex.findall(r"(\d+|\p{L}+)\s*([ap])\.?\s*m\b", text.casefold()):
        if number.isdecimal() or number in numbers:
            times.append(marker)
    tokens = regex.findall(r"[\p{L}\p{M}]+(?:['-][\p{L}\p{M}]+)*|\d+", text)
    words = [w.casefold() for w in tokens]
    dates = DATES.get(lang, "").replace("’","'").split()
    neg = NEGATIVE.get(lang, "").split()
    result = {
        "numbers": [str(int(w)) if w.isdecimal() else numbers[w]
                    for w in words if w.isdecimal() or w in numbers],
        "negation": any(w in neg or (lang=="en" and w.endswith("n't")) for w in words),
        "dates": [w for w in words if w in dates],
        "times": times,
        "units": [key for w in words for key, forms in UNITS.items() if w in forms.split()],
    }
    if lang in NUMBERS:
        result["names"] = {w.casefold() for w in tokens[1:] if len(w)>1 and w.istitle()
                           and w.casefold() not in dates and w.casefold() not in numbers}
    return result


def changes(left, right, lang):
    a, b = cues(left, lang), cues(right, lang)
    return [key for key in a if a[key] != b[key]]


def listen(stack, phrase, dst):
    if not phrase.get("pcm"):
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
            opts = {"reject_cap": True} if isinstance(model, Whisper) else {}
            heard, detected = model(audio, code, **opts)
            if (detected == code and regex.search(r"[\p{L}\p{N}]", heard)
                    and "�" not in heard and not generation_loop(heard)):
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
    if (src not in stack.reg.codes["asr"] or not stack.reg.installed["asr"]
            or (src != dst and not stack.reg.leg(src, dst))):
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
