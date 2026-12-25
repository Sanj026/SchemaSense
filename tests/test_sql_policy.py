import pytest
from sqlalchemy import create_engine

from app.services.sql_policy import execute_read_query, validate_read_query


@pytest.mark.parametrize("sql", [
    "DELETE FROM employees",
    "SELECT 1; DELETE FROM employees",
    "WITH x AS (DELETE FROM employees RETURNING *) SELECT * FROM x",
    "SELECT * INTO backup FROM employees",
    "SELECT * FROM employees FOR UPDATE",
])
def test_rejects_mutations(sql):
    with pytest.raises(ValueError):
        validate_read_query(sql, "postgres")


def test_sqlite_read_and_row_limit():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as conn:
            conn.exec_driver_sql("CREATE TABLE employees (salary INTEGER)")
            conn.exec_driver_sql("INSERT INTO employees VALUES (100), (200), (900)")
        assert execute_read_query(engine, "SELECT salary FROM employees ORDER BY salary", 2) == [
            {"salary": 100}, {"salary": 200}
        ]
        with engine.begin() as conn:
            conn.exec_driver_sql("INSERT INTO employees VALUES (300)")
    finally:
        engine.dispose()


def test_mysql_quoted_identifiers():
    validate_read_query("SELECT `Name` FROM `artists`", "mysql")
