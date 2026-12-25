from app.services.evaluation import Case, evaluate


def test_execution_accuracy():
    report = evaluate([
        Case("Count", "SELECT COUNT(*) AS n FROM artists", "SELECT COUNT(*) AS n FROM artists"),
        Case("Average", "SELECT AVG(milliseconds) AS n FROM tracks", "SELECT MAX(milliseconds) AS n FROM tracks"),
        Case("Invalid", "SELECT 1", "DELETE FROM tracks"),
    ])
    assert report["accuracy"] == 1 / 3
    assert report["cases"][2]["error"] == "ValueError"


def test_empty_evaluation():
    assert evaluate([])["accuracy"] is None
