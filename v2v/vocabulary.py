"""Optional local vocabulary for a single Whisper request, without model mutation."""
from copy import copy
from functools import lru_cache
import json
import unicodedata

import regex

from .assets import folder

# Byte-level pretokenization from the installed Whisper tokenizer.
PARTS = regex.compile(r"'s|'t|'re|'ve|'m|'ll|'d| ?\p{L}+| ?\p{N}+| ?[^\s\p{L}\p{N}]+|\s+(?!\S)|\s+")


@lru_cache(maxsize=1)
def merge_ranks():
    # The ASR loader verifies the shared tokenizer artifact on startup.
    model = json.loads((folder("asr")/"tokenizer.json").read_bytes())["model"]
    return {tuple(pair.split()): i for i, pair in enumerate(model["merges"])}


def terms(raw):
    if not isinstance(raw, str) or len(raw) > 120 or "<|" in raw or "|>" in raw:
        raise ValueError("Invalid vocabulary")
    items = []
    for term in regex.split("[,،，]", unicodedata.normalize("NFC", raw)):
        term = " ".join(term.split())
        if not term or term in items:
            continue
        if len(term) > 40 or len(items) >= 6 or not regex.search(r"\p{L}", term):
            raise ValueError("Use up to six short names or terms.")
        items.append(term)
    return items


def encode(words, byte_map):
    """Merge byte symbols by tokenizer rank. Never interpret text as control tokens."""
    ranks = merge_ranks()
    chars = {value:key for key, value in byte_map.items()}
    tokens = []
    for part in PARTS.findall(" " + ", ".join(words)):
        pieces = [chars[b] for b in part.encode()]
        while len(pieces) > 1:
            pair = min(zip(pieces, pieces[1:]), key=lambda p:ranks.get(p, float("inf")))
            if pair not in ranks:
                break
            merged = []
            i = 0
            while i < len(pieces):
                if i+1 < len(pieces) and (pieces[i],pieces[i+1]) == pair:
                    merged.append("".join(pair))
                    i += 2
                else:
                    merged.append(pieces[i])
                    i += 1
            pieces = merged
        tokens.extend(pieces)
    if len(tokens) > 64:
        raise ValueError("Shorten the vocabulary.")
    return tokens


class _Prompted:
    def __init__(self, model, prefix):
        self.model = model
        self.prefix = prefix

    def generate(self, features, prompts, **options):
        return self.model.generate(features, [self.prefix + p for p in prompts], **options)


def recognize(model, audio, language, vocabulary=""):
    words = terms(vocabulary)
    if not words:
        return model(audio, language)
    if language == "auto":
        raise ValueError("Select the spoken language for vocabulary hints.")
    view = copy(model)
    prefix = ["<|startofprev|>", *encode(words, model.bytes)]
    view.model = _Prompted(model.model, prefix)
    return view(audio, language)


WORD = regex.compile(r"[\p{L}\p{M}\p{N}]+(?:['’\-][\p{L}\p{M}\p{N}]+)*")


def candidates(text, vocabulary):
    """Only consider single terms with a near spelling, never whole sentence edits."""
    from .live import edits
    choices = {}
    for name in terms(vocabulary):
        if name.isalpha() and 5 <= len(name) <= 40:
            choices[name.casefold()] = name
    for match in WORD.finditer(text):
        word = match[0]
        if not word.isalpha() or len(word) < 5 or word.casefold() in choices:
            continue
        options = [name for key, name in choices.items()
                   if abs(len(key)-len(word)) <= 1
                   and key[0] == word.casefold()[0]
                   and edits(key,word.casefold()) == 1]
        if len(options) == 1:
            yield match, options[0]


def guarded(model, audio, language, vocabulary):
    """Keep baseline unless a second decode confirms exactly one proposed spelling."""
    plain, code = model(audio, language)
    options = list(candidates(plain, vocabulary))
    if len(options) != 1:
        return plain, code
    match, name = options[0]
    proposed = plain[:match.start()] + name + plain[match.end():]
    hinted, _ = recognize(model, audio, language, name)
    if hinted.casefold() == proposed.casefold():
        return proposed, code
    return plain, code
