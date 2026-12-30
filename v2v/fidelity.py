"""Conservative checks on microphone translations before speech synthesis."""
from collections import Counter
import unicodedata

import regex

from .meaning import NEGATIVE, TOKEN, cues, NUMBERS
from .conversation import generation_loop
from .profiles import translate

# Relative days are sets because some languages use the same word for
# yesterday and tomorrow. Never infer the direction of an ambiguous date.
DAYS = {
    "en": ("yesterday", "today", "tomorrow"),
    "es": ("ayer", "hoy", "mañana"),
    "fr": ("hier", "aujourd'hui", "demain"),
    "ur": ("کل", "آج", "کل"),
    "hi": ("कल", "आज", "कल"),
    "it": ("ieri", "oggi", "domani"),
    "pt": ("ontem", "hoje", "amanhã"),
    "ru": ("вчера", "сегодня", "завтра"),
    "vi": ("hôm qua", "hôm nay", "ngày mai"),
}
NEGATIONS = {**NEGATIVE, "fr": "non pas jamais sans", "it": "non mai senza",
             "pt": "não nunca sem", "hi": "नहीं मत", "ur": "نہیں نہ مت"}


def words(text):
    return TOKEN.findall(unicodedata.normalize("NFKC", text).casefold().replace("’", "'"))


def negative(tokens, lang):
    markers = NEGATIONS[lang].split()
    return any(w in markers or (lang == "en" and w.endswith("n't")) for w in tokens)


def digits(tokens):
    return Counter("".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in t)
                   for t in tokens if t[-1].isdecimal())


def conflict(text, target, src, dst):
    """A reason to withhold automatic speech. An empty result proves nothing."""
    if src == dst:
        return ""
    left, right = words(text), words(target)
    if src in NEGATIONS and dst in NEGATIONS and negative(left, src) != negative(right, dst):
        return "negation"
    if src in DAYS and dst in DAYS:
        a, b = " " + " ".join(left) + " ", " " + " ".join(right) + " "
        for day in set(DAYS[src]):
            if f" {day} " in a and not any(f" {y} " in b for x, y in zip(DAYS[src], DAYS[dst]) if x == day):
                return "date"
    # Accept equivalent digit scripts and local decimal separators.
    left_digits, right_digits = digits(left), digits(right)
    if left_digits and right_digits:
        a, b = cues(text, src), cues(target, dst)
        if a["times"] and b["times"] and Counter(a["times"]) != Counter(b["times"]):
            return "time"
        if left_digits != right_digits and a["numbers"] != b["numbers"]:
            return "number"
        if (src in NEGATIONS and negative(left, src) and len(a["numbers"]) > 1
                and a["numbers"] != b["numbers"]):
            return "number"
    elif left_digits and dst in NUMBERS and len(left_digits) == 1:
        # Only flag small integers covered by our target number lexicon.
        value = next(iter(left_digits))
        if value.isdecimal() and len(value) <= 2 and 2 <= int(value) <= 20:
            if str(int(value)) not in comparable(target, dst):
                return "number"
    return ""


def comparable(text, lang):
    numbers = {w: str(i) for i, w in enumerate(NUMBERS.get(lang, "").split())}
    return [numbers.get(w, w) for w in words(text)]


def alternatives(mt, text, src, dst):
    """Bounded direct candidates for the microphone instruction check."""
    codes = mt.routes.route(src, dst)["mt"]["codes"]
    if len(codes) != 2 or not mt.routes.leg(src, dst):
        return
    a, b = codes
    tokens = [f"__{a}__"] + mt.sp.encode(text, out_type=str) + ["</s>"]
    if len(tokens) > 96 or any(regex.fullmatch("__[a-z]{2,3}__", t) for t in tokens[1:]):
        return
    prefix = f"__{b}__"
    result = mt.model.translate_batch([tokens], target_prefix=[[prefix]], beam_size=3,
                                        num_hypotheses=3, max_input_length=96, max_decoding_length=96)[0]
    for seq in result.hypotheses:
        if not seq or seq[0] != prefix or len(seq) >= 95:
            continue
        candidate = mt.sp.decode(seq[1:]).strip()
        if candidate and not regex.search("__[a-z]{2,3}__", candidate):
            yield candidate


def check_instruction(stack, text, target, src, dst, cancelled, *, allow_alternatives=True):
    """Seek an exact lexical round trip for short negated quantities only."""
    tokens = comparable(text, src)
    if (src not in NEGATIONS or not negative(tokens, src) or digits(tokens).total() != 1
            or len(tokens) > 24 or not stack.reg.leg(dst, src)):
        return target, ""
    # A mismatch can also mean a legitimate paraphrase. Keep the original
    # text visible if we cannot resolve it. Never synthesize the back translation.
    def matches(candidate):
        back = translate(stack.mt, candidate, dst, src, retry=False)["text"]
        return bool(back) and not generation_loop(back) and comparable(back, src) == tokens

    try:
        if not cancelled() and matches(target):
            return target, ""
        if allow_alternatives and not cancelled():
            for other in alternatives(stack.mt, text, src, dst):
                if cancelled():
                    break
                if other != target and not generation_loop(other) and not conflict(text, other, src, dst):
                    if matches(other):
                        return other, ""
    except (ValueError, RuntimeError, TimeoutError, BufferError):
        pass
    return target, "instruction"
