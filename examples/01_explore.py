"""Read-only: list tables and show one table's columns and rows."""
from generic_sqlserver_db_handler import DB

with DB("DWH") as db:
    tables = db.explore.tables()
    print(tables.head(10))

    if not tables.empty:
        schema, table = tables.iloc[0][["TABLE_SCHEMA", "TABLE_NAME"]]
        print(db.explore.columns(table, schema))
        safe = ".".join("[" + p.replace("]", "]]") + "]" for p in (schema, table))
        print(db.query(f"SELECT TOP 5 * FROM {safe}"))
