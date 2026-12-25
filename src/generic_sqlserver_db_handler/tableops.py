import pandas as pd

from .client import DB
from .ddl import quote


def _name(schema: str, table: str) -> str:
    return f"{quote(schema)}.{quote(table)}"


def _cols(columns: list[str] | None) -> str:
    return ", ".join(quote(c) for c in columns) if columns else "*"


def _where(filters: dict) -> tuple[str, tuple]:
    """{"a": 1, "b": None} -> ("[a] = ? AND [b] IS NULL", (1,))"""
    if not filters:
        raise ValueError("filters can't be empty")
    parts = [f"{quote(c)} IS NULL" if v is None else f"{quote(c)} = ?" for c, v in filters.items()]
    return " AND ".join(parts), tuple(v for v in filters.values() if v is not None)


# ---- read ----
def select_all(db: DB, schema: str, table: str, batch_size: int = 50_000,
               columns: list[str] | None = None):
    return db.query_chunks(f"SELECT {_cols(columns)} FROM {_name(schema, table)}", size=batch_size)


def select_where(db: DB, schema: str, table: str, filters: dict,
                 columns: list[str] | None = None):
    where, params = _where(filters)
    return db.query(f"SELECT {_cols(columns)} FROM {_name(schema, table)} WHERE {where}", params)


def select_since(db: DB, schema: str, table: str, column: str, value, batch_size: int = 50_000):
    """Incremental load: rows where column > value."""
    col = quote(column)
    sql = f"SELECT * FROM {_name(schema, table)} WHERE {col} > ? ORDER BY {col}"
    return db.query_chunks(sql, (value,), size=batch_size)


def head(db: DB, schema: str, table: str, n: int = 10):
    return db.query(f"SELECT TOP (?) * FROM {_name(schema, table)}", (n,))


def sample(db: DB, schema: str, table: str, n: int = 10):
    """Random rows. Slow on large tables."""
    return db.query(f"SELECT TOP (?) * FROM {_name(schema, table)} ORDER BY NEWID()", (n,))


def distinct(db: DB, schema: str, table: str, column: str):
    return db.query(f"SELECT DISTINCT {quote(column)} FROM {_name(schema, table)}")


# ---- checks ----
def exists(db: DB, schema: str, table: str) -> bool:
    df = db.query("SELECT OBJECT_ID(?, 'U') AS id", (_name(schema, table),))
    return bool(df.id.notna()[0])


def count(db: DB, schema: str, table: str) -> int:
    return int(db.query(f"SELECT COUNT_BIG(*) AS n FROM {_name(schema, table)}").n[0])


def max_value(db: DB, schema: str, table: str, column: str):
    """Watermark for the next incremental load."""
    return db.query(f"SELECT MAX({quote(column)}) AS m FROM {_name(schema, table)}").m[0]


def null_counts(db: DB, schema: str, table: str) -> pd.Series:
    names = db.explore.columns(table, schema).COLUMN_NAME
    sums = ", ".join(
        f"SUM(CASE WHEN {quote(c)} IS NULL THEN 1 ELSE 0 END) AS {quote(c)}" for c in names
    )
    return db.query(f"SELECT {sums} FROM {_name(schema, table)}").iloc[0]


def duplicates(db: DB, schema: str, table: str, keys: list[str]):
    cols = _cols(keys)
    return db.query(
        f"SELECT {cols}, COUNT(*) AS n FROM {_name(schema, table)} "
        f"GROUP BY {cols} HAVING COUNT(*) > 1"
    )


def table_sizes(db: DB, schema: str) -> pd.DataFrame:
    """Approximate row count per table. Needs VIEW DATABASE STATE."""
    return db.query(
        "SELECT t.name AS table_name, SUM(p.row_count) AS row_count "
        "FROM sys.tables t JOIN sys.dm_db_partition_stats p "
        "ON p.object_id = t.object_id AND p.index_id IN (0, 1) "
        "WHERE SCHEMA_NAME(t.schema_id) = ? GROUP BY t.name ORDER BY row_count DESC",
        (schema,),
    )


# ---- write (destructive ones say so) ----
def create_from_df(db: DB, schema: str, table: str, df: pd.DataFrame) -> None:
    """Creates the table from dtypes and loads it. Unknown types become NVARCHAR(MAX)."""
    types = {"i": "BIGINT", "u": "BIGINT", "f": "FLOAT", "b": "BIT", "M": "DATETIME2"}
    columns = {c: types.get(t.kind, "NVARCHAR(MAX)") for c, t in df.dtypes.items()}
    db.ddl.create_table(table, columns, schema=schema)
    db.dml.insert(df, table, schema=schema)


def delete_where(db: DB, schema: str, table: str, filters: dict) -> int:
    """DELETES matching rows."""
    where, params = _where(filters)
    return db.execute(f"DELETE FROM {_name(schema, table)} WHERE {where}", params)


def dedupe(db: DB, schema: str, table: str, keys: list[str], order_by: str) -> int:
    """DELETES duplicates, keeping the row with the highest order_by value."""
    return db.execute(
        f"WITH d AS (SELECT ROW_NUMBER() OVER (PARTITION BY {_cols(keys)} "
        f"ORDER BY {quote(order_by)} DESC) AS rn FROM {_name(schema, table)}) "
        f"DELETE FROM d WHERE rn > 1"
    )


def truncate(db: DB, schema: str, table: str) -> None:
    """DELETES all rows."""
    db.execute(f"TRUNCATE TABLE {_name(schema, table)}")


def drop_if_exists(db: DB, schema: str, table: str) -> None:
    """DROPS the table."""
    db.execute(f"DROP TABLE IF EXISTS {_name(schema, table)}")


# ---- move ----
def copy_to(source: DB, schema: str, table: str, target: DB,
            target_schema: str | None = None, target_table: str | None = None,
            batch_size: int = 50_000) -> int:
    """Appends into an existing table. Commits per batch, so a failure leaves a partial copy."""
    total = 0
    for chunk in select_all(source, schema, table, batch_size):
        total += target.dml.insert(chunk, target_table or table, schema=target_schema or schema)
    return total


def export_csv(db: DB, schema: str, table: str, path: str, batch_size: int = 50_000) -> int:
    total = 0
    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        for chunk in select_all(db, schema, table, batch_size):
            chunk.to_csv(file, index=False, header=total == 0)
            total += len(chunk)
    return total