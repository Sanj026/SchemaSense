from app.model_study import CASES, ask_provider, check, study
import pytest


def test_study_without_network():
    answers = {q: ref for _, q, ref in CASES}

    def oracle(model, question):
        return {"choices": [{"message": {"content": answers[question]}}]}

    assert study("fixture", oracle)["test_accuracy"] == 1
    assert not check("SELECT MAX(amount) FROM orders", CASES[0][2])
    assert not check("SELECT 1 UNION ALL SELECT 2", "SELECT 1")


def test_paid_model_rejected_before_network():
    with pytest.raises(ValueError):
        ask_provider("anthropic/claude-3-haiku", "Count orders")
