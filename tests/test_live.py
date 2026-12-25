import pytest
from pydantic import ValidationError

from generic_sqlserver_db_handler.config import load_config
from generic_sqlserver_db_handler.pool import ConnectionPool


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