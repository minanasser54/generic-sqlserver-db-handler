from contextlib import closing
from uuid import uuid4

import pandas as pd

from .ddl import quote
from .logger import get_logger
from .pool import ConnectionPool

log = get_logger(__name__)


def _load(cur, table: str, df: pd.DataFrame) -> None:
    cols = ", ".join(quote(c) for c in df.columns)
    marks = ", ".join("?" * len(df.columns))
    rows = df.astype(object).where(df.notna(), None).to_numpy().tolist()
    cur.fast_executemany = True
    cur.executemany(f"INSERT INTO {table} ({cols}) VALUES ({marks})", rows)


def insert(pool: ConnectionPool, df: pd.DataFrame, table: str, schema: str = "dbo") -> int:
    if df.empty:
        return 0
    with pool.connection() as conn, closing(conn.cursor()) as cur:
        _load(cur, f"{quote(schema)}.{quote(table)}", df)
    log.info("inserted %d rows into %s.%s", len(df), schema, table)
    return len(df)


def _apply(pool, df, table, keys, schema, actions) -> dict[str, int]:
    """Stages df in a temp table, then applies actions in one transaction."""
    counts = dict.fromkeys(actions, 0)
    if df.empty:
        return counts
    if not keys or df[keys].isna().any().any() or df.duplicated(keys).any():
        raise ValueError("keys must be given, non-null and unique")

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
        _load(cur, stage, df)
        for action in actions:
            if action == "update" and not sets:
                continue
            cur.execute(sql[action])
            counts[action] = cur.rowcount
        cur.execute(f"DROP TABLE {stage}")
    log.info("%s.%s: %s", schema, table, counts)
    return counts


def upsert(pool, df, table: str, keys: list[str], schema: str = "dbo"):
    return _apply(pool, df, table, keys, schema, ("update", "insert"))


def update(pool, df, table: str, keys: list[str], schema: str = "dbo"):
    return _apply(pool, df, table, keys, schema, ("update",))


def delete(pool, df, table: str, keys: list[str], schema: str = "dbo"):
    return _apply(pool, df, table, keys, schema, ("delete",))