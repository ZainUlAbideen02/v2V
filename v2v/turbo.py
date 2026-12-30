"""Pinned local multilingual Turbo. Forward transcription only, no prompting."""
import json

import numpy as np

from .neural_assets import assets


def mel_bank():
    # Whisper v3 Slaney bands. Unlike Tiny/Small this requires 128 filters.
    mel = np.linspace(0, 15 + np.log(8)*27/np.log(6.4), 130)
    hz = np.where(mel < 15, mel*200/3, 1000*np.exp((mel-15)*np.log(6.4)/27))
    delta = np.diff(hz)
    slopes = (np.arange(201)[None, :]*40 - hz[:-1, None])/delta[:, None]
    triangles = np.maximum(0, np.minimum(slopes[:-1], 1-slopes[1:]))
    return (triangles*(2/(hz[2:]-hz[:-2]))[:, None]).astype("f")


BANK = mel_bank()


def features(audio):
    if audio.ndim != 1 or not 0 < len(audio) <= 240000 or not np.isfinite(audio).all():
        raise ValueError("Invalid forward audio")
    padded = np.pad(audio, (0, 480000-len(audio)))
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(padded, 200, mode="reflect"), 400)
    spectrum = np.fft.rfft(frames[:-1:160]*np.hanning(401)[:-1].astype("f"))
    log = np.log10(np.maximum(BANK @ (abs(spectrum.T)**2), 1e-10))
    return np.ascontiguousarray(((np.maximum(log, log.max()-8)+4)/4)[None], dtype="f")


class Turbo:
    def __init__(self, device="mps"):
        import ctranslate2 as ct
        base = assets("turbo")
        spec = json.loads((base/"preprocessor_config.json").read_text())
        if (spec["feature_size"], spec["sampling_rate"], spec["n_fft"], spec["hop_length"]) != (128,16000,400,160):
            raise ValueError("Incompatible feature extractor")
        self.ct = ct
        self.vocab = json.loads((base/"vocabulary.json").read_text())
        tokenizer = json.loads((base/"tokenizer.json").read_text())
        bpe = tokenizer["model"]["vocab"]
        if (any(self.vocab[i] != word for word,i in bpe.items()) or
                any(self.vocab[t["id"]] != t["content"] for t in tokenizer["added_tokens"])):
            raise ValueError("Tokenizer mismatch")
        self.eos = self.vocab.index("<|endoftext|>")
        config = json.loads((base/"config.json").read_text())
        self.codes = {self.vocab[i][2:-2] for i in config["lang_ids"]}
        printable = [*range(33,127), *range(161,173), *range(174,256)]
        self.byte = {chr(i): i for i in printable}
        for i, value in enumerate(x for x in range(256) if x not in printable):
            self.byte[chr(256+i)] = value
        self.model = ct.models.Whisper(str(base), device=device,
            compute_type="float16" if device == "mps" else "int8_float32", intra_threads=4, inter_threads=1)

    def _result(self, audio, lang, **opts):
        if lang not in self.codes:
            raise ValueError("Unsupported Turbo language")
        prompt = ["<|startoftranscript|>", f"<|{lang}|>", "<|transcribe|>", "<|notimestamps|>"]
        x = self.ct.StorageView.from_array(features(audio))
        return self.model.generate(x, [prompt], beam_size=1, max_length=448, **opts)[0]

    def generate(self, audio, lang, **opts):
        return self._result(audio, lang, **opts).sequences_ids[0]

    def decode(self, ids):
        if len(ids) >= 224 or any(not 0 <= i < self.eos for i in ids):
            return ""
        text = "".join(self.vocab[i] for i in ids)
        return bytes(self.byte[c] for c in text).decode("utf-8", "replace").strip()

    @staticmethod
    def accept(result):
        # Preview screening threshold, not a calibrated probability.
        scores = result.scores
        return len(scores) == 1 and np.isfinite(scores[0]) and scores[0] >= -0.8

    def __call__(self, audio, lang):
        result = self._result(audio, lang, return_scores=True)
        if not self.accept(result):
            return "", lang
        return self.decode(result.sequences_ids[0]), lang

    def close(self):
        self.model.unload_model()
