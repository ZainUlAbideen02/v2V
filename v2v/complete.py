"""One-pass completion checks for microphone and generated speech only."""
from copy import copy

from .whisper import Whisper


class _IncompletePhrase(Exception):
    pass


class _Decoder:
    """Request-local lookahead for the installed CTranslate2 Whisper decoder."""
    def __init__(self, native, size):
        self.size = size
        self.native = native

    def generate(self, *args, max_length, **kwargs):
        # This backend returns at most max_length // 2 IDs and strips EOS.
        # Allow one extra ID in this same pass to distinguish a valid phrase
        # exactly at the old limit from a prefix which would keep going.
        results = self.native.generate(*args, max_length=max_length+2, **kwargs)
        if len(results) != 1 or len(results[0].sequences_ids) != 1:
            raise _IncompletePhrase
        ids = results[0].sequences_ids[0]
        if len(ids) > max_length // 2 or any(not 0 <= i < self.size for i in ids):
            raise _IncompletePhrase
        return results


def decode(model, audio, code):
    if isinstance(model, Whisper):
        model = copy(model)
        model.model = _Decoder(model.model, len(model.vocab))
    try:
        text, detected = model(audio, code)
    except _IncompletePhrase:
        return "", code
    return ("" if "\ufffd" in text else text.strip()), detected
