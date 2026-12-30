"""One browser, local microphone phrases. No dataset, room, file or external service."""
import base64
import json
import select
import socket
from uuid import uuid4
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore, Event

import numpy as np
import regex

from .conversation import generation_loop
from .profiles import translate
from .meaning import Deferred, check, cues
from .complete import decode
from .fidelity import NEGATIONS, check_instruction, conflict
from .quality_pipeline import Candidate, QualityPipeline

RATE = 16000
LIMIT = RATE * 15 * 2


def languages(stack):
    reg = stack.reg
    srcs = reg.codes["asr"] if reg.installed["asr"] else {}
    native = getattr(stack, "native", None)
    labels = native.labels if native else {}
    return {
        "voiceLabels": labels,
        "madladRoutes": sorted(stack.madlad.routes) if hasattr(stack, "madlad") else [],
        "routes": {src: sorted({src} | {dst for dst in reg.codes["mt"] if reg.leg(src, dst)})
                   for src in sorted(srcs)},
        "voices": sorted(set(stack.voice.profiles) | set(labels)),
    }


def recover_clauses(mt, text, src, dst, cancelled):
    """Retry a rejected loop only for short, fully punctuated name corrections."""
    end = r"[.!?؟۔。！？]"
    if (src not in NEGATIONS or dst not in NEGATIONS
            or not regex.search(end + r"$", text) or not regex.search(end + r"\s+", text)
            or cues(text, src)["numbers"]):
        return ""
    parts = regex.split(r"(?<=[.!?؟۔。！？,،;；])\s+", text)
    if len(parts) > 4:
        return ""
    # Require distinct, directly checkable spellings in separate clauses.
    word = regex.compile(r"\p{L}[\p{L}\p{M}]*")
    words = [word.findall(part) for part in parts]
    if not all(words):
        return ""
    anchors = [[w for w in row[1:] if len(w) > 1 and w.istitle()] for row in words]
    known = {w for group in anchors for w in group}
    if sum(map(bool, anchors)) < 2 or len(known) < 2:
        return ""
    outputs = []
    for part, names in zip(parts, anchors):
        if cancelled():
            return ""
        out = translate(mt, part, src, dst, retry=False)["text"]
        tokens = word.findall(out)
        target = cues(out, dst)
        if (not tokens or generation_loop(out) or [w for w in tokens if w in known] != names
                or (names and len(tokens) == len(names)) or target["numbers"]
                or conflict(part, out, src, dst)):
            return ""
        outputs.append(out)
    result = " ".join(outputs)
    return "" if generation_loop(result) else result


def translate_text(stack, text, src, dst):
    """Run real local engines and return the selected candidate plus provenance."""
    if src == dst:
        return text, "same-language", ""
    quality = getattr(stack, "quality_pipeline", None)
    madlad = getattr(stack, "madlad", None)
    # Preserve the historical opt-in MADLAD path unless the quality pipeline is
    # explicitly enabled; the bakeoff path is the only one that runs both engines.
    if quality is None and madlad is not None and (src, dst) in madlad.routes:
        try:
            return madlad(text, src, dst), "madlad", ""
        except (ValueError, RuntimeError, TimeoutError, BufferError):
            return "", "madlad", "translation_failed"
    candidates = []
    try:
        candidates.append(Candidate("m2m100", translate(stack.mt, text, src, dst, retry=True)["text"], .5))
    except (ValueError, RuntimeError, TimeoutError, BufferError):
        pass
    if madlad is not None and (src, dst) in madlad.routes:
        try:
            candidates.append(Candidate("madlad", madlad(text, src, dst), .5))
        except (ValueError, RuntimeError, TimeoutError, BufferError):
            pass
    if not candidates:
        return "", "", "translation_failed"
    if quality is not None:
        decision = quality.translate(text, src, dst, candidates)
        if not decision.safe:
            return decision.text, decision.engine, decision.reasons[0] if decision.reasons else "review"
        return decision.text, decision.engine, ""
    chosen = candidates[-1] if candidates[-1].engine == "madlad" else candidates[0]
    return chosen.text, chosen.engine, ""


def interpret(stack, raw, src, dst, speak, cancelled=lambda: False):
    reg = stack.reg
    if not reg.supports_phrase(src, dst):
        raise ValueError("Unsupported languages")
    if not RATE // 5 * 2 <= len(raw) <= LIMIT or len(raw) % 2:
        raise ValueError("Invalid microphone segment")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(x)) < .003:
        return {"error": "No speech detected. Move closer to the microphone."}
    # Preserve headroom and boost low-level phrases without amplifying silence.
    x *= min(8., .9 / float(np.max(np.abs(x))))
    turbo_selected = src in getattr(stack, "turbo_for", ())
    urdu_selected = src == "ur" and hasattr(stack, "urdu_model") and not turbo_selected
    model = (stack.turbo if turbo_selected else stack.urdu_model if urdu_selected
             else stack.models[stack.default])
    recognizer = "turbo" if turbo_selected else "urdu-finetuned" if urdu_selected else stack.default
    text, _ = decode(model, x, reg.codes["asr"][src])
    # Turbo intentionally returns an empty transcript for low-confidence
    # completions. Try the opt-in fine-tuned Urdu model first, then Small.
    if not text and turbo_selected and src == "ur":
        fallbacks = (("urdu-finetuned-fallback", getattr(stack, "urdu_model", None)),
                     ("small-fallback", stack.models.get("small")))
        for label, fallback in fallbacks:
            if fallback is None:
                continue
            text, _ = decode(fallback, x, reg.codes["asr"][src])
            if text:
                recognizer = label
                break
    if not text or generation_loop(text):
        return {"error": "I couldn't hear that clearly. Please repeat the phrase."}
    target, translator, pipeline_reason = translate_text(stack, text, src, dst)
    selected = translator == "madlad"
    if generation_loop(target):
        target = recover_clauses(stack.mt, text, src, dst, cancelled)
    if not target or generation_loop(target):
        return {"source": text, "error": "Translation failed. Try a shorter phrase."}
    quality = getattr(stack, "quality_pipeline", None)
    if quality is not None:
        decision = quality.translate(text, src, dst, [Candidate(
            "madlad" if selected else "m2m100", target, 0.5)])
        target = decision.text
        if not decision.safe and decision.reasons:
            return {"source": text, "target": target,
                    "warning": "Please check the translation before using speech.",
                    "withheld": decision.reasons[0], "speak": speak}
    reason = pipeline_reason or conflict(text, target, src, dst)
    if not reason and src != dst:
        target, reason = check_instruction(stack, text, target, src, dst, cancelled,
                                           allow_alternatives=not selected)
    response = dict(id=uuid4().hex, src=src, dst=dst, source=text, target=target,
                    speak=speak, recognizer=recognizer)
    if src != dst:
        response["translator"] = translator
    native = getattr(stack, "native", None)
    if reason:
        response["warning"] = f"Please check the {reason}. Translation may be inaccurate."
        if speak:
            response["warning"] += " Audio withheld."
        response["withheld"] = reason
        return response
    if speak and native and dst in native.labels:
        try:
            pcm = native.render(dst, target, cancelled)
            response.update(pcm=base64.b64encode(pcm).decode("ascii"), rate=22050,
                            voice=native.labels[dst])
        except (RuntimeError, ValueError):
            response["warning"] = "Selected voice unavailable. Showing text only."
    elif speak and dst in stack.voice.profiles:
        try:
            pcm = bytearray()
            for packet, _, _ in stack.voice.chunks(dst, target, Event()):
                pcm.extend(packet)
                if len(pcm) > stack.voice.rate * 2 * 45:
                    raise ValueError("Voice too long")
            if not pcm:
                raise ValueError("No audio")
            response.update(pcm=base64.b64encode(pcm).decode("ascii"), rate=stack.voice.rate)
        except (ValueError, RuntimeError, TimeoutError, BufferError):
            response["warning"] = "Voice unavailable. Showing text only."
    return response


def build(stack, port=0):
    web = Path(__file__).with_name("web")
    assets = {url: ((web/name).read_bytes(), mime) for url, name, mime in [
        ("/", "mic.html", "text/html; charset=utf-8"),
        ("/mic.js", "mic.js", "text/javascript"),
        ("/frames.js", "frames.js", "text/javascript"),
        ("/mic.css", "mic.css", "text/css")]}
    assets["/languages"] = json.dumps(languages(stack)).encode(), "application/json"
    live = BoundedSemaphore(1)
    checks = BoundedSemaphore(1)
    translating = Event()

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(8)

        def log_message(self, *args):
            pass

        def reply(self, status, body, mime="application/json"):
            if isinstance(body, dict):
                body = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-DNS-Prefetch-Control", "off")
            self.send_header("Permissions-Policy", "microphone=(self), camera=()")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

        def handle(self):
            try:
                super().handle()
            except (ConnectionError, TimeoutError):
                pass  # Stop or navigation can close a pending request.

        def do_GET(self):
            if self.headers.get("Host") != host or self.path not in assets:
                return self.reply(404, {})
            self.reply(200, *assets[self.path])

        def disconnected(self):
            return bool(select.select([self.connection], [], [], 0)[0]
                        and not self.connection.recv(1, socket.MSG_PEEK))

        def do_POST(self):
            checking = self.path == "/check"
            text_request = self.path == "/text"
            mime = "application/json" if checking or text_request else "application/octet-stream"
            if (self.headers.get("Host") != host or self.headers.get("Origin") != "http://" + host
                    or self.path not in ("/phrase", "/check", "/text") or self.headers.get("Content-Type") != mime
                    or "Transfer-Encoding" in self.headers
                    or (not checking and not text_request and self.headers.get("X-Speak") not in ("0", "1"))):
                return self.reply(403, {})
            slot = checks if checking else live
            if not slot.acquire(blocking=False):
                return self.reply(429, {"error": "Translator is busy. Try again in a moment."})
            if not checking:
                translating.set()
            try:
                size = int(self.headers.get("Content-Length", "0"))
                # Up to 45 seconds of base64 PCM16 plus phrase metadata.
                if not 0 < size <= (3_000_000 if checking or text_request else LIMIT):
                    raise ValueError
                data = self.rfile.read(size)
                if len(data) != size:
                    raise ValueError
                if text_request:
                    item = json.loads(data)
                    src, dst, text = item.get("src"), item.get("dst"), item.get("source")
                    if (not all(isinstance(x, str) and x.strip() for x in (src, dst, text))
                            or len(text) > 4096 or not stack.reg.supports_phrase(src, dst)):
                        raise ValueError
                    target, translator, reason = translate_text(stack, text.strip(), src, dst)
                    answer = {"id": uuid4().hex, "src": src, "dst": dst, "source": text.strip(),
                              "target": target, "translator": translator}
                    issue = reason or conflict(text, target, src, dst)
                    if issue:
                        answer["warning"] = "Please check this translation before using it."
                        answer["withheld"] = issue
                elif checking:
                    answer = check(stack, json.loads(data), translating.is_set)
                else:
                    answer = interpret(stack, data, self.headers.get("X-Source"),
                                       self.headers.get("X-Target"), self.headers["X-Speak"] == "1",
                                       self.disconnected)
            except Deferred:
                return self.reply(429, {"error": "Translation in progress. Check again shortly."})
            except (ValueError, TimeoutError, RecursionError):
                return self.reply(400, {"error": "Invalid audio or language. Please try again."})
            except Exception:
                return self.reply(500, {"error": "Local translation failed. Please try again."})
            finally:
                if not checking:
                    translating.clear()
                slot.release()
            self.reply(200, answer)

    class Local(ThreadingHTTPServer):
        daemon_threads = False

    server = Local(("127.0.0.1", port), Handler)
    host = f"127.0.0.1:{server.server_port}"
    return server
