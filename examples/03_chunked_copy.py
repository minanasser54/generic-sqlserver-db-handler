"""Copies etl_demo.customers in chunks (run 02_upsert.py first).

Uses DWH for both ends; point the target at another DB_PREFIX to copy across databases.
The target needs the etl_demo schema.
"""
from generic_sqlserver_db_handler import DB

with DB("DWH") as src, DB("DWH") as tgt:
    if "customers_copy" not in set(tgt.explore.tables("etl_demo").TABLE_NAME):
        tgt.ddl.create_table(
            "customers_copy",
            {"id": "INT PRIMARY KEY", "name": "NVARCHAR(100)"},
            schema="etl_demo",
        )

    for chunk in src.query_chunks("SELECT id, name FROM etl_demo.customers", size=1_000):
        print(tgt.dml.upsert(chunk, "customers_copy", ["id"], schema="etl_demo"))
