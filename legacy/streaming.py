"""Deterministic streaming primitives. No model or microphone access."""


class PrefixGate:
    """Use one instance per utterance. The caller supplies semantic safety."""

    def __init__(self):
        self.previous = ()
        self.spoken = ()
        self.finished = False

    def update(self, tokens, safe_count, *, final=False):
        if self.finished:
            raise RuntimeError("Start a new gate for the next utterance")
        current = tuple(tokens)
        if type(safe_count) is not int or not 0 <= safe_count <= len(current):
            raise ValueError("Invalid safety boundary")
        start = len(self.spoken)
        if current[:start] != self.spoken:
            return "CONFLICT", ()
        end = start
        if final:
            # Final means the caller has approved all remaining tokens.
            end = len(current)
        else:
            while end < min(safe_count, len(self.previous)):
                if current[end] != self.previous[end]:
                    break
                end += 1
        emitted = current[start:end]
        revised = current[:len(self.previous)] != self.previous
        self.previous = current
        self.spoken = current[:end]
        self.finished = final
        if final:
            return "FINISH", emitted
        if emitted:
            return "COMMIT", emitted
        return ("REVISE" if revised else "WAIT"), ()


class PCMFrames:
    """20 ms frames at 16 kHz, mono, signed 16-bit PCM."""

    width = 640

    def __init__(self):
        self.pending = b""

    def feed(self, chunk):
        data = self.pending + bytes(chunk)
        stop = len(data) - len(data) % self.width
        self.pending = data[stop:]
        return [data[i:i + self.width] for i in range(0, stop, self.width)]
