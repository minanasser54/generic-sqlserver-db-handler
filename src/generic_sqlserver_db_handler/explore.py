import pandas as pd

from .pool import ConnectionPool
from .query import query


def databases(pool: ConnectionPool) -> pd.DataFrame:
    return query(pool, "SELECT name FROM sys.databases ORDER BY name")


def schemas(pool: ConnectionPool) -> pd.DataFrame:
    return query(pool, "SELECT name FROM sys.schemas ORDER BY name")


def tables(pool: ConnectionPool, schema: str | None = None) -> pd.DataFrame:
    sql = """
        SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE
        FROM INFORMATION_SCHEMA.TABLES
        WHERE ? IS NULL OR TABLE_SCHEMA = ?
        ORDER BY TABLE_SCHEMA, TABLE_NAME
    """
    return query(pool, sql, (schema, schema))


def columns(pool: ConnectionPool, table: str, schema: str = "dbo") -> pd.DataFrame:
    sql = """
        SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH,
               NUMERIC_PRECISION, NUMERIC_SCALE, IS_NULLABLE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION
    """
    return query(pool, sql, (schema, table))