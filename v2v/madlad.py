"""Opt-in local MADLAD-400 translation for explicitly selected microphone routes."""
import json
import re
import unicodedata

from .conversation import generation_loop
from .neural_assets import assets

TAG = re.compile(r"<2([a-z]{2,3}(?:_[A-Za-z]+)?)>")
SPECIAL = re.compile(r"<(?:2[^<>\s]*|/?s|unk|pad|mask|ctrl[0-9]+|extra_id_\d+)>")


def directions(spec, registry, codes):
    """Intersect the exact installed app routes and model language tags."""
    selected = set()
    for entry in spec.split(","):
        src, sep, dst = entry.partition(":")
        if (not sep or src == dst or src not in codes or dst not in codes
                or not registry.supports_phrase(src, dst) or (src, dst) in selected):
            raise ValueError("Unsupported or duplicate MADLAD direction")
        selected.add((src, dst))
    return frozenset(selected)


class Madlad:
    def __init__(self, registry, spec):
        import ctranslate2 as ct
        import sentencepiece as sp

        root = assets("madlad")
        self.sp = sp.SentencePieceProcessor(model_file=str(root / "spiece.model"))
        vocab = json.loads((root / "shared_vocabulary.json").read_text())
        if (len(vocab) != len(self.sp) or self.sp.eos_id() != 2 or vocab[2] != "</s>"
                or any(self.sp.id_to_piece(i) != word for i, word in enumerate(vocab))):
            raise ValueError("MADLAD vocabulary mismatch")
        codes = {m[1] for word in vocab if (m := TAG.fullmatch(word))}
        self.routes = directions(spec, registry, codes)
        self.model = ct.Translator(str(root), device="cpu", compute_type="int8_float32",
                                   inter_threads=1, intra_threads=5)

    def encode(self, text, src, dst):
        if (src, dst) not in self.routes or not text.strip() or len(text) > 4096:
            raise ValueError("Invalid MADLAD input")
        if SPECIAL.search(unicodedata.normalize("NFKC", text)):
            raise ValueError("Reserved token")
        # T5 uses a target-language tag on the encoder and a single source EOS.
        tag = f"<2{dst}>"
        ids = self.sp.encode(f"{tag} {text}", out_type=int)
        if len(ids) >= 512 or self.sp.unk_id() in ids:
            raise ValueError("Oversize or unsupported input")
        tokens = [self.sp.id_to_piece(i) for i in ids]
        if tokens[:2] != ["▁", tag] or any(SPECIAL.search(t) for t in tokens[2:]):
            raise ValueError("Invalid target tag")
        return tokens + ["</s>"]

    def decode(self, result):
        seq, = result.hypotheses
        if not seq or len(seq) >= 255 or any(SPECIAL.search(t) for t in seq):
            raise ValueError("Invalid or incomplete translation")
        text = self.sp.decode(seq).strip()
        if not text or "\ufffd" in text or SPECIAL.search(text) or generation_loop(text):
            raise ValueError("Invalid output")
        return text

    def __call__(self, text, src, dst):
        tokens = self.encode(text, src, dst)
        result, = self.model.translate_batch([tokens], beam_size=1, max_input_length=512,
                                              max_decoding_length=256)
        return self.decode(result)

    def close(self):
        self.model.unload_model()
