"""Bounded demo grammar and explicit aggregate consistency checks."""
import re

from sqlglot import parse_one, exp

from app.services.routing import route_query
from app.services.schema_retrieval import retrieve_tables
from app.services.sql_policy import validate_read_query

OPERATIONS = {"average": "AVG", "mean": "AVG", "maximum": "MAX",
              "minimum": "MIN", "total": "SUM", "sum": "SUM"}


def demo_sql(question):
    q = question.lower().strip(" ?.!")
    match = re.fullmatch(
        r"(show me all|show all|list|count|how many) (artists|albums|tracks)(?: are there)?", q
    )
    if match:
        verb, table = match.groups()
        projection = "COUNT(*) AS n" if verb in {"count", "how many"} else "*"
        return f"SELECT {projection} FROM {table} LIMIT 100"
    match = re.fullmatch(
        r"(?:what is the |show )?(average|mean|maximum|minimum|total|sum) track (duration|price)", q
    )
    if match:
        op, metric = match.groups()
        field = "milliseconds" if metric == "duration" else "unit_price"
        return f"SELECT {OPERATIONS[op]}({field}) AS {field} FROM tracks"


def consistent(question, sql, dialect):
    validate_read_query(sql, dialect)
    tree = parse_one(sql, read="postgres" if dialect == "postgresql" else dialect)
    wanted = {OPERATIONS[w] for w in re.findall(r"[a-z]+", question.lower()) if w in OPERATIONS}
    actual = {node.key.upper() for node in tree.find_all(exp.AggFunc)}
    return wanted <= actual


def answer(question, schema, dialect, demo, provider, offline=False):
    candidate = demo_sql(question) if demo else None
    ambiguous = bool(re.fullmatch(r"(?:show )?(?:best|top) (?:artists|tracks|albums)[?]?",
                                  question.lower().strip()))
    decision = route_query(valid=bool(candidate), ambiguous=ambiguous, score=float(bool(candidate)))
    if decision.action == "clarify":
        return {"type": "error", "error": "Which metric should determine the ranking?"}
    if candidate:
        sql, engine = candidate, "demo-template"
    elif offline:
        return {"type": "error", "error": "Offline demo supports counts, lists and track aggregates."}
    else:
        sql, engine = provider(question, schema, dialect)
    if not consistent(question, sql, dialect):
        return {"type": "error", "error": "The requested aggregation could not be verified."}
    names = {line.split("(")[0]: line.partition("(")[2].split(",") for line in schema.splitlines()}
    return {"type": "sql", "sql": sql, "engine": engine,
            "schema_matches": [name for name, score in retrieve_tables(question, names) if score]}
