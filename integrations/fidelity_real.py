"""Run explicitly on the local model cache. No physical audio or transcript logs."""
from contextlib import closing

from integrations.meaning_study import ROUTES, pcm, synth
from v2v.fidelity import check_instruction, conflict
from v2v.microphone import interpret
from v2v.profiles import Profiles, translate
from v2v.turbo import Turbo


def test_direct_model_preserves_purchase_or_holds_audio():
    with closing(Profiles()) as stack:
        src, dst, text = ROUTES[2]
        target, reason = check_instruction(stack, text, "Ne pas manger 5 kilos de riz.",
                                           src, dst, lambda: False)
        assert reason == "instruction" or "achet" in target.casefold()
        text = text.replace("cinco", "5")
        first = translate(stack.mt, text, src, dst, True)["text"]
        target, reason = check_instruction(stack, text, first, src, dst, lambda: False)
        assert not reason and "achet" in target.casefold() and not conflict(text, target, src, dst)


def test_turbo_generated_speech_withheld_or_checked():
    with closing(Profiles("small")) as stack, closing(Turbo()) as turbo:
        stack.turbo = turbo
        stack.turbo_for = {"ur", "en", "es"}
        for index in (1, 6, 2, 0):
            src, dst, text = ROUTES[index]
            result = interpret(stack, pcm(synth(stack, src, text)), src, dst, True)
            if index == 1:
                assert result["withheld"] == "date" and "pcm" not in result
            elif index == 6:
                assert result.get("recognizer") in ("small-fallback", "turbo")
                if result["recognizer"] == "turbo":
                    assert "repeat" in result.get("error", "") and "pcm" not in result
                else:
                    assert result.get("source") and result.get("target")
            elif index == 2:
                assert "achet" in result["target"].casefold() and result["pcm"]
            else:
                assert result["pcm"] and not result.get("warning")
