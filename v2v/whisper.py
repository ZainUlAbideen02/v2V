"""CPU Whisper adapter. Fixed 30 s log-mel input and explicit byte BPE decode."""
import json
import numpy as np

from .assets import provision


def filters():
    # Slaney mel scale with area normalization. 80 triangular bands.
    mel = np.linspace(0, 15 + np.log(8) / (np.log(6.4)/27), 82)
    hz = np.where(mel < 15, mel * 200/3, 1000 * np.exp((mel-15)*np.log(6.4)/27))
    slopes = (np.arange(201)[None, :] * 40 - hz[:-1, None]) / np.diff(hz)[:, None]
    banks = np.maximum(0, np.minimum(slopes[:-1], 1-slopes[1:]))
    return (banks * (2/(hz[2:]-hz[:-2]))[:, None]).astype("f")


BANK = filters()


def features(audio: np.ndarray) -> np.ndarray:
    if audio.ndim != 1 or not 0 < len(audio) <= 480000 or not np.isfinite(audio).all():
        raise ValueError("invalid audio")
    x = np.pad(audio, (0, 480000 - len(audio)))
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(x, 200, mode="reflect"), 400)
    spec = np.fft.rfft(windows[:-1:160] * np.hanning(401)[:-1].astype("f"))
    mel = np.log10(np.maximum(BANK @ (np.abs(spec.T) ** 2), 1e-10))
    return np.ascontiguousarray(((np.maximum(mel, mel.max()-8)+4)/4)[None], dtype="f")


class Whisper:
    def __init__(self):
        import ctranslate2 as ct
        base = provision("asr")
        self.ct = ct
        self.model = ct.models.Whisper(str(base), device="cpu", compute_type="float32",
                                       inter_threads=1, intra_threads=4)
        self.vocab = (base / "vocabulary.txt").read_text().split("\n")
        self.codes = {self.vocab[i][2:-2] for i in json.loads((base/"config.json").read_text())["lang_ids"]}
        printable = [*range(33,127), *range(161,173), *range(174,256)]
        self.bytes = {chr(i): i for i in printable}
        for i, b in enumerate(x for x in range(256) if x not in printable):
            self.bytes[chr(256+i)] = b

    def __call__(self, audio: np.ndarray, lang: str, *, reject_cap=False) -> tuple[str, str]:
        x = self.ct.StorageView.from_array(features(audio))
        if lang == "auto":
            tag, prob = self.model.detect_language(x)[0][0]
            if prob < 0.35:
                return "", "und"
            lang = tag[2:-2]
        if lang not in self.codes:
            raise ValueError("unsupported input")
        prompt = ["<|startoftranscript|>", f"<|{lang}|>", "<|transcribe|>", "<|notimestamps|>"]
        result = self.model.generate(x, [prompt], beam_size=1, max_length=320)[0]
        ids = result.sequences_ids[0]
        if reject_cap and len(ids) >= 320 - len(prompt):
            raise ValueError("Voice recognition reached token limit")
        raw = "".join(self.vocab[i] for i in ids if i < 50257)
        return bytes(self.bytes[c] for c in raw).decode("utf-8", "replace").strip(), lang

    def close(self):
        self.model.unload_model()
