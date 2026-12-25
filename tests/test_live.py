import pytest
from pydantic import ValidationError

from generic_sqlserver_db_handler.config import load_config
from generic_sqlserver_db_handler.pool import ConnectionPool
from generic_sqlserver_db_handler.query import query
from generic_sqlserver_db_handler import explore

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