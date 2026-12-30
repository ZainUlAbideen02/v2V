from v2v.quality_pipeline import Candidate, QualityPipeline, normalize_for_voice, select_candidate


def test_normalization_preserves_urdu_and_numbers():
    assert normalize_for_voice("  آج   10:30 ؟  ", "ur") == "آج 10:30؟"


def test_risky_negation_is_not_selected_over_safe_candidate():
    decision = select_candidate("No, I need 3 tickets", "en", "ur", [
        Candidate("fast", "مجھے 3 ٹکٹ چاہییں", 0.99),
        Candidate("safe", "نہیں، مجھے 3 ٹکٹ چاہییں", 0.60),
    ])
    assert decision.engine == "safe"
    assert decision.safe is True


def test_empty_candidates_are_explicitly_unsafe():
    decision = QualityPipeline().translate("hello", "en", "ur", [])
    assert decision.safe is False
    assert "no_candidates" in decision.reasons


def test_glossary_only_rewards_existing_text():
    decision = select_candidate("Call Sara", "en", "ur", [
        Candidate("a", "سارہ کو فون کریں", 0.6),
        Candidate("b", "سارا کو فون کریں", 0.6),
    ], {"Sara": "سارہ"})
    assert decision.engine == "a"


def test_pipeline_is_opt_in_at_product_boundary():
    # The application must be able to keep its historical default while this
    # layer is being evaluated on the frozen benchmark.
    from v2v import product
    assert "--quality-pipeline" in product.main.__code__.co_consts
