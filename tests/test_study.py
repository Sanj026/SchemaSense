import pytest

from app.model_study import CASES, ask_local, ask_provider, check, study


def test_study_without_network():
    answers = {q: ref for _, q, ref in CASES}

    def oracle(model, question):
        return {"choices": [{"message": {"content": answers[question]}}]}

    assert study("fixture", oracle)["test_accuracy"] == 1
    assert not check("SELECT MAX(amount) FROM orders", CASES[0][2])
    assert not check("SELECT 1 UNION ALL SELECT 2", "SELECT 1")
    assert not check("SELECT COUNT(DISTINCT customer) FROM orders WHERE paid=0",
                     CASES[-1][2])


def test_paid_model_rejected_before_network():
    with pytest.raises(ValueError):
        ask_provider("anthropic/claude-3-haiku", "Count orders")


def test_local_response_adapter(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": "SELECT COUNT(*) FROM orders"},
                    "prompt_eval_count": 10, "eval_count": 5}

    monkeypatch.setattr("app.model_study.requests.post", lambda *args, **kwargs: Response())
    result = ask_local("qwen2.5-coder:0.5b", "Count orders")
    assert result["usage"] == {"total_tokens": 15, "cost": 0}


def test_fenced_sql_is_evaluated():
    result = study("fixture", lambda model, question: {
        "choices": [{"message": {"content": "```sql\nSELECT COUNT(*) FROM orders\n```"}}]
    })
    count = next(row for row in result["records"] if row["question"] == "Count orders")
    assert count["correct"]
