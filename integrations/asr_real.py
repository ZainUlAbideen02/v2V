"""Opt-in offline integration. Ordinary pytest discovery excludes this file."""
from v2v.live import dev, signal
from v2v.whisper import Whisper


def test_whisper():
    backend = Whisper()
    try:
        row = next(dev("asr"))
        text, tag = backend(signal(row),row["language"])
        assert text and tag == row["language"]
    finally:
        backend.close()
