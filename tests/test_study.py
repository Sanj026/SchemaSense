from app.model_study import CASES, check, study


def test_study_without_network():
    answers = {q: ref for _, q, ref in CASES}

    def oracle(model, question):
        return {"choices": [{"message": {"content": answers[question]}}]}

    assert study("fixture", oracle)["test_accuracy"] == 1
    assert not check("SELECT MAX(amount) FROM orders", CASES[0][2])
    assert not check("SELECT 1 UNION ALL SELECT 2", "SELECT 1")
