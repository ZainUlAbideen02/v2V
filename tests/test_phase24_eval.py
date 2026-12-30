import json

from training.build_en_ur_eval_manifest import build, tag
from training.evaluate_en_ur_translation import eligible


def test_tags_keep_critical_urdu_cues():
    tags = tag("No, call Sara at 10:30", "نہیں، 10:30 پر سارہ کو فون کریں")
    assert {"numbers_dates_currency", "negation", "names_places"} <= set(tags)


def test_manifest_rows_are_pending_and_not_promotion(tmp_path):
    output = tmp_path / "manifest.json"
    payload = build(output)
    assert output.exists()
    assert payload["status"] == "diagnostic_only_until_human_review"
    assert not eligible(payload)
    assert len(eligible(payload, include_automatic=True)) == len(payload["records"])


def test_human_review_filter():
    manifest = {"records": [{"source": "a", "reference": "ب", "reference_status": "human_reviewed"},
                             {"source": "c", "reference": "د", "reference_status": "pending"}]}
    assert len(eligible(manifest)) == 1
