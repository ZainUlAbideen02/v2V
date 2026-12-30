from training.prepare_quality_benchmark import prepare
from training.speech_collection_manifest import plan
from training.validate_quality_benchmark import validate
from training.select_translation_engine import select


def test_benchmark_has_even_directional_slots():
    payload = prepare(1000)
    assert len(payload["records"]) == 1000
    assert sum(r["direction"] == "en:ur" for r in payload["records"]) == 500
    assert sum(r["direction"] == "ur:en" for r in payload["records"]) == 500


def test_empty_slots_cannot_promote():
    assert validate(prepare(1000))["promotion_ready"] is False


def test_speech_plan_is_consent_first():
    payload = plan()
    assert payload["consent_required"] is True
    assert payload["recording_local_only"] is True
    assert len(payload["categories"]) == 7


def test_model_gate_refuses_small_or_flagged_results():
    result = {"by_direction": {"en:ur": {"chrf2": 50, "meaning_flags": 0, "conflicts": 0},
                               "ur:en": {"chrf2": 50, "meaning_flags": 0, "conflicts": 0}}}
    assert select({"m2m100": result}, 20)["promoted"] is False
    assert select({"m2m100": result}, 1000)["selected"] == "m2m100"
