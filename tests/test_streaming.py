import unittest

from legacy.streaming import PCMFrames, PrefixGate


class StreamingTests(unittest.TestCase):
    def test_agreement_and_conflict(self):
        gate = PrefixGate()
        words = ("میں", "نہیں", "جاؤں")
        self.assertEqual(gate.update(words, 2), ("WAIT", ()))
        self.assertEqual(gate.update(words, 2), ("COMMIT", words[:2]))
        self.assertEqual(gate.update(words, 1), ("WAIT", ()))
        self.assertEqual(gate.update(words[:1], 1), ("CONFLICT", ()))
        self.assertEqual(gate.update(words, 3, final=True), ("FINISH", words[2:]))
        with self.assertRaises(RuntimeError):
            gate.update(words, 3)

    def test_revision(self):
        gate = PrefixGate()
        gate.update(("行く",), 0)
        self.assertEqual(gate.update(("行かない",), 0), ("REVISE", ()))
        self.assertEqual(gate.update(("行かない",), 1), ("COMMIT", ("行かない",)))

    def test_invalid_boundary(self):
        for value in (-1, 2, True, 0.5):
            with self.assertRaises(ValueError):
                PrefixGate().update(("one",), value)

    def test_pcm(self):
        for size in (0, 1, 639, 640, 641, 1279, 1280, 1281, 32000):
            raw = bytes(i % 251 for i in range(size))
            for stride in (1, 3, 79, 639, 640, 641, 1280, 4096):
                stream = PCMFrames()
                frames = []
                for i in range(0, size, stride):
                    frames.extend(stream.feed(raw[i:i + stride]))
                self.assertTrue(all(len(frame) == 640 for frame in frames))
                self.assertEqual(len(frames), size // 640)
                self.assertEqual(b"".join(frames) + stream.pending, raw)
