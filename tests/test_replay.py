import unittest

from legacy.replay import demo, replay


class ReplayTests(unittest.TestCase):
    def test_number_correction(self):
        self.assertEqual(list(demo()), [
            (200, "WAIT", ()),
            (400, "COMMIT", ("Send", "me")),
            (600, "REVISE", ()),
            (800, "FINISH", ("50", "rupees")),
        ])

    def test_conflict_stops_release(self):
        updates = {20: ("go", 1, False), 40: ("go", 1, False),
                   60: ("stop", 1, False), 80: ("stop", 1, True)}
        result = list(replay([bytes(2560)], updates))
        self.assertEqual(result[-1], (60, "CONFLICT", ()))
        self.assertEqual(len(result), 3)

    def test_incomplete_frame_cannot_trigger_final(self):
        with self.assertRaises(ValueError):
            list(replay([bytes(639)], {20: ("done", 1, True)}))
