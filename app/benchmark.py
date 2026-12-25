"""Offline diagnostic. Run with python -m app.benchmark."""
import os
from concurrent.futures import ThreadPoolExecutor
from statistics import median, quantiles
from time import perf_counter

from fastapi.testclient import TestClient

from app.main import app
from app.services.answer import consistent
from app.services.demo_database import demo_engine
from app.services.sql_policy import execute_read_query


def diagnostic():
    results = {"accepted_correct": 0, "accepted_wrong": 0, "rejected_wrong": 0}
    for term, op in [("average", "AVG"), ("maximum", "MAX"), ("minimum", "MIN"), ("total", "SUM")]:
        q = f"{term} track duration"
        for field in ["milliseconds", "unit_price"]:
            for candidate in ["AVG", "MAX", "MIN", "SUM"]:
                sql = f"SELECT {candidate}({field}) FROM tracks"
                execute_read_query(demo_engine(), sql)
                accepted = consistent(q, sql, "sqlite")
                if field == "milliseconds" and candidate == op:
                    assert accepted
                    results["accepted_correct"] += 1
                else:
                    results["accepted_wrong" if accepted else "rejected_wrong"] += 1
    return results


def load():
    os.environ["SCHEMASENSE_OFFLINE"] = "1"
    with TestClient(app) as client:
        if os.getenv("SCHEMASENSE_API_KEY"):
            client.headers["Authorization"] = "Bearer " + os.environ["SCHEMASENSE_API_KEY"]

        def request(_):
            start = perf_counter()
            query = client.post("/generate", json={"question": "Average track duration"}).json()
            data = client.post("/execute", json={"sql": query["sql"]}).json()
            assert data["data"] == [{"milliseconds": 195000}]
            return (perf_counter() - start) * 1000

        with ThreadPoolExecutor(max_workers=8) as pool:
            times = list(pool.map(request, range(200)))
        print("pairs", len(times), "median ms", median(times), "p95 ms", quantiles(times, n=100)[94])


if __name__ == "__main__":
    print(diagnostic())
    load()
