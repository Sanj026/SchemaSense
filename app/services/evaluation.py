"""Run deterministic execution comparisons on the synthetic demo database."""
from dataclasses import dataclass
from time import perf_counter

from sqlalchemy.exc import SQLAlchemyError

from app.services.demo_database import demo_engine
from app.services.sql_policy import execute_read_query


@dataclass(frozen=True)
class Case:
    question: str
    reference_sql: str
    candidate_sql: str


def evaluate(cases, engine=None):
    """Compare ordered result rows. Cases must specify deterministic ordering."""
    engine = engine or demo_engine()
    results = []
    for case in cases:
        start = perf_counter()
        try:
            expected = execute_read_query(engine, case.reference_sql)
            actual = execute_read_query(engine, case.candidate_sql)
            correct = expected == actual
            error = None
        except (ValueError, SQLAlchemyError) as exc:
            correct = False
            error = type(exc).__name__
        results.append({
            "question": case.question,
            "correct": correct,
            "error": error,
            "elapsed_ms": (perf_counter() - start) * 1000,
        })
    return {
        "count": len(results),
        "accuracy": sum(r["correct"] for r in results) / len(results) if results else None,
        "cases": results,
    }


if __name__ == "__main__":
    import json

    examples = [
        Case("Count artists", "SELECT COUNT(*) AS n FROM artists", "SELECT COUNT(*) AS n FROM artists"),
        Case("Average track duration", "SELECT AVG(milliseconds) AS n FROM tracks",
             "SELECT MAX(milliseconds) AS n FROM tracks"),
    ]
    print(json.dumps(evaluate(examples), indent=2))
