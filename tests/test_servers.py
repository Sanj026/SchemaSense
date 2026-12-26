import os

import pytest
from sqlalchemy import create_engine

from app.services.sql_policy import execute_read_query


@pytest.mark.parametrize("variable", ["TEST_POSTGRES_URL", "TEST_MYSQL_URL"])
def test_server(variable, monkeypatch):
    if not os.getenv(variable):
        pytest.skip("No disposable server configured")
    engine = create_engine(os.environ[variable])
    try:
        assert execute_read_query(engine, "SELECT 1 AS n") == [{"n": 1}]
        with pytest.raises(ValueError):
            execute_read_query(engine, "DELETE FROM nonexistent")
        # PostgreSQL
        # permits temporary writes, so inspect the transaction mode instead.
        if engine.dialect.name == "postgresql":
            rows = execute_read_query(engine, "SELECT current_setting('transaction_read_only') AS mode")
            assert rows[0]["mode"] == "on"
        else:
            import uuid

            from sqlalchemy.exc import DBAPIError
            table = "ss_check_" + uuid.uuid4().hex
            with engine.begin() as conn:
                conn.exec_driver_sql(f"CREATE TABLE {table} (n INT)")
            try:
                monkeypatch.setattr("app.services.sql_policy.validate_read_query", lambda *_: None)
                with pytest.raises(DBAPIError) as error:
                    execute_read_query(engine, f"INSERT INTO {table} VALUES (1)")
                assert error.value.orig.args[0] == 1792
            finally:
                with engine.begin() as conn:
                    conn.exec_driver_sql(f"DROP TABLE {table}")
    finally:
        engine.dispose()
