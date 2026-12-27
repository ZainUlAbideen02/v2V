"""Replay one utterance with scripted target hypotheses and audio timestamps."""
from .streaming import PCMFrames, PrefixGate


def replay(chunks, hypotheses):
    """Yield (audio_ms, action, new_tokens). One tick per complete PCM frame."""
    frames, gate = PCMFrames(), PrefixGate()
    tick = 0
    for chunk in chunks:
        for _ in frames.feed(chunk):
            tick += 20
            if tick not in hypotheses:
                continue
            text, safe_count, final = hypotheses[tick]
            action, tokens = gate.update(text.split(), safe_count, final=final)
            yield tick, action, tokens
            if action in ("CONFLICT", "FINISH"):
                return
    raise ValueError("Audio ended before the final hypothesis")


def demo():
    # Source: مجھے پچاس روپے بھیجیں۔
    updates = {
        200: ("Send me", 0, False),
        400: ("Send me 15", 2, False),
        600: ("Send me 50", 2, False),
        800: ("Send me 50 rupees", 4, True),
    }
    silence = bytes(40 * PCMFrames.width)
    chunks = (silence[i:i+937] for i in range(0, len(silence), 937))
    yield from replay(chunks, updates)


if __name__ == "__main__":
    print("Scripted replay | audio position | action | released text")
    for ms, action, tokens in demo():
        print(f"{ms:4} ms  {action:8}  {' '.join(tokens)}")
