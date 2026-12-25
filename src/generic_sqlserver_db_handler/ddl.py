from contextlib import closing

from .logger import get_logger
from .pool import ConnectionPool

log = get_logger(__name__)


def quote(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


def _full(table: str, schema: str) -> str:
    return f"{quote(schema)}.{quote(table)}"


def _run(pool: ConnectionPool, sql: str, params: tuple = ()) -> None:
    """Autocommit: database and backup commands can't run in a transaction."""
    log.info("ddl: %s", sql)
    with pool.connection() as conn:
        conn.autocommit = True
        try:
            with closing(conn.cursor()) as cur:
                cur.execute(sql, params)
                while cur.nextset():
                    pass
        finally:
            conn.autocommit = False


def create_database(pool, name: str) -> None:
    _run(pool, f"CREATE DATABASE {quote(name)}")


def drop_database(pool, name: str) -> None:
    _run(pool, f"DROP DATABASE {quote(name)}")


def create_schema(pool, name: str) -> None:
    _run(pool, f"CREATE SCHEMA {quote(name)}")


def drop_schema(pool, name: str) -> None:
    _run(pool, f"DROP SCHEMA {quote(name)}")


def create_table(pool, table: str, columns: dict[str, str], schema: str = "dbo") -> None:
    """columns = {"id": "INT NOT NULL"}. Types are raw SQL: trusted input only."""
    cols = ", ".join(f"{quote(c)} {t}" for c, t in columns.items())
    _run(pool, f"CREATE TABLE {_full(table, schema)} ({cols})")


def add_column(pool, table: str, column: str, sql_type: str, schema: str = "dbo") -> None:
    _run(pool, f"ALTER TABLE {_full(table, schema)} ADD {quote(column)} {sql_type}")


def drop_column(pool, table: str, column: str, schema: str = "dbo") -> None:
    _run(pool, f"ALTER TABLE {_full(table, schema)} DROP COLUMN {quote(column)}")


def drop_table(pool, table: str, schema: str = "dbo") -> None:
    _run(pool, f"DROP TABLE {_full(table, schema)}")


def clone_table(pool, source: str, target: str, schema: str = "dbo", data: bool = True) -> None:
    """Copies columns and data, not indexes or constraints."""
    where = "" if data else " WHERE 1 = 0"
    _run(pool, f"SELECT * INTO {_full(target, schema)} FROM {_full(source, schema)}{where}")


def backup_database(pool, name: str, path: str) -> None:
    """path is on the SQL Server machine; an existing file is overwritten."""
    _run(pool, f"BACKUP DATABASE {quote(name)} TO DISK = ? WITH COPY_ONLY, INIT", (path,))