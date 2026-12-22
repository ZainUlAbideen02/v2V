"""Offline phrase synthesis. eSpeak's process-global voice is serialized."""
import ctypes as c
from hashlib import sha256
from pathlib import Path
from queue import Queue, Full, Empty
from threading import Lock, Thread, Event
from typing import Iterator
import math
import time
import unicodedata

from .languages import voices
from .live import Session
from .measure import millis

DATA = "d98b4e31c7b4d71b05fc0337da2d09078e4eab967ab8746619b72ae38064c49b"
LIB = "bb635eee1ee9c456f4a5cf06fb6cb352ecdd4d61e1951743b423ef22bb57f470"
RATE = 22050
_OWNER = Lock()
_Callback = c.CFUNCTYPE(c.c_int, c.POINTER(c.c_short), c.c_int, c.c_void_p)


class _Profile(c.Structure):
    _fields_ = [("name",c.c_char_p), ("languages",c.c_char_p), ("identifier",c.c_char_p)]


def assets() -> tuple[Path, Path]:
    """Verify the measured ARM64 wheel contents before loading native code."""
    import espeakng_loader as loader
    root, lib = Path(loader.get_data_path()), Path(loader.get_library_path())
    digest = sha256()
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError("unexpected data link")
        if p.is_file():
            digest.update(p.relative_to(root).as_posix().encode()+b"\0"+p.read_bytes()+b"\0")
    if (lib.is_symlink() or root.is_symlink() or digest.hexdigest()!=DATA
            or sha256(lib.read_bytes()).hexdigest()!=LIB):
        raise ValueError("unverified voice assets")
    return root, lib


class Engine:
    """One owner, one worker at a time. No native playback or markup."""
    rate = RATE

    def __init__(self):
        root, lib = assets()
        self.profiles = voices()
        self.lock = Lock()
        self.closing = Event()
        self.closed = False
        if not _OWNER.acquire(False):
            raise RuntimeError("synthesizer already in use")
        try:
            self.lib = c.CDLL(str(lib))
            self.lib.espeak_Info.restype = c.c_char_p
            self.lib.espeak_GetCurrentVoice.restype = c.POINTER(_Profile)
            self.lib.espeak_SetSynthCallback.argtypes = [_Callback]
            self.lib.espeak_SetSynthCallback.restype = None
            self.lib.espeak_Synth.argtypes = [c.c_char_p,c.c_size_t,c.c_uint,c.c_int,
                                             c.c_uint,c.c_uint,c.c_void_p,c.c_void_p]
            # AUDIO_OUTPUT_SYNCHRONOUS, 40 ms callbacks, DONT_EXIT.
            if self.lib.espeak_Initialize(2,40,bytes(root.parent),0x8000)!=RATE:
                raise RuntimeError("unexpected synthesis rate")
            if self.lib.espeak_Info(None)!=b"1.52.0":
                raise RuntimeError("unexpected engine")
        except BaseException:
            _OWNER.release()
            raise

    def select(self, lang: str) -> None:
        profile = self.profiles.get(lang)
        if not profile or self.lib.espeak_SetVoiceByName(profile.encode()):
            raise ValueError("missing exact profile")
        current = self.lib.espeak_GetCurrentVoice()
        if not current or current.contents.identifier.decode().casefold()!=profile.casefold():
            raise ValueError("voice substitution rejected")

    def chunks(self, lang: str, text: str, stop: Event) -> Iterator[tuple[bytes,float,float]]:
        """Yield PCM, native production time and active ms since prior callback."""
        if not text.strip() or len(text)>4096 or any(ord(x)<32 for x in text):
            raise ValueError("unsafe or empty phrase")
        raw = unicodedata.normalize("NFC",text).encode()
        queue = Queue(maxsize=8)
        finished, aborted = Event(), Event()
        errors = []

        def worker():
            try:
                with self.lock:
                    if self.closed or stop.is_set() or aborted.is_set():
                        return
                    self.select(lang)
                    tick = millis()

                    @_Callback
                    def callback(buf, count, _events):
                        nonlocal tick
                        try:
                            if not buf or not count:
                                return 0
                            if count<0 or count>RATE:
                                raise ValueError("bad callback size")
                            now = millis()
                            packet = (c.string_at(buf,count*2),now,now-tick)
                            while not (stop.is_set() or aborted.is_set() or self.closing.is_set()):
                                try:
                                    queue.put(packet,timeout=.01)
                                    tick = millis()
                                    return 0
                                except Full:
                                    continue
                            return 1
                        except BaseException as exc:
                            errors.append(exc)
                            return 1

                    self.lib.espeak_SetSynthCallback(callback)
                    # UTF-8 with end pause, no SSML or phoneme escape interpretation.
                    if self.lib.espeak_Synth(raw,len(raw)+1,0,1,0,0x1001,None,None):
                        raise RuntimeError("synthesis failed")
            except BaseException as exc:
                errors.append(exc)
            finally:
                finished.set()

        thread = Thread(target=worker,daemon=True)
        thread.start()
        try:
            deadline = millis()+30000
            while not (stop.is_set() or self.closing.is_set()):
                if finished.is_set() and queue.empty():
                    break
                try:
                    yield queue.get(timeout=.01)
                    deadline = millis()+30000
                except Empty:
                    if finished.is_set() and queue.empty():
                        break
                    if millis()>=deadline:
                        raise TimeoutError("no PCM for 30 seconds")
                    if not thread.is_alive() and not finished.is_set():
                        raise RuntimeError("lost worker")
            if errors:
                raise RuntimeError("synthesis worker failed") from errors[0]
        finally:
            aborted.set()
            thread.join(timeout=5)
            if thread.is_alive():
                raise TimeoutError("synthesis worker did not stop")

    def close(self) -> None:
        self.closing.set()
        with self.lock:
            if not self.closed:
                self.closed = True
                self.lib.espeak_Terminate()
                _OWNER.release()


class Speech(Session):
    """Single ordered producer. Cancel from another thread via the stop flag."""
    def __init__(self, engine: Engine, stream: str, lang: str, mode="small"):
        if lang not in engine.profiles or mode not in ("small","grouped"):
            raise ValueError("unsupported voice or policy")
        self.engine, self.mode = engine, mode
        super().__init__(stream,lang,"espeak-1.52/"+mode,1000)

    def start(self):
        super().start()
        self.stop = Event()
        self.pending = []
        self.seen = set()
        self.offset = self.index = self.last_seq = self.last_end = 0
        self.last_ms = 0
        self.input_id = f"{self.stream}/{self.generation}"

    def push(self, e: dict) -> Iterator[tuple[dict,bytes]]:
        """Only complete approved spans are eligible. Preserve repeated text."""
        if (self.done or e["kind"]!="commit" or e["version"]!=1 or e["stream"]!=self.stream
                or e["lang"]!=self.lang or not e["span"] or e["span"] in self.seen
                or type(e["seq"]) is not int or type(e["source_end"]) is not int
                or not isinstance(e["span"],str) or len(e["span"])>512
                or e["seq"]<=self.last_seq or e["rate"]!=self.rate or not e["utterance"]
                or self.input_id!=e["utterance"] or e["source_end"]<self.last_end
                or not math.isfinite(e["ms"]) or e["ms"]<self.last_ms or not e["text"].strip()
                or len(e["text"])>4096 or len(self.seen)>=256):
            raise ValueError("invalid committed span")
        stop = self.stop
        if self.pending and (self.elapsed()>=self.deadline or e["ms"]-self.last_ms>=250 or
                             len(e["text"])+len(self.pending[0]["text"])+1>4096):
            yield from self._generate()
        if self.done or stop.is_set():
            return
        self.last_seq = e["seq"]
        self.last_end, self.last_ms = e["source_end"], e["ms"]
        self.seen.add(e["span"])
        self.pending.append(e.copy())
        self.deadline = self.elapsed()+250
        if self.mode=="small" or len(self.pending)==2:
            yield from self._generate()

    def tick(self) -> Iterator[tuple[dict,bytes]]:
        """Call on the 250 ms timer even if no further text arrives."""
        if self.pending and self.elapsed()>=self.deadline:
            yield from self._generate()

    def _generate(self):
        entries, self.pending = self.pending, []
        ids = [e["span"] for e in entries]
        stop = self.stop
        first = self.offset
        try:
            for pcm, produced, active in self.engine.chunks(
                    self.lang," ".join(e["text"].strip() for e in entries),stop):
                if stop.is_set() or self.stop is not stop:
                    return
                if (self.engine.rate!=RATE or not pcm or len(pcm)%2
                        or self.offset+len(pcm)//2>RATE*240):
                    raise ValueError("invalid or excessive PCM")
                event = self.emit("audio",entries[-1]["source_end"],span=ids[0])
                event.update(spans=ids, index=self.index, offset=self.offset, frames=len(pcm)//2,
                             hz=self.engine.rate, channels=1, format="s16le", active_ms=active,
                             produced_ms=produced-self.origin/1e6)
                self.index += 1
                self.offset += event["frames"]
                yield event,pcm
            if not stop.is_set() and self.offset==first:
                raise ValueError("no PCM")
        except Exception:
            if not stop.is_set():
                yield self.emit("failure",self.end,reason="backend_or_pcm"),b""

    def flush(self) -> Iterator[tuple[dict,bytes]]:
        stop = self.stop
        if not self.done and self.pending:
            yield from self._generate()
        if not self.done and not stop.is_set():
            yield self.emit("finish",self.end),b""

    def cancel(self):
        self.stop.set()
        self.pending.clear()
        return super().cancel()


class Sink:
    """Silent audio clock. A bounded FIFO is represented by sample counts."""
    def __init__(self, generation: str, paced: bool, capacity_ms=500, startup_ms=80):
        if not 0 < startup_ms <= capacity_ms:
            raise ValueError("invalid buffering")
        self.generation, self.paced = generation,paced
        self.capacity, self.startup = capacity_ms*RATE//1000,startup_ms*RATE//1000
        self.pending = self.consumed = self.discarded = self.high = 0
        self.intentional = 0.
        self.tail = self.wait = self.longest = self.underflow = self.clock = 0.
        self.playable = None
        self.closed = False

    def advance(self, now: float):
        self.clock = max(self.clock,now)
        if self.playable is not None:
            remain = max(0,math.ceil((self.tail-self.clock)*RATE/1000-1e-7))
            taken = max(0,self.pending-remain)
            self.pending -= taken
            self.consumed += taken

    def enqueue(self, event: dict, now: float, stop: Event, scheduled=0.):
        n = event["frames"]
        if (self.closed or event["utterance"]!=self.generation or event["hz"]!=RATE
                or event["offset"]!=self.pending+self.consumed or not 0<n<=self.capacity):
            raise ValueError("stale or invalid audio")
        self.advance(now)
        if self.pending+n>self.capacity:
            if self.playable is None:
                raise ValueError("startup exceeds usable capacity")
            delay = (self.pending+n-self.capacity)*1000/RATE
            self.wait += delay
            if self.paced:
                before = millis()
                if stop.wait(delay/1000):
                    return
                delay = millis()-before
            self.advance(self.clock+delay)
        if self.closed or stop.is_set():
            return
        self.pending += n
        self.high = max(self.high,self.pending)
        if self.playable is None:
            if self.pending>=self.startup:
                self.playable = self.clock
                self.tail = self.clock+self.pending*1000/RATE
        else:
            gap = max(0,self.clock-self.tail)
            pause = min(gap,max(0,scheduled-self.tail))
            self.intentional += pause
            gap -= pause
            self.underflow += gap
            self.longest = max(self.longest,gap)
            self.tail = max(self.tail,self.clock)+n*1000/RATE
        event.update(enqueued_ms=self.clock, playout_ms=self.tail-n*1000/RATE
                     if self.playable is not None else None)

    def drain(self, now: float):
        if self.closed:
            return
        self.advance(now)
        if self.playable is None and self.pending:
            self.playable = self.clock
            self.tail = self.clock+self.pending*1000/RATE
        if self.paced:
            time.sleep(max(0,self.tail-self.clock)/1000)
        self.advance(self.tail)
        self.closed = True

    def cancel(self, now: float):
        self.advance(now)
        self.discarded += self.pending
        self.pending = 0
        self.closed = True
