"""Exhaustive scalar SQL comparisons over a bounded bag of orders."""
import json
import sqlite3
from itertools import combinations_with_replacement, product
from pathlib import Path

DOMAIN = list(product(("Ada", "Bo"), (10, 40), (0, 1)))
PAIRS = [
    ("Repeat buyers", "How many customers ordered more than once?",
     "SELECT COUNT(*) FROM (SELECT customer FROM orders GROUP BY customer HAVING COUNT(*) > 1)",
     "SELECT COUNT(DISTINCT customer) FROM orders WHERE paid = 0",
     "An unpaid order says nothing about how often that customer bought something."),
    ("Revenue", "How much revenue has been paid?",
     "SELECT COALESCE(SUM(amount), 0) FROM orders WHERE paid = 1",
     "SELECT COALESCE(SUM(amount), 0) FROM orders",
     "The second query counts unpaid orders as revenue."),
    ("Order size", "What is the average order amount?",
     "SELECT AVG(amount) FROM orders", "SELECT MAX(amount) FROM orders",
     "The maximum equals the average whenever all orders have the same amount."),
    ("Active buyers", "How many different customers paid?",
     "SELECT COUNT(DISTINCT customer) FROM orders WHERE paid = 1",
     "SELECT COUNT(*) FROM orders WHERE paid = 1",
     "One person can pay for several orders."),
    ("Large orders", "How many orders are worth at least $40?",
     "SELECT COUNT(*) FROM orders WHERE amount >= 40",
     "SELECT COUNT(*) FROM orders WHERE amount > 40",
     "The strict inequality excludes orders exactly at the threshold."),
    ("Control", "How many orders were placed?",
     "SELECT COUNT(*) FROM orders", "SELECT COUNT(customer) FROM orders",
     "The customer column cannot be NULL in this schema. Finite agreement alone would not prove equivalence."),
]


def experiment():
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE orders(customer TEXT NOT NULL, amount INTEGER NOT NULL, paid INTEGER NOT NULL)")
        cases = []
        for n in range(6):
            for ids in combinations_with_replacement(range(len(DOMAIN)), n):
                db.execute("DELETE FROM orders")
                db.executemany("INSERT INTO orders VALUES (?,?,?)", [DOMAIN[i] for i in ids])
                values = [[db.execute(sql).fetchone()[0] for sql in pair[2:4]] for pair in PAIRS]
                cases.append([ids, values])
        return {"domain": DOMAIN, "pairs": PAIRS, "cases": cases}
    finally:
        db.close()


def render():
    template = Path(__file__).with_name("lab.html").read_text()
    return template.replace("__DATA__", json.dumps(experiment(), separators=(",", ":")))


if __name__ == "__main__":
    import sys
    sys.stdout.write(render())
