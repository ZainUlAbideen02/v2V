"""Optional local CTranslate2 Urdu checkpoint.

This model is deliberately opt-in.  The normal Tiny, Small and Turbo routes
remain unchanged unless the product is launched with ``--urdu-model``.
"""
import json
from pathlib import Path

import numpy as np

from .whisper import features


class UrduFineTuned:
    def __init__(self, path, device="mps"):
        import ctranslate2 as ct

        self.ct = ct
        self.base = Path(path)
        if not self.base.is_dir():
            raise ValueError("Urdu checkpoint directory does not exist")
        self.vocab = json.loads((self.base / "vocabulary.json").read_text())
        self.ur = self.vocab.index("<|ur|>")
        self.prompt = [self.vocab.index(token) for token in (
            "<|startoftranscript|>", "<|ur|>", "<|transcribe|>", "<|notimestamps|>")]
        self.eos = self.vocab.index("<|endoftext|>")
        printable = [*range(33, 127), *range(161, 173), *range(174, 256)]
        self.byte = {chr(i): i for i in printable}
        for i, value in enumerate(x for x in range(256) if x not in printable):
            self.byte[chr(256 + i)] = value
        compute = "float16" if device == "mps" else "int8_float32"
        self.model = ct.models.Whisper(str(self.base), device=device,
                                       compute_type=compute, intra_threads=4,
                                       inter_threads=1)

    def __call__(self, audio: np.ndarray, lang: str):
        if lang != "ur":
            raise ValueError("Urdu checkpoint only supports ur")
        result = self.model.generate(
            self.ct.StorageView.from_array(features(audio)), [self.prompt],
            beam_size=1, max_length=448)[0]
        ids = result.sequences_ids[0]
        if len(ids) >= 448 or any(not 0 <= i < self.eos for i in ids):
            return "", lang
        raw = "".join(self.vocab[i] for i in ids)
        return bytes(self.byte[c] for c in raw).decode("utf-8", "replace").strip(), lang

    def close(self):
        self.model.unload_model()
