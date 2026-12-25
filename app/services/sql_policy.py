"""Conservative SQL policy for the query API."""
import sqlglot
from sqlglot import exp
from sqlalchemy import text


def validate_read_query(sql: str, dialect: str) -> None:
    """Reject unsupported statements before database execution."""
    try:
        statements = sqlglot.parse(sql, read="postgres" if dialect == "postgresql" else dialect)
    except sqlglot.errors.ParseError as exc:
        raise ValueError("Invalid SQL syntax") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise ValueError("A single SELECT query is required")
    tree = statements[0]
    forbidden = (exp.DML, exp.DDL, exp.Into, exp.Lock, exp.Command)
    if any(isinstance(node, forbidden) for node in tree.walk()):
        raise ValueError("Query contains a prohibited operation")


def execute_read_query(engine, sql: str, limit: int = 1000):
    """Run with database read-only controls and bound returned rows."""
    dialect = engine.dialect.name
    validate_read_query(sql, dialect)
    with engine.connect() as conn:
        try:
            if dialect == "postgresql":
                conn.exec_driver_sql("SET TRANSACTION READ ONLY")
                conn.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
            elif dialect == "mysql":
                conn.exec_driver_sql("START TRANSACTION READ ONLY")
            elif dialect == "sqlite":
                conn.exec_driver_sql("PRAGMA query_only = ON")
            else:
                raise ValueError("Unsupported database dialect")
            result = conn.execute(text(sql))
            return [dict(row) for row in result.mappings().fetchmany(limit)]
        finally:
            conn.rollback()
            if dialect == "sqlite":
                conn.exec_driver_sql("PRAGMA query_only = OFF")
                conn.rollback()
