from contextlib import closing

import pandas as pd

from .logger import get_logger
from .pool import ConnectionPool

log = get_logger(__name__)


def query(pool: ConnectionPool, sql: str, params: tuple = ()) -> pd.DataFrame:
    """Returns the first result set."""
    log.debug("query: %s", sql)
    with pool.connection() as conn, closing(conn.cursor()) as cur:
        cur.execute(sql, params)
        while cur.description is None:  # skip row-count-only results
            if not cur.nextset():
                return pd.DataFrame()
        columns = [col[0] for col in cur.description]
        rows = [tuple(row) for row in cur.fetchall()]
        while cur.nextset():  # surface errors from later statements
            pass
    return pd.DataFrame.from_records(rows, columns=columns, coerce_float=True)


def execute(pool: ConnectionPool, sql: str, params: tuple = ()) -> int:
    """Runs a statement; returns the first row count (-1 if unknown)."""
    log.debug("execute: %s", sql)
    with pool.connection() as conn, closing(conn.cursor()) as cur:
        cur.execute(sql, params)
        count = cur.rowcount
        while cur.nextset():
            pass
    return count