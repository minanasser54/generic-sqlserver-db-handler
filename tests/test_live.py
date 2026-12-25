import pytest
from pydantic import ValidationError
from uuid import uuid4
import pandas as pd


from generic_sqlserver_db_handler.config import load_config
from generic_sqlserver_db_handler.pool import ConnectionPool
from generic_sqlserver_db_handler.query import query
from generic_sqlserver_db_handler import explore
from generic_sqlserver_db_handler import ddl
from generic_sqlserver_db_handler import dml

@pytest.fixture
def pool():
    try:
        config = load_config("DWH")
    except ValidationError:
        pytest.skip("DWH_* not set in .env")
    p = ConnectionPool(config, size=2)
    yield p
    p.close()


def test_live_connection(pool):
    with pool.connection() as conn:
        row = conn.cursor().execute("SELECT DB_NAME(), SUSER_SNAME()").fetchone()

    print(row)
    assert row[0].lower() == "facebook_meta"


def test_live_query(pool):
    df = query(pool, "SELECT ? AS id, DB_NAME() AS db", (1,))

    assert df.loc[0, "id"] == 1
    assert df.loc[0, "db"].lower() == "facebook_meta"


def test_live_explore(pool):
    tables = explore.tables(pool)
    print(tables.head())
    assert not tables.empty

    first = tables.iloc[0]
    cols = explore.columns(pool, first.TABLE_NAME, first.TABLE_SCHEMA)
    print(cols)
    assert not cols.empty



def test_live_ddl(pool):
    name = f"zz_test_{uuid4().hex[:8]}"
    copy = f"{name}_copy"
    ddl.create_table(pool, name, {"id": "INT NOT NULL"})
    try:
        ddl.add_column(pool, name, "note", "NVARCHAR(50) NULL")
        ddl.clone_table(pool, name, copy)
        assert len(explore.columns(pool, copy)) == 2
    finally:
        ddl.drop_table(pool, name)
        if copy in set(explore.tables(pool, "dbo").TABLE_NAME):
            ddl.drop_table(pool, copy)



def test_live_dml(pool):
    name = f"zz_test_{uuid4().hex[:8]}"
    ddl.create_table(pool, name, {"id": "INT PRIMARY KEY", "note": "NVARCHAR(50) NULL"})
    try:
        dml.insert(pool, pd.DataFrame({"id": [1, 2], "note": ["a", None]}), name)
        new = pd.DataFrame({"id": [2, 3], "note": ["b", "c"]})
        assert dml.upsert(pool, new, name, ["id"]) == {"update": 1, "insert": 1}
        assert dml.delete(pool, new[["id"]], name, ["id"]) == {"delete": 2}
    finally:
        ddl.drop_table(pool, name)