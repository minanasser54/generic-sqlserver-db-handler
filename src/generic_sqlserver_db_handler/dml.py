from contextlib import closing
from uuid import uuid4

import pandas as pd

from .ddl import quote
from .logger import get_logger
from .pool import ConnectionPool
from .exceptions import KeyValidationError

log = get_logger(__name__)


def _load(cur, table: str, df: pd.DataFrame, batch_size: int) -> None:
    cols = ", ".join(quote(c) for c in df.columns)
    marks = ", ".join("?" * len(df.columns))
    sql = f"INSERT INTO {table} ({cols}) VALUES ({marks})"
    cur.fast_executemany = True
    for start in range(0, len(df), batch_size):
        part = df.iloc[start:start + batch_size]
        rows = part.astype(object).where(part.notna(), None).to_numpy().tolist()
        cur.executemany(sql, rows)


def _check_keys(df: pd.DataFrame, keys: list[str]) -> None:
    if not keys:
        raise KeyValidationError("No key columns given, e.g. keys=['id']")

    missing = [k for k in keys if k not in df.columns]
    if missing:
        raise KeyValidationError(
            f"Key columns {missing} not in DataFrame columns {list(df.columns)}"
        )

    nulls = df[df[keys].isna().any(axis=1)]
    if not nulls.empty:
        raise KeyValidationError(
            f"{len(nulls)} rows have null keys, first rows:\n{nulls.head()}"
        )

    dupes = df[df.duplicated(keys, keep=False)]
    if not dupes.empty:
        raise KeyValidationError(
            f"{len(dupes)} rows share a key on {keys}, first rows:\n{dupes.head()}"
        )

def insert(pool, df, table: str, schema: str = "dbo", batch_size: int = 10_000) -> int:
    if df.empty:
        return 0
    with pool.connection() as conn, closing(conn.cursor()) as cur:
        _load(cur, f"{quote(schema)}.{quote(table)}", df, batch_size)
    log.info("inserted %d rows into %s.%s", len(df), schema, table)
    return len(df)


def _apply(pool, df, table, keys, schema, actions, batch_size) -> dict[str, int]:
    """Stages df in a temp table, then applies actions in one transaction."""
    counts = dict.fromkeys(actions, 0)
    if df.empty:
        return counts
    
    # if not keys or df[keys].isna().any().any() or df.duplicated(keys).any():
    #     raise ValueError("keys must be given, non-null and unique")
    
    _check_keys(df, keys)

    target = f"{quote(schema)}.{quote(table)}"
    stage = f"##stg_{uuid4().hex}"
    cols = [quote(c) for c in df.columns]
    col_list = ", ".join(cols)
    on = " AND ".join(f"t.{quote(k)} = s.{quote(k)}" for k in keys)
    sets = ", ".join(f"t.{quote(c)} = s.{quote(c)}" for c in df.columns if c not in keys)

    sql = {
        "delete": f"DELETE t FROM {target} t WHERE EXISTS "
                  f"(SELECT 1 FROM {stage} s WHERE {on})",
        "update": f"UPDATE t SET {sets} FROM {target} t WITH (UPDLOCK, HOLDLOCK) "
                  f"JOIN {stage} s ON {on}",
        "insert": f"INSERT INTO {target} ({col_list}) SELECT {col_list} FROM {stage} s "
                  f"WHERE NOT EXISTS (SELECT 1 FROM {target} t "
                  f"WITH (UPDLOCK, HOLDLOCK) WHERE {on})",
    }

    with pool.connection() as conn, closing(conn.cursor()) as cur:
        # UNION ALL stops the identity property being copied
        cur.execute(
            f"SELECT TOP 0 {col_list} INTO {stage} FROM {target} "
            f"UNION ALL SELECT TOP 0 {col_list} FROM {target}"
        )
        _load(cur, stage, df, batch_size)  
        for action in actions:
            if action == "update" and not sets:
                continue
            cur.execute(sql[action])
            counts[action] = cur.rowcount
        cur.execute(f"DROP TABLE {stage}")
    log.info("%s.%s: %s", schema, table, counts)
    return counts


def upsert(pool, df, table, keys, schema="dbo", batch_size=10_000):
    return _apply(pool, df, table, keys, schema, ("update", "insert"), batch_size)


def update(pool, df, table, keys, schema="dbo", batch_size=10_000):
    return _apply(pool, df, table, keys, schema, ("update",), batch_size)


def delete(pool, df, table, keys, schema="dbo", batch_size=10_000):
    return _apply(pool, df, table, keys, schema, ("delete",), batch_size)