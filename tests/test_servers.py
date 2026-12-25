import os

import pytest
from sqlalchemy import create_engine

from app.services.sql_policy import execute_read_query


@pytest.mark.parametrize("variable", ["TEST_POSTGRES_URL", "TEST_MYSQL_URL"])
def test_server(variable):
    if not os.getenv(variable):
        pytest.skip("No disposable server configured")
    engine = create_engine(os.environ[variable])
    try:
        assert execute_read_query(engine, "SELECT 1 AS n") == [{"n": 1}]
        with pytest.raises(ValueError):
            execute_read_query(engine, "DELETE FROM nonexistent")
    finally:
        engine.dispose()
