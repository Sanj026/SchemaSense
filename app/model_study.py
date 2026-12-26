"""Small synthetic pilot using explicitly free OpenRouter models."""
import argparse
import json
import os
import re
import sqlite3
import time

import requests
from dotenv import load_dotenv

from app.services.answer import consistent

SCHEMA = "orders(id INTEGER, customer TEXT, amount INTEGER, paid INTEGER)"
CASES = [
    ("dev", "Average order amount", "SELECT AVG(amount) FROM orders"),
    ("dev", "Maximum order amount", "SELECT MAX(amount) FROM orders"),
    ("dev", "Count orders", "SELECT COUNT(*) FROM orders"),
    ("dev", "Minimum order amount", "SELECT MIN(amount) FROM orders"),
    ("test", "Total amount of paid orders (paid = 1)", "SELECT SUM(amount) FROM orders WHERE paid=1"),
    ("test", "How many distinct customers placed orders?", "SELECT COUNT(DISTINCT customer) FROM orders"),
    ("test", "Average amount of unpaid orders (paid = 0)", "SELECT AVG(amount) FROM orders WHERE paid=0"),
    ("test", "Count customers with multiple orders", "SELECT COUNT(*) FROM (SELECT customer FROM orders GROUP BY customer HAVING COUNT(*)>1)"),
]


def check(sql, reference):
    scenarios = [
        ((2, 5, 9), ("a", "a", "b"), (0, 0, 1)),
        ((17, 13, 6, 2), ("a", "b", "c", "d"), (1, 0, 1, 0)),
        ((0, 0, 3, 11), ("a", "a", "a", "b"), (0, 1, 1, 1)),
    ]
    for amounts, customers, paid in scenarios:
        db = sqlite3.connect(":memory:")
        try:
            db.execute("CREATE TABLE " + SCHEMA)
            db.executemany("INSERT INTO orders VALUES (?,?,?,?)",
                           zip(range(1, len(amounts) + 1), customers, amounts, paid))
            db.execute("PRAGMA query_only=ON")
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100000)
            deadline = time.monotonic() + 0.5
            db.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
            expected = db.execute(reference).fetchall()
            db.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in {
                sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION
            } else sqlite3.SQLITE_DENY)
            if db.execute(sql).fetchmany(2) != expected:
                return False
        finally:
            db.close()
    return True


def study(model, ask):
    records = []
    for split, question, reference in CASES:
        start = time.monotonic()
        response = ask(model, question)
        latency = time.monotonic() - start
        usage = response.get("usage") or {}
        sql = response["choices"][0]["message"]["content"].strip()
        fenced = re.fullmatch(r"```(?:sql|sqlite)?\s*\n([\s\S]*?)\n```", sql, re.IGNORECASE)
        if fenced:
            sql = fenced.group(1).strip()
        valid = correct = False
        try:
            valid = consistent(question, sql, "sqlite")
            correct = check(sql, reference)
        except (ValueError, sqlite3.Error):
            pass
        records.append(dict(split=split, question=question, seconds=latency,
                            accepted=valid, correct=correct, tokens=usage.get("total_tokens"),
                            cost=usage.get("cost"), sql=sql))
    dev = [r for r in records if r["split"] == "dev"]
    test = [r for r in records if r["split"] == "test"]
    for row in test:
        group = [r for r in dev if r["accepted"] == row["accepted"]]
        row["estimate"] = (1 + sum(r["correct"] for r in group)) / (2 + len(group))
    return dict(model=model, records=records,
                test_accuracy=sum(r["correct"] for r in test) / len(test),
                brier=sum((r["estimate"] - r["correct"]) ** 2 for r in test) / len(test))


def ask_provider(model, question):
    if not model.endswith(":free"):
        raise ValueError("Only explicitly free model IDs ending in :free are accepted")
    response = requests.post("https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]},
        json={"model": model, "temperature": 0, "max_tokens": 128,
              "messages": [{"role": "user", "content": f"Return only SQLite SELECT SQL. Schema {SCHEMA}. {question}"}]},
        timeout=45)
    response.raise_for_status()
    return response.json()


def ask_local(model, question):
    """Use the local Ollama API without a cloud account."""
    response = requests.post("http://127.0.0.1:11434/api/chat",
        json={"model": model, "stream": False,
              "options": {"temperature": 0, "num_predict": 128},
              "messages": [{"role": "user", "content":
                  f"Return only SQLite SELECT SQL. Schema {SCHEMA}. {question}"}]},
        timeout=180)
    response.raise_for_status()
    payload = response.json()
    return {"choices": [{"message": {"content": payload["message"]["content"]}}],
            "usage": {"total_tokens": payload.get("prompt_eval_count", 0)
                      + payload.get("eval_count", 0), "cost": 0}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs=2, required=True)
    parser.add_argument("--local", action="store_true", help="Use local Ollama models")
    args = parser.parse_args()
    if not args.local and any(not model.endswith(":free") for model in args.models):
        parser.error("Every model ID must end in :free")
    load_dotenv()
    for model in args.models:
        print(json.dumps(study(model, ask_local if args.local else ask_provider)), flush=True)
