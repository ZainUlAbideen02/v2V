"""Explicit Mac-only generated speech regression. No playback or recording."""
from contextlib import closing

import numpy as np
import pytest

from v2v.native import Native


def test_cancel_and_restart():
    with closing(Native("en=en-GB")) as native:
        old = native.process
        with pytest.raises(RuntimeError):
            native.render("en", "Check the train time. " * 15, lambda: True)
        assert old.poll() is not None and native.process is None
        first = native.render("en", "Thank you.")
        new = native.process
        second = native.render("en", "Please confirm the train time for tomorrow morning.")
        assert new is native.process and len(second) > len(first) > 8000
        for raw in (first, second):
            assert 300 < abs(np.frombuffer(raw, "<i2").astype(float)).max() < 32000
