"""Creates etl_demo.customers, upserts into it and leaves it for you to view."""
import pandas as pd

from generic_sqlserver_db_handler import DB, enable_logging

enable_logging()

with DB("DWH") as db:
    if "etl_demo" not in set(db.explore.schemas()["name"]):
        db.ddl.create_schema("etl_demo")
    if "customers" not in set(db.explore.tables("etl_demo").TABLE_NAME):
        db.ddl.create_table(
            "customers",
            {"id": "INT PRIMARY KEY", "name": "NVARCHAR(100)"},
            schema="etl_demo",
        )

    df = pd.DataFrame({"id": [1, 2,2], "name": ["Aali", "Saraa","mmm"]})
    df = df.drop_duplicates(subset=["id"], keep="last")
    print(db.dml.upsert(df, "customers", ["id"], schema="etl_demo"))
    print(db.query("SELECT * FROM etl_demo.customers"))
