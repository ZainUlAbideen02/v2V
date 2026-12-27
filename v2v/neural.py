"""Opt-in local voice workers. One bounded utterance per serialized request."""
import ctypes as ct
import json
from multiprocessing import get_context
from pathlib import Path
import re
import sys
import textwrap
import time
import unicodedata

import numpy as np

from .native import Native, canonical
from .neural_assets import assets

DIGITS = "صفر ایک دو تین چار پانچ چھ سات آٹھ نو".split()
URDU_MAP = str.maketrans({"ي":"ی", "ك":"ک", "“":'"', "”":'"', "’":"'", "—":"،", "–":"،",
                          "ـ":"", "\u200b":" "})
# These bindings choose both the speaker pack and the phonemizer locale.
PACKS = {"en-US":"en", "es-ES":"es", "fr-FR":"fr", "de-DE":"de", "hi-IN":"hi"}
PHONES = {"en-US":"en-US", "es-ES":"es", "fr-FR":"fr-FR", "de-DE":"de", "hi-IN":"hi"}


def urdu_parts(text, vocab):
    words = []
    for c in unicodedata.normalize("NFKC", text).translate(URDU_MAP):
        if unicodedata.category(c) == "Cf":
            continue
        digit = unicodedata.decimal(c, None)
        words.append(c if digit is None else f" {DIGITS[digit]} ")
    normalized = " ".join("".join(words).split())
    if (len(normalized) > 400 or not any("\u0600" <= c <= "\u06ff" and c.isalpha()
                                        for c in normalized) or set(normalized).difference(vocab)):
        raise ValueError("Unsupported Urdu text")
    return [piece for line in re.split(r"(?<=[۔.!؟?])\s+", normalized)
            for piece in textwrap.wrap(line, 100, break_long_words=False, break_on_hyphens=False)]


def session(path):
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.log_severity_level = 3
    return ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])


class Urdu:
    def __init__(self, root, bindings):
        self.vocab = json.loads((root/"urdu-vocabulary.json").read_text())
        self.acoustic = session(root/"urdu-acoustic.onnx")
        self.vocoder = session(root/"urdu-vocoder.onnx")

    def render(self, target, text):
        waves = []
        for part in urdu_parts(text, self.vocab):
            ids = [0]
            for char in part:
                ids.extend((self.vocab[char], 0))
            mel, = self.acoustic.run(["mel"], {"x":np.array([ids], "int64"),
                "x_lengths":np.array([len(ids)], "int64"), "scales":np.array([.667, 1.], "f")})
            audio = self.vocoder.run(None, {self.vocoder.get_inputs()[0].name:mel})[0].reshape(-1)
            if not len(audio) or not np.isfinite(audio).all() or np.max(abs(audio)) < .001:
                raise ValueError("Incomplete utterance")
            if waves:
                waves.append(np.zeros(4410, "f"))
            waves.append(audio)
        return canonical(np.concatenate(waves), 22050)


def compact_ipa(ipa):
    for pair, token in zip("a^ɪ a^ʊ d^z d^ʒ e^ɪ o^ʊ ə^ʊ s^s t^s t^ʃ ɔ^ɪ".split(), "IWʣʤAOQSʦʧY"):
        ipa = ipa.replace(pair, token)
    return ipa.translate(str.maketrans("ɭɫɵε", "lløɛ", "^-\u032a\u0329\u030d\u032f"))


class Kitten:
    """INT8 graph with local CMU and eSpeak IPA frontend, no Hub client."""
    def __init__(self, root, bindings):
        from .voice import Engine
        config = json.loads((root/"config.json").read_text())
        if config["sample_rate"] != 24000 or config["phonemizer"] != "v2":
            raise ValueError("Unexpected Kitten model")
        self.styles = {}
        self.bindings = bindings
        self.vocab = json.loads((root/"vocab.json").read_text())
        self.lexicon = json.loads((root/"g2p/cmu_misaki_us.json").read_text())
        for lang, (locale, speaker) in bindings.items():
            spec = config["languages"][PACKS[locale]]
            with np.load(root/spec["voices"], allow_pickle=False) as pack:
                self.styles[lang] = pack[speaker.lower()]
        self.net = session(root/"kitten_tts_2_mini.onnx")
        self.engine = Engine()
        self.ipa = self.engine.lib.espeak_TextToPhonemes
        self.ipa.argtypes = [ct.POINTER(ct.c_char_p), ct.c_int, ct.c_int]
        self.ipa.restype = ct.c_char_p

    def phonemes(self, lang, text):
        import regex
        locale, _ = self.bindings[lang]
        self.engine.select(PHONES[locale])
        script = "Devanagari" if lang == "hi" else "Latin"
        if not regex.fullmatch(rf"[\p{{{script}}}\p{{M}}\p{{Nd}}।॥ .,!?;:…'’()¿¡—\-]+", text):
            raise ValueError("Unsupported script or symbol")
        text = text.replace("।", ".").replace("॥", ".").replace("’", "'")
        parts = []
        for piece in re.split(r"((?<!\d)[.,:;!?…()]|[.,:;!?…()](?!\d))", text):
            piece = piece.strip(" ¿¡")
            if not piece:
                continue
            if piece in ".,:;!?…()":
                parts.append(piece)
                continue
            if lang == "en" and re.fullmatch("[a-zA-Z' ]+", piece):
                words = [self.lexicon.get(w.lower()) for w in piece.split()]
                if words and all(words):
                    parts.append(" ".join(words))
                    continue
            raw = piece.encode()
            ptr = ct.c_char_p(raw)
            while ptr.value:
                old = ptr.value
                phones = self.ipa(ct.byref(ptr), 1, 2 | 128 | (ord("^") << 8))
                if not phones or old == ptr.value:
                    raise ValueError("Unspoken input")
                ipa = compact_ipa(phones.decode().strip())
                if lang == "hi":
                    ipa = re.sub(r"r\.(?=\S)", "ɽ", ipa.replace("r.h", "ɽʰ"))
                parts.append(ipa)
        result = re.sub(r" +([.,;:!?…])", r"\1", " ".join(parts))
        if not any(c.isalpha() for c in result) or set(result).difference(self.vocab):
            raise ValueError("Unmapped phonemes")
        return result

    def render(self, target, text):
        phones = self.phonemes(target, unicodedata.normalize("NFC", text))
        ids = [0, *(self.vocab[c] for c in phones), 10, 0]
        if len(ids) > 510:
            raise ValueError("Voice input too long")
        wave, durations = self.net.run(None, {"input_ids":np.array([ids], "int64"),
            "style":self.styles[target][len(ids)-1][None].astype("f"), "speed":np.ones(1, "f")})
        wave = wave.reshape(-1)
        durations = durations.reshape(-1)
        if len(durations) != len(ids) or durations.sum() <= 0:
            raise ValueError("Invalid duration output")
        frame = round(len(wave)/durations.sum())
        tail = max(0, int(durations[-1])-1)*frame
        if tail and tail + frame < len(wave):
            wave = wave[:-tail]
        fade = min(len(wave)//8, 120)
        if fade:
            wave[:fade] *= np.linspace(0, 1, fade)
            wave[-fade:] *= np.linspace(1, 0, fade)
        return canonical(wave, 24000)


def serve(pipe, kind, bindings):
    def offline(event, args):
        if event in ("socket.connect", "socket.getaddrinfo"):
            raise PermissionError("Offline synthesis")
    sys.addaudithook(offline)
    sys.path.insert(0, str(Path("private/neural/runtime").resolve()))
    engine = (Urdu if kind == "urdu" else Kitten)(assets(kind), bindings)
    pipe.send_bytes(b"ready")
    while True:
        try:
            target, text = pipe.recv()
        except EOFError:
            return
        try:
            pcm = engine.render(target, text)
        except (ValueError, KeyError):
            pcm = b""
        pipe.send_bytes(pcm)


class Worker:
    def __init__(self, kind, bindings):
        self.kind, self.bindings = kind, bindings
        self.process = None
        self.labels = {lang: ("QnVoice · Urdu Matcha (ur)" if kind == "urdu"
                              else f"KittenTTS 2 Mini · {speaker} ({locale})")
                       for lang, (locale, speaker) in bindings.items()}
        self.start(lambda: False)

    def start(self, cancelled):
        ctx = get_context("spawn")
        self.pipe, child = ctx.Pipe()
        self.process = ctx.Process(target=serve, args=(child, self.kind, self.bindings), daemon=True)
        self.process.start()
        child.close()
        try:
            if self.receive(cancelled) != b"ready":
                raise RuntimeError("Voice initialization failed")
        except BaseException:
            self.close()
            raise

    def receive(self, cancelled):
        deadline = time.monotonic() + 10
        while not cancelled() and time.monotonic() < deadline:
            if self.pipe.poll(.025):
                return self.pipe.recv_bytes(22050*90)
        raise TimeoutError("Synthesis interrupted")

    def render(self, target, text, cancelled=lambda: False):
        if target not in self.labels or not 0 < len(text) <= 400 or any(ord(c)<32 for c in text):
            raise ValueError("Unsupported request")
        try:
            if self.process is None:
                self.start(cancelled)
            self.pipe.send((target, text))
            pcm = self.receive(cancelled)
        except (OSError, EOFError, RuntimeError) as exc:
            self.close()
            raise RuntimeError("Neural synthesis interrupted") from exc
        if not pcm or len(pcm)%2:
            raise ValueError("Unsupported speech")
        return pcm

    def close(self):
        if self.process is not None:
            self.pipe.close()
            self.process.kill()
            self.process.join()
            self.process.close()
            self.process = None


class Voices:
    """Exact target dispatch under the existing single-flight microphone lock."""
    def __init__(self, spec, mac=None):
        self.workers, self.routes, self.labels = [], {}, {}
        try:
            if mac:
                self.add(Native(mac))
            kitten = {}
            for pair in spec.split(","):
                lang, value = pair.split("=")
                if (lang, value) == ("ur", "matcha"):
                    self.add(Worker("urdu", {"ur":("ur", "matcha")}))
                else:
                    locale, speaker = value.split("/")
                    if lang in kitten or PACKS.get(locale) != lang or not speaker.isalpha():
                        raise ValueError("Invalid Kitten binding")
                    kitten[lang] = locale, speaker
            if kitten:
                self.add(Worker("kitten", kitten))
        except BaseException:
            self.close()
            raise

    def add(self, worker):
        self.workers.append(worker)
        if self.labels.keys() & worker.labels.keys():
            raise ValueError("Duplicate target")
        self.labels.update(worker.labels)
        self.routes.update(dict.fromkeys(worker.labels, worker))

    def render(self, target, text, cancelled=lambda: False):
        return self.routes[target].render(target, text, cancelled)

    def close(self):
        for worker in self.workers:
            worker.close()


def inventory():
    """List declarations independently of prepared packs and listening results."""
    from .neural_assets import PINS
    result = {}
    try:
        assets("urdu")
        result["ur"] = {"prepared":["matcha"]}
    except ValueError:
        result["ur"] = {"prepared":[]}
    try:
        root = assets("kitten")
    except ValueError:
        return result
    config = json.loads((root/"config.json").read_text())
    for lang, voices in config["voices"].items():
        names = {v["key"]:v["name"] for v in voices}
        filename = config["languages"][lang]["voices"]
        prepared = []
        if filename in PINS["kitten"]["files"]:
            with np.load(root/filename, allow_pickle=False) as pack:
                prepared = [names[k] for k in pack.files if k in names]
        result[lang] = dict(declared=list(names.values()), prepared=prepared)
    return result


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2, ensure_ascii=False))
