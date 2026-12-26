"""One browser, local microphone phrases. No dataset, room, file or external service."""
import base64
from copy import copy
import json
from uuid import uuid4
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore, Event

import numpy as np

from .conversation import generation_loop
from .profiles import translate
from .meaning import Deferred, check
from .whisper import Whisper

RATE = 16000
LIMIT = RATE * 15 * 2


class _IncompletePhrase(Exception):
    pass


class _ForwardDecoder:
    """Request-local lookahead for the installed CTranslate2 Whisper decoder."""
    def __init__(self, native):
        self.native = native

    def generate(self, *args, max_length, **kwargs):
        # This backend returns at most max_length // 2 IDs and strips EOS.
        # Allow one extra ID in this same pass to distinguish a valid phrase
        # exactly at the old limit from a prefix which would keep going.
        results = self.native.generate(*args, max_length=max_length+2, **kwargs)
        if len(results[0].sequences_ids[0]) > max_length // 2:
            raise _IncompletePhrase
        return results


def languages(stack):
    reg = stack.reg
    srcs = reg.codes["asr"] if reg.installed["asr"] else {}
    return {
        "routes": {src: sorted({src} | {dst for dst in reg.codes["mt"] if reg.leg(src, dst)})
                   for src in sorted(srcs)},
        "voices": sorted(stack.voice.profiles),
    }


def interpret(stack, raw, src, dst, speak):
    reg = stack.reg
    if not reg.installed["asr"] or src not in reg.codes["asr"] or (src != dst and not reg.leg(src, dst)):
        raise ValueError("Unsupported languages")
    if not RATE // 5 * 2 <= len(raw) <= LIMIT or len(raw) % 2:
        raise ValueError("Invalid microphone segment")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(x)) < .003:
        return {"error": "No speech detected. Move closer to the microphone."}
    # Preserve headroom and boost low-level phrases without amplifying silence.
    x *= min(8., .9 / float(np.max(np.abs(x))))
    model = stack.models[stack.default]
    if isinstance(model, Whisper):
        model = copy(model)
        model.model = _ForwardDecoder(model.model)
    try:
        text, _ = model(x, reg.codes["asr"][src])
    except _IncompletePhrase:
        text = ""
    text = text.strip()
    if not text or "\ufffd" in text or generation_loop(text):
        return {"error": "I couldn't hear that clearly. Please repeat the phrase."}
    target = text if src == dst else translate(stack.mt, text, src, dst, retry=True)["text"]
    if not target or generation_loop(target):
        return {"source": text, "error": "Translation failed. Try a shorter phrase."}
    response = dict(id=uuid4().hex, src=src, dst=dst, source=text, target=target, speak=speak)
    if speak and dst in stack.voice.profiles:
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

        def do_POST(self):
            checking = self.path == "/check"
            mime = "application/json" if checking else "application/octet-stream"
            if (self.headers.get("Host") != host or self.headers.get("Origin") != "http://" + host
                    or self.path not in ("/phrase", "/check") or self.headers.get("Content-Type") != mime
                    or "Transfer-Encoding" in self.headers
                    or (not checking and self.headers.get("X-Speak") not in ("0", "1"))):
                return self.reply(403, {})
            slot = checks if checking else live
            if not slot.acquire(blocking=False):
                return self.reply(429, {"error": "Translator is busy. Try again in a moment."})
            if not checking:
                translating.set()
            try:
                size = int(self.headers.get("Content-Length", "0"))
                # Up to 45 seconds of base64 PCM16 plus phrase metadata.
                if not 0 < size <= (3_000_000 if checking else LIMIT):
                    raise ValueError
                data = self.rfile.read(size)
                if len(data) != size:
                    raise ValueError
                if checking:
                    answer = check(stack, json.loads(data), translating.is_set)
                else:
                    answer = interpret(stack, data, self.headers.get("X-Source"),
                                       self.headers.get("X-Target"), self.headers["X-Speak"] == "1")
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
